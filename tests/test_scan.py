import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from crate_sort import db, scan
from crate_sort.config import Config


def make_slsk(path: Path, files: list[tuple[str, str]]) -> None:
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE releases (id INTEGER PRIMARY KEY, artist TEXT, title TEXT, label TEXT, catno TEXT, year INTEGER);
        CREATE TABLE candidates (id INTEGER PRIMARY KEY, release_id INTEGER);
        CREATE TABLE files (id INTEGER PRIMARY KEY, candidate_id INTEGER, local_path TEXT, state TEXT);
        INSERT INTO releases VALUES (7, 'Anton Zap', 'Pepper Exchange EP', 'Ethereal Sound', 'ES 001', 2008);
        INSERT INTO candidates VALUES (1, 7);
        """
    )
    connection.executemany("INSERT INTO files (candidate_id, local_path, state) VALUES (1, ?, ?)", files)
    connection.commit()
    connection.close()


@pytest.fixture
def library(tmp_path: Path) -> Config:
    tunes = tmp_path / "Tunes"
    soulseek = tmp_path / "Soulseek"
    for path in [
        tunes / "Ben Buitendijk - Colourblind.mp3",
        soulseek / "Anton Zap - Pepper Exchange EP" / "01 Lovin U.flac",
        soulseek / "Anton Zap - Pepper Exchange EP" / "02 Partial.flac",
        soulseek / "Manual Drop - Some Record" / "CD1" / "01 Track.wav",
        soulseek / "Manual Drop - Some Record" / "cover.jpg",
        soulseek / "Manual Drop - Some Record" / "._01 Track.wav",
    ]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    release = soulseek / "Anton Zap - Pepper Exchange EP"
    make_slsk(
        tmp_path / "slsk.db",
        [(str(release / "01 Lovin U.flac"), "complete"), (str(release / "02 Partial.flac"), "downloading")],
    )
    return Config(home=tmp_path / "home", roots=(tunes, soulseek), slsk_db=tmp_path / "slsk.db")


def tracks(config: Config) -> dict[str, sqlite3.Row]:
    connection = db.connect(config.database_path)
    return {Path(row["path"]).name: row for row in connection.execute("SELECT * FROM tracks")}


def test_skips_in_flight_downloads_and_non_audio(library: Config) -> None:
    scan.scan(library)
    assert sorted(tracks(library)) == ["01 Lovin U.flac", "01 Track.wav", "Ben Buitendijk - Colourblind.mp3"]


@pytest.mark.parametrize(
    ("name", "release_key"),
    [
        ("01 Lovin U.flac", "slsk:7"),
        ("01 Track.wav", "folder:manual drop - some record"),
        ("Ben Buitendijk - Colourblind.mp3", "tags:ben buitendijk|colourblind"),
    ],
)
def test_links_each_track_to_a_release(library: Config, name: str, release_key: str) -> None:
    scan.scan(library)
    assert tracks(library)[name]["release_key"] == release_key


def test_keeps_wantlist_details_for_slsk_releases(library: Config) -> None:
    scan.scan(library)
    release = db.connect(library.database_path).execute("SELECT * FROM releases WHERE key = 'slsk:7'").fetchone()
    assert (release["label"], release["catno"], release["year"]) == ("Ethereal Sound", "ES 001", 2008)


def test_removes_tracks_that_have_gone(library: Config) -> None:
    scan.scan(library)
    (library.roots[0] / "Ben Buitendijk - Colourblind.mp3").unlink()
    assert scan.scan(library)["removed"] == 1
    assert "Ben Buitendijk - Colourblind.mp3" not in tracks(library)


def test_keeps_the_tracks_of_a_music_folder_that_is_not_plugged_in(library: Config, tmp_path: Path) -> None:
    scan.scan(library)
    (tmp_path / "Soulseek").rename(tmp_path / "Unplugged")
    assert scan.scan(library) == {"tracks": 1, "removed": 0, "missing": 2, "tags": 1, "slsk": 1, "folder": 1}
    assert sorted(tracks(library)) == ["01 Lovin U.flac", "01 Track.wav", "Ben Buitendijk - Colourblind.mp3"]


def test_keeps_the_tracks_of_a_music_folder_that_comes_back_during_the_scan(
    library: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scan.scan(library)
    (tmp_path / "Soulseek").rename(tmp_path / "Unplugged")
    reading = scan.read_tags

    def plugged_in_while_reading(path: Path) -> scan.Tags:
        if (tmp_path / "Unplugged").exists():
            (tmp_path / "Unplugged").rename(tmp_path / "Soulseek")
        return reading(path)

    monkeypatch.setattr(scan, "read_tags", plugged_in_while_reading)
    assert scan.scan(library) == {"tracks": 1, "removed": 0, "missing": 2, "tags": 1, "slsk": 1, "folder": 1}
    assert sorted(tracks(library)) == ["01 Lovin U.flac", "01 Track.wav", "Ben Buitendijk - Colourblind.mp3"]


def test_forgets_the_tracks_of_a_music_folder_no_longer_used(library: Config) -> None:
    scan.scan(library)
    assert scan.scan(replace(library, roots=library.roots[:1]))["removed"] == 2
    assert sorted(tracks(library)) == ["Ben Buitendijk - Colourblind.mp3"]


def test_falls_back_to_the_filename_for_untagged_tracks(library: Config) -> None:
    scan.scan(library)
    track = tracks(library)["Ben Buitendijk - Colourblind.mp3"]
    assert (track["artist"], track["title"]) == ("Ben Buitendijk", "Colourblind")


def test_reports_progress_when_asked(library: Config, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("CRATE_PROGRESS", "1")
    scan.scan(library)
    lines = capsys.readouterr().out.splitlines()
    assert (lines[0], lines[-1]) == ("@progress 0.000 finding tracks", "@progress 1.000 scanning 3/3")


def test_scans_quietly_otherwise(library: Config, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("CRATE_PROGRESS", raising=False)
    scan.scan(library)
    assert capsys.readouterr().out == ""
