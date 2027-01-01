import json
import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Literal, TypedDict

from crate.files import written

Length = int | Literal["full"]
CLIP_LENGTHS = (15, 30, 60, 120)
LENGTHS: dict[str, Length] = {**{str(seconds): seconds for seconds in CLIP_LENGTHS}, "full": "full"}
DEFAULT_LENGTH = 30
MAX_ROOTS = 20
ZOOMS = (1, 1.25, 1.5, 1.75, 2)
CRATE_COUNTS = (20, 30, 40, 50, 60, 80)
FIRST_STEPS = ("play", "tidy", "decks")
SAVING = threading.Lock()


class Settings(TypedDict, total=False):
    clip: Length
    roots: list[str] | None
    auto: bool
    textMouse: bool
    volume: float
    muted: bool
    zoom: float
    shuffle: bool
    discogs: bool
    newVersions: bool
    newVersionChecked: str
    phone: bool
    crates: int
    firstSteps: list[str] | Literal["hidden"]


DEFAULTS: Settings = {"clip": DEFAULT_LENGTH}


def clip_length(value: object) -> bool:
    return value == "full" or (type(value) is int and value in CLIP_LENGTHS)


def folder_paths(value: object) -> bool:
    return value is None or (
        isinstance(value, list)
        and 1 <= len(value) <= MAX_ROOTS
        and all(isinstance(root, str) and Path(root).is_absolute() for root in value)
        and len({Path(root) for root in value}) == len(value)
    )


def true_or_false(value: object) -> bool:
    return isinstance(value, bool)


def moment(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


def volume_level(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and 0 <= value <= 1


def zoom_level(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and value in ZOOMS


def crate_count(value: object) -> bool:
    return type(value) is int and value in CRATE_COUNTS


def first_steps(value: object) -> bool:
    return value == "hidden" or (
        isinstance(value, list) and all(step in FIRST_STEPS for step in value) and len(set(value)) == len(value)
    )


RULES: dict[str, tuple[Callable[[object], bool], str]] = {
    "clip": (clip_length, f"clip must be one of {', '.join(LENGTHS)}"),
    "roots": (folder_paths, f"roots must be a list of 1 to {MAX_ROOTS} different absolute folder paths"),
    "auto": (true_or_false, "auto must be true or false"),
    "textMouse": (true_or_false, "textMouse must be true or false"),
    "volume": (volume_level, "volume must be a number from 0 to 1"),
    "muted": (true_or_false, "muted must be true or false"),
    "zoom": (zoom_level, f"zoom must be one of {', '.join(map(str, ZOOMS))}"),
    "shuffle": (true_or_false, "shuffle must be true or false"),
    "discogs": (true_or_false, "discogs must be true or false"),
    "newVersions": (true_or_false, "newVersions must be true or false"),
    "phone": (true_or_false, "phone must be true or false"),
    "newVersionChecked": (moment, "newVersionChecked must be a date and time with a time zone, such as 2026-12-20T09:30:00Z"),
    "crates": (crate_count, f"crates must be one of {', '.join(map(str, CRATE_COUNTS))}"),
    "firstSteps": (first_steps, f"firstSteps must be hidden or a list of different steps from {', '.join(FIRST_STEPS)}"),
}


def problem(name: str, value: object) -> str | None:
    if name not in RULES:
        return f"unknown setting {name}"
    check, message = RULES[name]
    return None if check(value) else message


def problems(changes: object) -> list[str]:
    if not isinstance(changes, dict):
        return ["send the settings as a JSON object"]
    found = (problem(name, value) for name, value in changes.items())
    return [message for message in found if message]


def load(path: Path) -> Settings:
    try:
        stored = json.loads(path.read_text())
    except (OSError, ValueError):
        return {**DEFAULTS}
    usable = {name: value for name, value in stored.items() if problem(name, value) is None} if isinstance(stored, dict) else {}
    return {**DEFAULTS, **usable}


def discogs_on(path: Path) -> bool:
    return load(path).get("discogs", False)


def update(path: Path, changes: Settings) -> Settings:
    with SAVING:
        merged: Settings = {**load(path), **changes}
        path.parent.mkdir(parents=True, exist_ok=True)
        written(path, json.dumps(merged, indent=1))
        return merged
