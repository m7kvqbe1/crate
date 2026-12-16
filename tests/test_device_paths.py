import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, suppress
from pathlib import Path

import pytest

from crate_sort import db
from crate_sort.device import paths
from crate_sort.device.paths import DeviceId, Source


@pytest.mark.parametrize(
    ("file_path", "folder"),
    [
        ("/Contents/ARTISTTEST1/ALBUMTEST1/TITLETEST1.mp3", "P051/0001D603"),
        ("/Contents/ARTISTTEST2/ALBUMTEST2/TITLETEST2.mp3", "P03C/0000A6CA"),
        ("/Contents/ARTISTTEST3/ALBUMTEST3/TITLETEST3.mp3", "P045/0001096B"),
        ("/Contents/Artist/🚀.flac", "P074/00012258"),
        ("/Contents/A/B/one.mp3", "P03B/0002F797"),
        ("/Contents/UnknownArtist/UnknownAlbum/SIREN.wav", "P017/00009B77"),
        ("/Contents/Loopmasters/UnknownAlbum/Demo Track 1.mp3", "P016/0000875E"),
        ("/Contents/Intapol/Afrovox EP/01_afrovox.mp3", "P049/00010C89"),
    ],
)
def test_hashes_file_paths_to_the_folders_players_look_in(file_path: str, folder: str) -> None:
    assert paths.anlz_folder(file_path) == folder


def test_points_analyze_path_at_the_first_analysis_file() -> None:
    assert paths.analyze_path("/Contents/A/B/one.mp3") == "/PIONEER/USBANLZ/P03B/0002F797/ANLZ0000.DAT"


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("Röyksopp", "Royksopp"),
        ("Sigur Rós", "Sigur Ros"),
        ("Straße", "Strasse"),
        ("Mø – Final Song", "Mo - Final Song"),
        ("AC/DC", "AC_DC"),
        ('Who? "Me" <3 | * : \\', "Who_ _Me_ _3 _ _ _ _"),
        ("Tab\there", "Tab_here"),
        ("Melody A.M.", "Melody A.M"),
        ("...And Justice for All ", "And Justice for All"),
        ("東京", "__"),
        ("x" * 60, "x" * 48),
        ("x" * 47 + " tail", "x" * 47),
        ("  ", "UnknownArtist"),
        (None, "UnknownArtist"),
    ],
)
def test_names_folders_in_fat_safe_ascii(text: str | None, name: str) -> None:
    assert paths.component(text, paths.UNKNOWN_ARTIST) == name


@pytest.mark.parametrize(
    ("stem", "extension", "number", "name"),
    [
        ("Eple", ".aiff", 1, "Eple.aiff"),
        ("Eple", ".mp3", 3, "Eple (3).mp3"),
        ("y" * 60, ".mp3", 1, "y" * 44 + ".mp3"),
        ("y" * 60, ".aiff", 2, "y" * 39 + " (2).aiff"),
        ("...", ".wav", 1, "Track.wav"),
    ],
)
def test_keeps_file_names_within_48_characters(stem: str, extension: str, number: int, name: str) -> None:
    assert paths.file_name(stem, extension, number) == name
    assert len(name) <= paths.MAX_NAME


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("CON", "CON_"),
        ("aux", "aux_"),
        ("Nul.", "Nul_"),
        ("PRN.Live", "PRN_.Live"),
        ("Com1", "Com1_"),
        ("LPT9.5.2", "LPT9_.5.2"),
        ("COM¹", "COM1_"),
        ("CON .Live", "CON_ .Live"),
        ("LPT1." + "z" * 50, "LPT1_." + "z" * 42),
        ("CON" + " " * 50 + "x", "CON_"),
        ("Console", "Console"),
        ("COM10", "COM10"),
        ("The Con", "The Con"),
        ("Aux 88", "Aux 88"),
    ],
)
def test_steers_folder_names_clear_of_windows_device_names(text: str, name: str) -> None:
    assert paths.component(text, paths.UNKNOWN_ARTIST) == name
    assert len(name) <= paths.MAX_NAME


@pytest.mark.parametrize(
    ("stem", "extension", "number", "name"),
    [
        ("CON", ".mp3", 1, "CON_.mp3"),
        ("nul", ".aiff", 1, "nul_.aiff"),
        ("Aux.Dub", ".wav", 1, "Aux_.Dub.wav"),
        ("PRN", ".mp3", 2, "PRN_ (2).mp3"),
    ],
)
def test_steers_file_names_clear_of_windows_device_names(stem: str, extension: str, number: int, name: str) -> None:
    assert paths.file_name(stem, extension, number) == name


def test_lays_out_contents_by_artist_and_album() -> None:
    planned = paths.plan(
        [
            Source("/Music/Röyksopp - Eple.flac", "Röyksopp", "Melody A.M.", ".aiff"),
            Source("/Music/Untagged.mp3", None, "", ".mp3"),
        ]
    )
    assert planned == {
        "/Music/Röyksopp - Eple.flac": "/Contents/Royksopp/Melody A.M/Royksopp - Eple.aiff",
        "/Music/Untagged.mp3": "/Contents/UnknownArtist/UnknownAlbum/Untagged.mp3",
    }


def test_keeps_paths_unique_ignoring_case() -> None:
    planned = paths.plan(
        [
            Source("/Music/one/Intro.mp3", "Daft Punk", "Homework", ".mp3"),
            Source("/Music/two/INTRO.mp3", "DAFT PUNK", "homework", ".mp3"),
            Source("/Music/three/Intro.flac", "Daft punk", "Homework", ".mp3"),
        ]
    )
    assert list(planned.values()) == [
        "/Contents/Daft Punk/Homework/Intro.mp3",
        "/Contents/Daft Punk/Homework/INTRO (2).mp3",
        "/Contents/Daft Punk/Homework/Intro (3).mp3",
    ]


def test_renames_a_track_whose_analysis_folder_is_taken() -> None:
    planned = paths.plan([Source("/Music/uehinq.mp3", "A", "B", ".mp3"), Source("/Music/euiqun.mp3", "A", "B", ".mp3")])
    assert paths.anlz_folder("/Contents/A/B/uehinq.mp3") == paths.anlz_folder("/Contents/A/B/euiqun.mp3")
    assert list(planned.values()) == ["/Contents/A/B/uehinq.mp3", "/Contents/A/B/euiqun (2).mp3"]
    assert len({paths.anlz_folder(path) for path in planned.values()}) == 2


def test_steps_around_files_crate_sort_did_not_write() -> None:
    planned = paths.plan([Source("/Music/one.mp3", "A", "B", ".mp3")], taken=["/Contents/a/b/ONE.mp3"])
    assert planned == {"/Music/one.mp3": "/Contents/A/B/one (2).mp3"}


def test_steps_around_analysis_folders_crate_sort_did_not_write() -> None:
    planned = paths.plan([Source("/Music/one.mp3", "A", "B", ".mp3")], folders=["P03B/0002F797"])
    assert planned == {"/Music/one.mp3": "/Contents/A/B/one (2).mp3"}


def test_follows_spellings_already_on_the_stick() -> None:
    spellings = {
        "/contents/daft punk": "/Contents/DAFT PUNK",
        "/contents/daft punk/homework/da funk.mp3": "/Contents/DAFT PUNK/Homework/da funk.mp3",
    }
    planned = paths.plan(
        [Source("/Music/Da Funk.mp3", "Daft Punk", "Homework", ".mp3"), Source("/Music/Intro.mp3", "Daft punk", "Homework", ".mp3")],
        spellings=spellings,
    )
    assert planned == {
        "/Music/Da Funk.mp3": "/Contents/DAFT PUNK/Homework/da funk.mp3",
        "/Music/Intro.mp3": "/Contents/DAFT PUNK/Homework/Intro.mp3",
    }


def test_keeps_device_ids_stable_and_never_reuses_them(tmp_path: Path) -> None:
    connection = db.connect(tmp_path / "state.db")
    first = paths.device_ids(connection, "track", ["/a.mp3", "/b.mp3", "/a.mp3"], now=100.0)
    later = paths.device_ids(connection, "track", ["/c.mp3", "/a.mp3"], now=200.0)
    artists = paths.device_ids(connection, "artist", ["Zed"], now=300.0)
    assert first == {"/a.mp3": DeviceId(1, 100.0), "/b.mp3": DeviceId(2, 100.0)}
    assert later == {"/c.mp3": DeviceId(3, 200.0), "/a.mp3": DeviceId(1, 100.0)}
    assert artists == {"Zed": DeviceId(1, 300.0)}
    reopened = paths.device_ids(db.connect(tmp_path / "state.db"), "track", ["/b.mp3", "/d.mp3"], now=400.0)
    assert reopened == {"/b.mp3": DeviceId(2, 100.0), "/d.mp3": DeviceId(4, 400.0)}


@pytest.mark.parametrize(("keys", "expected"), [(("/b.mp3", "/c.mp3"), [2, 3]), (("/b.mp3", "/b.mp3"), [2, 2])], ids=["two", "same"])
def test_hands_out_device_ids_to_two_exports_at_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, keys: tuple[str, str], expected: list[int]
) -> None:
    paths.device_ids(db.connect(tmp_path / "state.db"), "track", ["/a.mp3"], now=100.0)
    real, together = paths.stored, threading.Barrier(2)

    def overlapping(connection: sqlite3.Connection, kind: str) -> dict[str, DeviceId]:
        with suppress(threading.BrokenBarrierError):
            together.wait(timeout=0.5)
        return real(connection, kind)

    def assign(key: str) -> int:
        with closing(db.connect(tmp_path / "state.db")) as connection:
            return paths.device_ids(connection, "track", [key], now=200.0)[key].id

    monkeypatch.setattr(paths, "stored", overlapping)
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(assign, keys)) == expected
