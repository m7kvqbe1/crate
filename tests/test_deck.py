import json
from datetime import datetime
from pathlib import Path

import pytest

from crate import deck

TRACK = {"kind": "track", "path": "/Music/a.mp3", "queue": ["/Music/a.mp3", "/Music/b.flac"], "clip": 30, "at": 12.5}
MIX = {"kind": "mix", "id": "2026-12-17-warm-up", "at": 1800}
SAVED = "2026-12-17T21:30:00+00:00"
CLIP_RULE = "clip must be one of 15, 30, 60, 120, full"
POSITION_RULE = "at must be a number of seconds from 0"
QUEUE_RULE = f"queue must be a list of up to {deck.MAX_QUEUE} absolute file paths"


def test_has_nothing_on_the_deck_at_first(tmp_path: Path) -> None:
    assert deck.load(tmp_path / "deck.json") is None


@pytest.mark.parametrize("sent", [TRACK, {**TRACK, "clip": "full", "at": 0, "queue": []}, MIX, {**MIX, "at": 0.25}])
def test_remembers_what_was_on_the_deck_and_when(tmp_path: Path, sent: dict[str, object]) -> None:
    path = tmp_path / "deck.json"
    saved = deck.save(path, sent)
    assert saved == {**sent, "saved": saved["saved"]}
    assert datetime.fromisoformat(saved["saved"]).tzinfo is not None
    assert deck.load(path) == saved


def test_replaces_the_last_deck_without_leaving_temp_files(tmp_path: Path) -> None:
    path = tmp_path / "deck.json"
    deck.save(path, TRACK)
    saved = deck.save(path, MIX)
    assert (deck.load(path), list(tmp_path.iterdir())) == (saved, [path])


def test_stamps_the_time_itself_rather_than_keeping_one_sent(tmp_path: Path) -> None:
    saved = deck.save(tmp_path / "deck.json", {**MIX, "saved": "yesterday"})
    assert saved["saved"] != "yesterday"


def test_forgets_the_deck(tmp_path: Path) -> None:
    path = tmp_path / "deck.json"
    deck.save(path, MIX)
    deck.forget(path)
    deck.forget(path)
    assert (deck.load(path), path.exists()) == (None, False)


@pytest.mark.parametrize(("sent", "clears"), [(None, True), ({}, True), (MIX, False), ([], False), ({"kind": None}, False)])
def test_clears_on_null_or_an_empty_object(sent: object, clears: bool) -> None:
    assert deck.clearing(sent) is clears


@pytest.mark.parametrize(
    "stored",
    [
        "{not json",
        "null",
        "[1, 2]",
        json.dumps(TRACK),
        json.dumps({**TRACK, "saved": "a while ago"}),
        json.dumps({**TRACK, "saved": "2026-12-17T21:30:00"}),
        json.dumps({**TRACK, "saved": 1765999800}),
        json.dumps({**TRACK, "saved": SAVED, "clip": 45}),
        json.dumps({**TRACK, "saved": SAVED, "path": "Music/a.mp3"}),
        json.dumps({**TRACK, "saved": SAVED, "queue": ["/Music/a.mp3", 3]}),
        json.dumps({**TRACK, "saved": SAVED, "volume": 1}),
        json.dumps({**MIX, "saved": SAVED, "id": "../secrets"}),
        json.dumps({**MIX, "saved": SAVED, "at": -1}),
        json.dumps({**MIX, "saved": SAVED, "kind": "radio"}),
        '{"kind": "mix", "id": "a", "at": NaN, "saved": "2026-12-17T21:30:00+00:00"}',
    ],
)
def test_drops_a_deck_it_cannot_use(tmp_path: Path, stored: str) -> None:
    path = tmp_path / "deck.json"
    path.write_text(stored)
    assert deck.load(path) is None


@pytest.mark.parametrize(
    ("sent", "errors"),
    [
        (TRACK, []),
        (MIX, []),
        ({**MIX, "saved": SAVED}, []),
        ([MIX], [deck.NOT_A_DECK]),
        ("mix", [deck.NOT_A_DECK]),
        ({"at": 3}, ["kind must be track or mix"]),
        ({**MIX, "kind": "radio"}, ["kind must be track or mix"]),
        ({**MIX, "kind": ["mix"]}, ["kind must be track or mix"]),
        ({"kind": "mix"}, ["id is missing", "at is missing"]),
        ({**MIX, "path": "/Music/a.mp3"}, ["unknown field path"]),
        ({**MIX, "id": "../secrets"}, ["id must be a mix id"]),
        ({**MIX, "id": ""}, ["id must be a mix id"]),
        ({**MIX, "at": -0.5}, [POSITION_RULE]),
        ({**MIX, "at": True}, [POSITION_RULE]),
        ({**MIX, "at": "12"}, [POSITION_RULE]),
        ({**MIX, "at": float("inf")}, [POSITION_RULE]),
        ({**MIX, "at": float("nan")}, [POSITION_RULE]),
        ({**TRACK, "clip": 45}, [CLIP_RULE]),
        ({**TRACK, "clip": "30"}, [CLIP_RULE]),
        ({**TRACK, "path": "a.mp3"}, ["path must be an absolute file path"]),
        ({**TRACK, "path": None}, ["path must be an absolute file path"]),
        ({**TRACK, "queue": "/Music/a.mp3"}, [QUEUE_RULE]),
        ({**TRACK, "queue": ["/Music/a.mp3", None]}, [QUEUE_RULE]),
        ({**TRACK, "queue": ["/Music/a.mp3", "b.flac"]}, [QUEUE_RULE]),
        ({**TRACK, "queue": [f"/Music/{index}.mp3" for index in range(deck.MAX_QUEUE + 1)]}, [QUEUE_RULE]),
        ({**TRACK, "id": "a-mix"}, ["unknown field id"]),
        (
            {"kind": "track", "path": "a.mp3", "at": -1},
            ["path must be an absolute file path", "queue is missing", "clip is missing", POSITION_RULE],
        ),
    ],
)
def test_explains_a_deck_it_cannot_save(sent: object, errors: list[str]) -> None:
    assert deck.problems(sent) == errors


def test_keeps_a_queue_as_long_as_the_cap(tmp_path: Path) -> None:
    path = tmp_path / "deck.json"
    queue = [f"/Music/{index}.mp3" for index in range(deck.MAX_QUEUE)]
    sent = {**TRACK, "path": queue[0], "queue": queue}
    assert deck.problems(sent) == []
    assert deck.load(path) is None
    deck.save(path, sent)
    assert deck.load(path)["queue"] == queue
