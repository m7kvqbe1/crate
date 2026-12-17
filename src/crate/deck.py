import json
import math
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Literal, TypedDict

from crate import settings
from crate.files import staged
from crate.mix.outputs import MIX_ID
from crate.pipeline import now

MAX_QUEUE = 50_000
NOT_A_DECK = "send the deck as a JSON object, or null to clear it"
STAMPED = {"kind", "saved"}


class TrackDeck(TypedDict):
    kind: Literal["track"]
    path: str
    queue: list[str]
    clip: settings.Length
    at: float
    saved: str


class MixDeck(TypedDict):
    kind: Literal["mix"]
    id: str
    at: float
    saved: str


Deck = TrackDeck | MixDeck
Rules = dict[str, tuple[Callable[[object], bool], str]]


def file_path(value: object) -> bool:
    return isinstance(value, str) and Path(value).is_absolute()


def file_paths(value: object) -> bool:
    return isinstance(value, list) and len(value) <= MAX_QUEUE and all(file_path(path) for path in value)


def mix_id(value: object) -> bool:
    return isinstance(value, str) and MIX_ID.fullmatch(value) is not None


def seconds(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


POSITION = (seconds, "at must be a number of seconds from 0")
SHAPES: dict[str, Rules] = {
    "track": {
        "path": (file_path, "path must be an absolute file path"),
        "queue": (file_paths, f"queue must be a list of up to {MAX_QUEUE} absolute file paths"),
        "clip": settings.RULES["clip"],
        "at": POSITION,
    },
    "mix": {
        "id": (mix_id, "id must be a mix id"),
        "at": POSITION,
    },
}


def field_problem(rules: Rules, name: str, deck: dict[str, object]) -> str | None:
    if name not in rules:
        return f"unknown field {name}"
    if name not in deck:
        return f"{name} is missing"
    check, message = rules[name]
    return None if check(deck[name]) else message


def problems(deck: object) -> list[str]:
    if not isinstance(deck, dict):
        return [NOT_A_DECK]
    kind = deck.get("kind")
    rules = SHAPES.get(kind) if isinstance(kind, str) else None
    if rules is None:
        return [f"kind must be {' or '.join(SHAPES)}"]
    names = [*rules, *(name for name in deck if name not in rules and name not in STAMPED)]
    found = (field_problem(rules, name, deck) for name in names)
    return [message for message in found if message]


def clearing(deck: object) -> bool:
    return deck is None or deck == {}


def saved_time(value: object) -> bool:
    try:
        return isinstance(value, str) and datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


def load(path: Path) -> Deck | None:
    try:
        stored = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    usable = isinstance(stored, dict) and saved_time(stored.get("saved")) and not problems(stored)
    return stored if usable else None


def save(path: Path, deck: dict[str, object]) -> Deck:
    stamped = {**deck, "saved": now()}
    path.parent.mkdir(parents=True, exist_ok=True)
    with staged(path, ".json") as temp:
        temp.write_text(json.dumps(stamped), encoding="utf-8")
    return stamped


def forget(path: Path) -> None:
    path.unlink(missing_ok=True)
