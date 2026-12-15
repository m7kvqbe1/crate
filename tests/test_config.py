from pathlib import Path

import pytest

from crate_sort.config import Config


@pytest.fixture
def crate_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "me"))
    monkeypatch.setenv("CRATE_SORT_HOME", str(tmp_path / "crate"))
    (tmp_path / "crate").mkdir()
    return tmp_path / "crate"


@pytest.mark.parametrize("stored", [None, '{"roots": null}', '{"clip": 60}', '{"roots": []}', '{"roots": ["Music"]}', "{not json"])
def test_uses_the_built_in_music_folders_until_others_are_saved(crate_home: Path, stored: str | None) -> None:
    if stored is not None:
        (crate_home / "settings.json").write_text(stored)
    loaded = Config.load()
    music = crate_home.parent / "me" / "Music"
    assert (loaded.home, loaded.roots) == (crate_home, (music / "Tunes", music / "Soulseek"))


def test_uses_the_saved_music_folders(crate_home: Path) -> None:
    (crate_home / "settings.json").write_text('{"clip": 60, "roots": ["/Volumes/DJ USB/Music", "/Users/me/Downloads/Records"]}')
    assert Config.load().roots == (Path("/Volumes/DJ USB/Music"), Path("/Users/me/Downloads/Records"))
