from pathlib import Path

import pytest

from crate_sort import settings


def test_starts_with_thirty_second_clips(tmp_path: Path) -> None:
    assert settings.load(tmp_path / "settings.json") == {"clip": 30}


@pytest.mark.parametrize("stored", ["{not json", "[1, 2]", '{"clip": 45}', '{"clip": true}', '{"clip": 30.0}', '{"volume": 11}'])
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
