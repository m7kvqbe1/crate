from pathlib import Path

import pytest

from crate import db, settings
from crate.config import Config, move_old_home


@pytest.fixture
def crate_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "me"))
    monkeypatch.setenv("CRATE_HOME", str(tmp_path / "crate"))
    (tmp_path / "crate").mkdir()
    return tmp_path / "crate"


@pytest.mark.parametrize("stored", [None, '{"roots": null}', '{"clip": 60}', '{"roots": []}', '{"roots": ["Music"]}', "{not json"])
def test_has_no_music_folders_until_some_are_chosen(crate_home: Path, stored: str | None) -> None:
    if stored is not None:
        (crate_home / "settings.json").write_text(stored)
    loaded = Config.load()
    assert (loaded.home, loaded.roots) == (crate_home, ())


def library_scanned_from(home: Path, roots: list[str]) -> None:
    connection = db.connect(home / "state.db")
    connection.executemany(
        "INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, ?, 1, 0, 'r')",
        [(f"{root}/{index}.flac", root) for index, root in enumerate(roots)],
    )
    connection.commit()
    connection.close()


def test_keeps_the_music_folders_a_library_was_scanned_from(crate_home: Path) -> None:
    library_scanned_from(crate_home, ["/Music/Tunes", "/Music/Records", "/Music/Tunes"])
    assert Config.load().roots == (Path("/Music/Records"), Path("/Music/Tunes"))
    assert settings.load(crate_home / "settings.json")["roots"] == ["/Music/Records", "/Music/Tunes"]


def test_prefers_the_saved_music_folders_to_the_ones_a_library_was_scanned_from(crate_home: Path) -> None:
    library_scanned_from(crate_home, ["/Music/Tunes"])
    (crate_home / "settings.json").write_text('{"roots": ["/Music/Records"]}')
    assert Config.load().roots == (Path("/Music/Records"),)


def test_uses_the_saved_music_folders(crate_home: Path) -> None:
    (crate_home / "settings.json").write_text('{"clip": 60, "roots": ["/Volumes/DJ USB/Music", "/Users/me/Downloads/Records"]}')
    assert Config.load().roots == (Path("/Volumes/DJ USB/Music"), Path("/Users/me/Downloads/Records"))


@pytest.mark.parametrize(
    ("chosen", "expected"),
    [(None, "/Users/dj/.crate"), ("", "/Users/dj/.crate"), ("/music/state", "/music/state")],
    ids=["unset", "empty", "chosen"],
)
def test_keeps_the_library_in_crate_home_or_else_in_dot_crate(monkeypatch: pytest.MonkeyPatch, chosen: str | None, expected: str) -> None:
    monkeypatch.setenv("HOME", "/Users/dj")
    if chosen is None:
        monkeypatch.delenv("CRATE_HOME")
    else:
        monkeypatch.setenv("CRATE_HOME", chosen)
    assert Config().home == Path(expected)


@pytest.mark.parametrize(
    ("before", "chosen", "after", "moved"),
    [
        ({".crate-sort"}, None, {".crate"}, True),
        ({".crate-sort", ".crate"}, None, {".crate-sort", ".crate"}, False),
        ({".crate-sort"}, "/music/state", {".crate-sort"}, False),
        ({".crate-sort"}, "", {".crate"}, True),
        (set(), None, set(), False),
    ],
    ids=["old", "both", "chosen", "empty", "neither"],
)
def test_moves_the_library_from_crate_sort_to_crate_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, before: set[str], chosen: str | None, after: set[str], moved: bool
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    if chosen is None:
        monkeypatch.delenv("CRATE_HOME", raising=False)
    else:
        monkeypatch.setenv("CRATE_HOME", chosen)
    for name in before:
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name}.txt").write_text(name)
    result = move_old_home()
    assert {path.name for path in tmp_path.iterdir()} == after
    assert result == (tmp_path / ".crate" if moved else None)
    assert not moved or (tmp_path / ".crate" / ".crate-sort.txt").read_text() == ".crate-sort"
