import xml.etree.ElementTree as ET
from pathlib import Path

import audio_files
import pytest

from crate import db, rekordbox
from crate.cluster import Playlist
from crate.device import timeline
from crate.mix.model import Grid
from crate.notes import Note
from crate.rekordbox import Timing


def grid(bar_zero: float, mixable: bool = True) -> Grid:
    return Grid(bpm=120.0, bar_zero=bar_zero, steady=mixable, residual_ms=4.0, downbeat_confidence=0.9)


@pytest.fixture
def tree(tmp_path: Path) -> ET.Element:
    connection = db.connect(tmp_path / "state.db")
    connection.executemany(
        "INSERT INTO tracks (path, root, size, mtime, artist, title, release_key) VALUES (?, '/', 10, 0, ?, ?, 'x')",
        [
            ("/Music/Tunes/Röyksopp - Eple.flac", "Röyksopp", "Eple"),
            ("/Music/Tunes/A & B - C#.mp3", "A & B", "C#"),
            ("/Music/Tunes/Not Playlisted.wav", None, None),
            ("/Music/Tunes/Zed - Loose.wav", "Zed", "Loose"),
        ],
    )
    vibes: list[Playlist] = [
        {"name": "Deep · 118–122", "folder": "Deep House", "tracks": ["/Music/Tunes/Röyksopp - Eple.flac", "/gone.mp3"]},
        {"name": "Acid", "folder": "Acid", "tracks": ["/Music/Tunes/A & B - C#.mp3"]},
    ]
    connection.executemany(
        "INSERT INTO analysis (path, mtime, duration, bpm, key, scale) VALUES (?, 0, ?, ?, ?, ?)",
        [
            ("/Music/Tunes/Röyksopp - Eple.flac", 305.4, 121.996, "A", "minor"),
            ("/Music/Tunes/A & B - C#.mp3", 290.0, 119.7, "F#", "major"),
        ],
    )
    mixes: list[Playlist] = [{"name": "120–123 BPM", "folder": "Mix", "tracks": ["/Music/Tunes/A & B - C#.mp3", "/Music/Tunes/Röyksopp - Eple.flac"]}]
    rows = connection.execute(rekordbox.TRACK_QUERY).fetchall()
    deck = {"/Music/Tunes/Röyksopp - Eple.flac": Note(energy=8, vocal=True, styles=("Downtempo", "Synth-pop", "Ambient"), vibe="Deep · 118–122")}
    saved: list[Playlist] = [{"name": "Friday", "tracks": ["/Music/Tunes/Röyksopp - Eple.flac", "/Music/Tunes/Not Playlisted.wav"]}]
    sets: list[Playlist] = [
        {"name": "Warm-up", "folder": "House", "tracks": ["/Music/Tunes/Röyksopp - Eple.flac"]},
        {"name": "Peak time", "folder": "House", "tracks": ["/Music/Tunes/A & B - C#.mp3"]},
        {"name": "Peak time", "folder": "Techno", "tracks": ["/Music/Tunes/A & B - C#.mp3"]},
    ]
    timings = {"/Music/Tunes/A & B - C#.mp3": Timing(grid(0.2), 0.05)}
    return rekordbox.document(vibes, mixes, sets, saved, rows, deck, timings).getroot()


def test_only_includes_playlisted_tracks_in_the_collection(tree: ET.Element) -> None:
    names = [track.get("Name") for track in tree.iterfind("COLLECTION/TRACK")]
    assert names == ["C#", "Not Playlisted", "Eple"]
    assert tree.find("COLLECTION").get("Entries") == "3"


@pytest.mark.parametrize(
    ("path", "location"),
    [
        ("/Music/Tunes/Röyksopp - Eple.flac", "file://localhost/Music/Tunes/R%C3%B6yksopp%20-%20Eple.flac"),
        ("/Music/Tunes/A & B - C#.mp3", "file://localhost/Music/Tunes/A%20%26%20B%20-%20C%23.mp3"),
    ],
)
def test_encodes_locations_as_rekordbox_expects(path: str, location: str) -> None:
    assert rekordbox.location(path) == location


def test_nests_crates_by_folder_and_mixes_under_crate(tree: ET.Element) -> None:
    root = tree.find("PLAYLISTS/NODE[@Name='ROOT']/NODE[@Name='Crate']")
    assert [node.get("Name") for node in root.iterfind("NODE")] == ["Crates", "Mix", "Roles", "Runs"]
    assert [node.get("Name") for node in root.iterfind("NODE[@Name='Crates']/NODE")] == ["Acid", "Deep House"]
    deep = root.find("NODE[@Name='Crates']/NODE[@Name='Deep House']/NODE")
    assert (deep.get("Name"), deep.get("Type"), deep.get("Entries")) == ("Deep · 118–122", "1", "1")


def test_keeps_mix_playlist_order(tree: ET.Element) -> None:
    ids = {track.get("Name"): track.get("TrackID") for track in tree.iterfind("COLLECTION/TRACK")}
    mix = tree.find(".//NODE[@Name='Mix']/NODE")
    assert [key.get("Key") for key in mix.iterfind("TRACK")] == [ids["C#"], ids["Eple"]]


@pytest.mark.parametrize(
    ("text", "cleaned"),
    [("Now I\x19m In Love", "Now I’m In Love"), ("Tab\tand\x00null", "Tabandnull"), (None, ""), ("Plain", "Plain")],
)
def test_strips_characters_xml_cannot_hold(text: str | None, cleaned: str) -> None:
    assert rekordbox.clean(text) == cleaned


def test_puts_deck_notes_on_tracks(tree: ET.Element) -> None:
    eple = tree.find("COLLECTION/TRACK[@Name='Eple']")
    assert (eple.get("Colour"), eple.get("Comments"), eple.get("Grouping")) == ("0xFFA500", "E8 · vocal · Downtempo, Synth-pop", "Deep · 118–122")
    assert tree.find("COLLECTION/TRACK[@Name='C#']").get("Comments") is None


def test_exports_runs_in_the_order_they_were_built(tree: ET.Element) -> None:
    ids = {track.get("Name"): track.get("TrackID") for track in tree.iterfind("COLLECTION/TRACK")}
    run = tree.find("PLAYLISTS/NODE/NODE[@Name='Crate']/NODE[@Name='Runs']/NODE[@Name='Friday']")
    assert [key.get("Key") for key in run.iterfind("TRACK")] == [ids["Eple"], ids["Not Playlisted"]]


def test_files_role_playlists_by_family(tree: ET.Element) -> None:
    roles = tree.find("PLAYLISTS/NODE/NODE[@Name='Crate']/NODE[@Name='Roles']")
    assert [(family.get("Name"), [node.get("Name") for node in family]) for family in roles] == [
        ("House", ["Warm-up", "Peak time"]),
        ("Techno", ["Peak time"]),
    ]


def test_writes_bpm_key_and_length_from_analysis(tree: ET.Element) -> None:
    eple = tree.find("COLLECTION/TRACK[@Name='Eple']")
    assert (eple.get("AverageBpm"), eple.get("Tonality"), eple.get("TotalTime")) == ("122.00", "8A", "305")
    assert eple.find("TEMPO") is None


def test_leaves_tempo_and_key_out_of_unanalysed_tracks(tree: ET.Element) -> None:
    track = tree.find("COLLECTION/TRACK[@Name='Not Playlisted']")
    assert (track.get("AverageBpm"), track.get("Tonality"), track.get("TotalTime")) == (None, None, None)


def test_writes_the_beat_grid_and_its_bpm_for_gridded_tracks(tree: ET.Element) -> None:
    track = tree.find("COLLECTION/TRACK[@Name='C#']")
    assert track.get("AverageBpm") == "120.00"
    assert [marker.attrib for marker in track.iterfind("TEMPO")] == [{"Inizio": "0.250", "Bpm": "120.00", "Metro": "4/4", "Battito": "1"}]


@pytest.mark.parametrize(
    ("bar_zero", "lead", "inizio", "battito"),
    [(0.2, 0.0, "0.200", "1"), (-0.3, 0.0, "0.200", "2"), (0.2, 0.05, "0.250", "1"), (1.9, 0.0, "0.400", "2"), (0.0, 0.0, "0.000", "1")],
)
def test_starts_the_grid_on_the_first_beat_of_the_track(bar_zero: float, lead: float, inizio: str, battito: str) -> None:
    marker = rekordbox.tempo(Timing(grid(bar_zero), lead))
    assert (marker.get("Inizio"), marker.get("Battito")) == (inizio, battito)


def test_writes_no_grid_it_cannot_trust() -> None:
    assert rekordbox.tempo(Timing(grid(0.2, mixable=False), 0.0)) is None


@pytest.fixture(scope="module")
def files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    return audio_files.build(tmp_path_factory.mktemp("leads"))


def test_mp3_grids_start_where_the_deck_starts_the_audio(files: dict[str, Path]) -> None:
    path = files["cbr_lame.mp3"]
    header = timeline.parse(path)
    assert rekordbox.lead(str(path)) == timeline.offset(header).samples / header.sample_rate


def test_other_formats_start_at_zero(tmp_path: Path) -> None:
    assert rekordbox.lead(str(tmp_path / "track.aiff")) == 0.0


def test_an_unreadable_mp3_gets_no_grid(tmp_path: Path) -> None:
    broken = tmp_path / "broken.mp3"
    broken.write_bytes(b"not audio")
    assert rekordbox.lead(str(broken)) is None
