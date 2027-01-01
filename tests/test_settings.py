import math
import threading
from pathlib import Path

import pytest

from crate import settings


def test_starts_with_thirty_second_clips(tmp_path: Path) -> None:
    assert settings.load(tmp_path / "settings.json") == {"clip": 30}


@pytest.mark.parametrize(
    "stored",
    [
        "{not json",
        "[1, 2]",
        '{"clip": 45}',
        '{"clip": true}',
        '{"clip": 30.0}',
        '{"volume": 11}',
        '{"volume": NaN}',
        '{"auto": "yes"}',
        '{"muted": 1}',
        '{"shuffle": "on"}',
        '{"discogs": "yes"}',
        '{"newVersions": 1}',
        '{"newVersionChecked": "yesterday"}',
        '{"newVersionChecked": "2026-12-20T09:30:00"}',
        '{"roots": []}',
        '{"roots": "/Music"}',
        '{"zoom": 1.1}',
        '{"zoom": true}',
        '{"crates": 45}',
        '{"crates": 40.0}',
        '{"firstSteps": "done"}',
        '{"firstSteps": ["dance"]}',
    ],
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
        ({"crt": True}, ["unknown setting crt"]),
        ([60], ["send the settings as a JSON object"]),
    ],
)
def test_explains_settings_it_cannot_save(changes: object, errors: list[str]) -> None:
    assert settings.problems(changes) == errors


@pytest.mark.parametrize(
    "options",
    [
        {"auto": False},
        {"textMouse": True},
        {"muted": True},
        {"volume": 0},
        {"volume": 0.4},
        {"volume": 1},
        {"zoom": 1},
        {"zoom": 1.25},
        {"zoom": 1.5},
        {"zoom": 1.75},
        {"zoom": 2},
        {"shuffle": True},
        {"discogs": True},
        {"discogs": False},
        {"newVersions": True},
        {"newVersions": False},
        {"newVersionChecked": "2026-12-20T09:30:00.123Z"},
        {"newVersionChecked": "2026-12-20T09:30:00+01:00"},
        {"crates": 20},
        {"crates": 40},
        {"crates": 80},
        {"firstSteps": []},
        {"firstSteps": ["play"]},
        {"firstSteps": ["tidy", "play", "decks"]},
        {"firstSteps": "hidden"},
        {"auto": True, "textMouse": False, "volume": 0.7, "muted": False, "zoom": 1.5, "shuffle": False},
    ],
)
def test_remembers_the_options_set_on_the_page(tmp_path: Path, options: settings.Settings) -> None:
    path = tmp_path / "settings.json"
    assert settings.problems(options) == []
    settings.update(path, options)
    assert settings.load(path) == {"clip": 30, **options}


VOLUME_RULE = "volume must be a number from 0 to 1"
ZOOM_RULE = "zoom must be one of 1, 1.25, 1.5, 1.75, 2"
DISCOGS_RULE = "discogs must be true or false"
CHECKED_RULE = "newVersionChecked must be a date and time with a time zone, such as 2026-12-20T09:30:00Z"
CRATES_RULE = "crates must be one of 20, 30, 40, 50, 60, 80"
STEPS_RULE = "firstSteps must be hidden or a list of different steps from play, tidy, decks"


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"auto": "yes"}, "auto must be true or false"),
        ({"textMouse": 1}, "textMouse must be true or false"),
        ({"muted": None}, "muted must be true or false"),
        ({"shuffle": 0}, "shuffle must be true or false"),
        ({"discogs": 1}, DISCOGS_RULE),
        ({"discogs": "true"}, DISCOGS_RULE),
        ({"discogs": None}, DISCOGS_RULE),
        ({"newVersions": "true"}, "newVersions must be true or false"),
        ({"newVersions": None}, "newVersions must be true or false"),
        ({"newVersionChecked": "2026-12-20T09:30:00"}, CHECKED_RULE),
        ({"newVersionChecked": "2026-12-20"}, CHECKED_RULE),
        ({"newVersionChecked": "last Tuesday"}, CHECKED_RULE),
        ({"newVersionChecked": 1766223000}, CHECKED_RULE),
        ({"newVersionChecked": None}, CHECKED_RULE),
        ({"volume": 1.5}, VOLUME_RULE),
        ({"volume": -0.1}, VOLUME_RULE),
        ({"volume": True}, VOLUME_RULE),
        ({"volume": "0.5"}, VOLUME_RULE),
        ({"volume": math.nan}, VOLUME_RULE),
        ({"volume": math.inf}, VOLUME_RULE),
        ({"zoom": 1.1}, ZOOM_RULE),
        ({"zoom": 0}, ZOOM_RULE),
        ({"zoom": 3}, ZOOM_RULE),
        ({"zoom": True}, ZOOM_RULE),
        ({"zoom": "1.5"}, ZOOM_RULE),
        ({"zoom": None}, ZOOM_RULE),
        ({"zoom": math.nan}, ZOOM_RULE),
        ({"crates": 45}, CRATES_RULE),
        ({"crates": 40.0}, CRATES_RULE),
        ({"crates": True}, CRATES_RULE),
        ({"crates": "40"}, CRATES_RULE),
        ({"crates": None}, CRATES_RULE),
        ({"firstSteps": "done"}, STEPS_RULE),
        ({"firstSteps": ["dance"]}, STEPS_RULE),
        ({"firstSteps": ["play", "play"]}, STEPS_RULE),
        ({"firstSteps": [1]}, STEPS_RULE),
        ({"firstSteps": None}, STEPS_RULE),
    ],
)
def test_refuses_options_it_cannot_use(changes: dict[str, object], error: str) -> None:
    assert settings.problems(changes) == [error]


@pytest.mark.parametrize(
    ("stored", "on"),
    [(None, False), ("{}", False), ('{"discogs": false}', False), ('{"discogs": "yes"}', False), ('{"discogs": true}', True)],
)
def test_looks_up_discogs_only_when_turned_on(tmp_path: Path, stored: str | None, on: bool) -> None:
    path = tmp_path / "settings.json"
    if stored is not None:
        path.write_text(stored)
    assert settings.discogs_on(path) is on


def test_keeps_both_changes_when_two_saves_overlap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "settings.json"
    load = settings.load
    read, carry_on = threading.Event(), threading.Event()

    def pausing_after_the_first_read(target: Path) -> settings.Settings:
        loaded = load(target)
        if not read.is_set():
            read.set()
            carry_on.wait(5)
        return loaded

    monkeypatch.setattr(settings, "load", pausing_after_the_first_read)
    first = threading.Thread(target=settings.update, args=(path, {"clip": 60}))
    first.start()
    read.wait(5)
    second = threading.Thread(target=settings.update, args=(path, {"roots": ["/Music/Tunes"]}))
    second.start()
    second.join(0.2)
    carry_on.set()
    first.join(5)
    second.join(5)
    assert load(path) == {"clip": 60, "roots": ["/Music/Tunes"]}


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
        ["/Volumes/DJ USB/Music", "/Users/me/Music/Records"],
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
