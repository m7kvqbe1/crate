import json
from collections.abc import Callable
from pathlib import Path
from typing import Literal, TypedDict

from crate_sort.files import staged

Length = int | Literal["full"]
CLIP_LENGTHS = (15, 30, 60, 120)
LENGTHS: dict[str, Length] = {**{str(seconds): seconds for seconds in CLIP_LENGTHS}, "full": "full"}
DEFAULT_LENGTH = 30
MAX_ROOTS = 20


class Settings(TypedDict, total=False):
    clip: Length
    roots: list[str] | None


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


RULES: dict[str, tuple[Callable[[object], bool], str]] = {
    "clip": (clip_length, f"clip must be one of {', '.join(LENGTHS)}"),
    "roots": (folder_paths, f"roots must be a list of 1 to {MAX_ROOTS} different absolute folder paths"),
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


def update(path: Path, changes: Settings) -> Settings:
    merged: Settings = {**load(path), **changes}
    path.parent.mkdir(parents=True, exist_ok=True)
    with staged(path, ".json") as temp:
        temp.write_text(json.dumps(merged, indent=1), encoding="utf-8")
    return merged
