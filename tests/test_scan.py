import sqlite3
import subprocess
from dataclasses import replace
from pathlib import Path

import mutagen
import pytest
from mutagen.flac import FLAC
from mutagen.id3 import TALB, TXXX
from mutagen.mp4 import MP4, MP4FreeForm

from crate import db, scan
from crate.config import Config


@pytest.fixture
def library(tmp_path: Path) -> Config:
    tunes = tmp_path / "Tunes"
    records = tmp_path / "Records"
    for path in [
        tunes / "Ben Buitendijk - Colourblind.mp3",
        records / "Ruth Mallory - Quiet Rooms" / "01 Opener.flac",
        records / "Ruth Mallory - Quiet Rooms" / "cover.jpg",
        records / "Ruth Mallory - Quiet Rooms" / "._01 Opener.flac",
    ]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    return Config(home=tmp_path / "home", roots=(tunes, records))


def tracks(config: Config) -> dict[str, sqlite3.Row]:
    connection = db.connect(config.database_path)
    return {Path(row["path"]).name: row for row in connection.execute("SELECT * FROM tracks")}


def test_skips_files_that_are_not_audio(library: Config) -> None:
    scan.scan(library)
    assert sorted(tracks(library)) == ["01 Opener.flac", "Ben Buitendijk - Colourblind.mp3"]


@pytest.mark.parametrize(
    ("name", "release_key"),
    [
        ("01 Opener.flac", "tags:|01 opener"),
        ("Ben Buitendijk - Colourblind.mp3", "tags:ben buitendijk|colourblind"),
    ],
)
def test_links_each_track_to_a_release(library: Config, name: str, release_key: str) -> None:
    scan.scan(library)
    assert tracks(library)[name]["release_key"] == release_key


def give_release(config: Config, name: str, key: str, source: str) -> None:
    connection = db.connect(config.database_path)
    connection.execute("INSERT INTO releases (key, artist, title, source) VALUES (?, 'Ruth Mallory', 'Quiet Rooms', ?)", (key, source))
    connection.execute("UPDATE tracks SET release_key = ? WHERE path LIKE ?", (key, f"%/{name}"))
    connection.commit()
    connection.close()


def test_keeps_the_release_a_track_already_has(library: Config) -> None:
    scan.scan(library)
    give_release(library, "01 Opener.flac", "folder:ruth mallory - quiet rooms", "folder")
    scan.scan(library)
    release = db.connect(library.database_path).execute("SELECT * FROM releases WHERE key = 'folder:ruth mallory - quiet rooms'").fetchone()
    assert (tracks(library)["01 Opener.flac"]["release_key"], release["title"]) == ("folder:ruth mallory - quiet rooms", "Quiet Rooms")


def test_works_out_a_release_from_the_tags_again(library: Config) -> None:
    scan.scan(library)
    give_release(library, "Ben Buitendijk - Colourblind.mp3", "tags:old|name", "tags")
    scan.scan(library)
    assert tracks(library)["Ben Buitendijk - Colourblind.mp3"]["release_key"] == "tags:ben buitendijk|colourblind"


def test_removes_tracks_that_have_gone(library: Config) -> None:
    scan.scan(library)
    (library.roots[0] / "Ben Buitendijk - Colourblind.mp3").unlink()
    assert scan.scan(library)["removed"] == 1
    assert "Ben Buitendijk - Colourblind.mp3" not in tracks(library)


def test_keeps_the_tracks_of_a_music_folder_that_is_not_plugged_in(library: Config, tmp_path: Path) -> None:
    scan.scan(library)
    (tmp_path / "Records").rename(tmp_path / "Unplugged")
    assert scan.scan(library) == {"tracks": 1, "removed": 0, "missing": 1, "tags": 2}
    assert sorted(tracks(library)) == ["01 Opener.flac", "Ben Buitendijk - Colourblind.mp3"]


def test_keeps_the_tracks_of_a_music_folder_that_comes_back_during_the_scan(
    library: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scan.scan(library)
    (tmp_path / "Records").rename(tmp_path / "Unplugged")
    reading = scan.read_tags

    def plugged_in_while_reading(path: Path) -> scan.Tags:
        if (tmp_path / "Unplugged").exists():
            (tmp_path / "Unplugged").rename(tmp_path / "Records")
        return reading(path)

    monkeypatch.setattr(scan, "read_tags", plugged_in_while_reading)
    assert scan.scan(library) == {"tracks": 1, "removed": 0, "missing": 1, "tags": 2}
    assert sorted(tracks(library)) == ["01 Opener.flac", "Ben Buitendijk - Colourblind.mp3"]


def test_forgets_the_tracks_of_a_music_folder_no_longer_used(library: Config) -> None:
    scan.scan(library)
    assert scan.scan(replace(library, roots=library.roots[:1]))["removed"] == 1
    assert sorted(tracks(library)) == ["Ben Buitendijk - Colourblind.mp3"]


def test_falls_back_to_the_filename_for_untagged_tracks(library: Config) -> None:
    scan.scan(library)
    track = tracks(library)["Ben Buitendijk - Colourblind.mp3"]
    assert (track["artist"], track["title"]) == ("Ben Buitendijk", "Colourblind")


def test_reports_progress_when_asked(library: Config, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("CRATE_PROGRESS", "1")
    scan.scan(library)
    lines = capsys.readouterr().out.splitlines()
    assert (lines[0], lines[-1]) == ("@progress 0.000 finding tracks", "@progress 1.000 scanning 2/2")


def test_scans_quietly_otherwise(library: Config, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("CRATE_PROGRESS", raising=False)
    scan.scan(library)
    assert capsys.readouterr().out == ""


CODECS = {
    ".mp3": ["-c:a", "libmp3lame"],
    ".flac": ["-c:a", "flac"],
    ".m4a": ["-c:a", "aac"],
    ".aiff": ["-c:a", "pcm_s16be", "-f", "aiff"],
    ".wav": ["-c:a", "pcm_s16le"],
}


def silent(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=d=0.1", *CODECS[path.suffix], str(path)]
    subprocess.run(command, check=True)
    return path


def tag_id3(path: Path, fields: dict[str, str]) -> None:
    audio = mutagen.File(path)
    if audio.tags is None:
        audio.add_tags()
    for name, value in fields.items():
        audio.tags.add(TALB(text=[value]) if name == "album" else TXXX(desc=name, text=[value]))
    audio.save()


def tag_flac(path: Path, fields: dict[str, str]) -> None:
    audio = FLAC(path)
    for name, value in fields.items():
        audio[name] = value
    audio.save()


def tag_mp4(path: Path, fields: dict[str, str]) -> None:
    audio = MP4(path)
    for name, value in fields.items():
        audio["\xa9alb" if name == "album" else f"----:com.apple.iTunes:{name}"] = (
            [value] if name == "album" else [MP4FreeForm(value.encode())]
        )
    audio.save()


TAGGERS = {".mp3": tag_id3, ".flac": tag_flac, ".m4a": tag_mp4, ".aiff": tag_id3, ".wav": tag_id3}


def tagged(path: Path, **fields: str) -> Path:
    TAGGERS[path.suffix](silent(path), fields)
    return path


@pytest.mark.parametrize("suffix", list(CODECS))
@pytest.mark.parametrize("field", ["CATALOGNUMBER", "LABELNO", "Catalog #", "DISCOGS_CATALOG", "catalogid"])
def test_reads_the_catalogue_number_from_the_tags(tmp_path: Path, suffix: str, field: str) -> None:
    path = tagged(tmp_path / f"track{suffix}", **{field: "DK001"})
    assert scan.read_tags(path).catno == "DK001"


def test_ignores_other_custom_tags(tmp_path: Path) -> None:
    path = tagged(tmp_path / "track.mp3", ORGANIZATION="Mahogani Music", LOCATION="DK001")
    assert (scan.read_tags(path).label, scan.read_tags(path).catno) == (None, None)


def test_prefers_the_catalogue_number_to_the_label_number(tmp_path: Path) -> None:
    path = tagged(tmp_path / "track.flac", LABELNO="LBL 9", CATALOGNUMBER="DK001")
    assert scan.read_tags(path).catno == "DK001"


@pytest.mark.parametrize(
    ("album", "catno"),
    [
        ("The Block EP [DK001]", "DK001"),
        ("[ANIARA 010] Trust", "ANIARA 010"),
        ("Wisdom [CMV 03-5001]", "CMV 03-5001"),
        ("[2NDRP12 013] Mountains EP - Part 1", "2NDRP12 013"),
        ("[SBR-BO-02 ] Beat Down & Out", "SBR-BO-02"),
        ("[CAC 999|1992] Mainstream E.P", "CAC 999"),
        ("[CAC 999 - 1992] Mainstream E.P", "CAC 999"),
        ("Cat Groove EP [cryn 001][flac vinyl 24bit]", "cryn 001"),
        ("Hacking The Planet [2020]", None),
        ('Obsession [12" Single]', None),
        ("Referenz 1 [FLAC]", None),
        ("Beat Down [Vinyl 320]", None),
        ("Hilo Edition", None),
    ],
)
def test_falls_back_to_a_catalogue_number_in_brackets(album: str, catno: str | None) -> None:
    assert scan.tags_release(Path("track.flac"), scan.Tags(artist="Artist", album=album)).catno == catno


def test_prefers_the_tagged_catalogue_number_to_one_in_brackets() -> None:
    tags = scan.Tags(artist="Artist", album="The Block EP [DK001]", catno="DK 1")
    assert scan.tags_release(Path("track.flac"), tags).catno == "DK 1"


def releases(config: Config) -> dict[str, sqlite3.Row]:
    connection = db.connect(config.database_path)
    return {row["key"]: row for row in connection.execute("SELECT * FROM releases")}


@pytest.mark.parametrize(
    ("first", "second", "catno"),
    [
        ({}, {"CATALOGNUMBER": "DK001"}, "DK001"),
        ({"CATALOGNUMBER": "DK001"}, {}, "DK001"),
        ({"CATALOGNUMBER": "DK001"}, {"CATALOGNUMBER": "DK002"}, "DK001"),
    ],
)
def test_gives_a_release_the_first_catalogue_number_its_tracks_carry(
    tmp_path: Path, first: dict[str, str], second: dict[str, str], catno: str
) -> None:
    folder = tmp_path / "Records" / "Ruth Mallory - Quiet Rooms"
    tagged(folder / "01 Opener.flac", album="Quiet Rooms", **first)
    tagged(folder / "02 Closer.flac", album="Quiet Rooms", **second)
    config = Config(home=tmp_path / "home", roots=(tmp_path / "Records",))
    scan.scan(config)
    assert releases(config)["tags:|quiet rooms"]["catno"] == catno


def test_keeps_what_discogs_found_when_a_release_gains_a_catalogue_number(tmp_path: Path) -> None:
    path = tagged(tmp_path / "Records" / "track.flac", album="Quiet Rooms")
    config = Config(home=tmp_path / "home", roots=(tmp_path / "Records",))
    scan.scan(config)
    connection = db.connect(config.database_path)
    connection.execute("UPDATE releases SET discogs_id = 7, looked_up_at = 1 WHERE key = 'tags:|quiet rooms'")
    connection.commit()
    tag_flac(path, {"CATALOGNUMBER": "DK001"})
    scan.scan(config)
    release = releases(config)["tags:|quiet rooms"]
    assert (release["catno"], release["discogs_id"]) == ("DK001", 7)
