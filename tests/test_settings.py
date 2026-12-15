from pathlib import Path

import pytest

from crate_sort import settings


def test_starts_with_thirty_second_clips(tmp_path: Path) -> None:
    assert settings.load(tmp_path / "settings.json") == {"clip": 30}


@pytest.mark.parametrize(
    "stored",
    ["{not json", "[1, 2]", '{"clip": 45}', '{"clip": true}', '{"clip": 30.0}', '{"volume": 11}', '{"roots": []}', '{"roots": "/Music"}'],
)
def test_falls_back_to_defaults_for_settings_it_cannot_use(tmp_path: Path, stored: str) -> None:
    path = tmp_path / "settings.json"
    path.write_text(stored)
    assert settings.load(path) == {"clip": 30}


@pytest.mark.parametrize("clip", [15, 30, 60, 120, "full"])
def test_remembers_the_chosen_clip_length(tmp_path: Path, clip: settings.Length) -> None:
    path = tmp_path / "settings.json"
    assert settings.update(path, {"clip": clip}) == {"clip": clip}
    assert settings.load(path) == {"clip": clip}


@pytest.mark.parametrize(
    ("changes", "errors"),
    [
        ({"clip": 60}, []),
        ({"clip": 45}, ["clip must be one of 15, 30, 60, 120, full"]),
        ({"clip": "60"}, ["clip must be one of 15, 30, 60, 120, full"]),
        ({"clip": True}, ["clip must be one of 15, 30, 60, 120, full"]),
        ({"volume": 11}, ["unknown setting volume"]),
        ([60], ["send the settings as a JSON object"]),
    ],
)
def test_explains_settings_it_cannot_save(changes: object, errors: list[str]) -> None:
    assert settings.problems(changes) == errors


def test_keeps_the_old_settings_when_saving_fails_part_way(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "settings.json"
    settings.update(path, {"clip": 60})
    with monkeypatch.context() as patched:
        patched.setattr(settings.json, "dumps", lambda *_, **__: '{"clip": 15, "unwritable": "\ud800"}')
        with pytest.raises(UnicodeEncodeError):
            settings.update(path, {"clip": 15})
    assert settings.load(path) == {"clip": 60}
    assert list(tmp_path.iterdir()) == [path]


ROOTS_RULE = "roots must be a list of 1 to 20 different absolute folder paths"


@pytest.mark.parametrize(
    "roots",
    [
        ["/Users/me/Music/Tunes"],
        ["/Volumes/DJ USB/Music", "/Users/me/Music/Soulseek"],
        [f"/Music/{number}" for number in range(20)],
        None,
    ],
)
def test_accepts_music_folders_given_as_absolute_paths(roots: list[str] | None) -> None:
    assert settings.problems({"roots": roots}) == []


@pytest.mark.parametrize(
    "roots",
    [
        [],
        [f"/Music/{number}" for number in range(21)],
        ["Music/Tunes"],
        ["~/Music"],
        [""],
        [42],
        [None],
        ["/Music/Tunes", "/Music/Tunes"],
        ["/Music/Tunes", "/Music/Tunes/"],
        "/Music/Tunes",
        {"path": "/Music/Tunes"},
        True,
    ],
)
def test_refuses_music_folders_it_cannot_use(roots: object) -> None:
    assert settings.problems({"roots": roots}) == [ROOTS_RULE]


def test_remembers_music_folders_on_a_drive_that_is_unplugged(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    settings.update(path, {"clip": 60})
    assert settings.update(path, {"roots": ["/Volumes/Unplugged/Music"]}) == {"clip": 60, "roots": ["/Volumes/Unplugged/Music"]}
    assert settings.load(path) == {"clip": 60, "roots": ["/Volumes/Unplugged/Music"]}


def test_goes_back_to_the_default_folders_when_roots_are_null(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    settings.update(path, {"roots": ["/Music/Tunes"]})
    assert settings.update(path, {"roots": None}) == {"clip": 30, "roots": None}
    assert settings.load(path) == {"clip": 30, "roots": None}
