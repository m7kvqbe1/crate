import json
import os
import re
import subprocess
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from mutagen.id3 import ID3
from mutagen.mp3 import MP3

from crate.mix import audio, outputs, timeline
from crate.mix.model import (
    Analysis,
    Choice,
    Deck,
    Grid,
    MixOptions,
    Phase,
    Report,
    Section,
    Structure,
    Timeline,
    Transition,
    TransitionCheck,
    encode,
)

NAME = "House journey"
CREATED = "2026-12-15T01:00:00"
OPTIONS = MixOptions(family="House", minutes=6.0)
MIX_ID = re.compile(r"[0-9A-Za-z-]+")


def structure(bars: int = 128) -> Structure:
    return Structure(
        bars=bars,
        intro_end=16,
        arrangement_start=16,
        arrangement_end=bars - 16,
        outro_start=bars - 16,
        phrase_offset=0,
        sections=(Section(64, 72, "breakdown"),),
        low=(0.0,) * bars,
        mid=(0.0,) * bars,
        high=(0.0,) * bars,
        loudness=(-9.0,) * bars,
        vocal=(0.1,) * bars,
    )


def deck(path: str, artist: str | None, title: str | None, key: str | None, bpm: float, shift: int, phase: Phase, energy: float, reason: str) -> Deck:
    choice = Choice(path, artist, title, key, bpm, "House", energy, energy, 120.0, phase, reason, 200.0)
    grid = Grid(bpm, 0.1, True, 2.0, 0.9)
    return Deck(choice, Analysis(path, 300.0, grid, structure(), -9.0, -0.5), 120.0, shift, -5.0)


def handover(kind: str, exit_bar: int, entry_bar: int, overlap: int, gap: int, swap: int, reason: str) -> Transition:
    return Transition(kind, exit_bar, entry_bar, overlap, gap, swap, (), (), (reason,), 0.0)


def planned() -> Timeline:
    decks = (
        deck("/music/a.flac", "Artist A", "Opener", "8A", 125.0, 0, "warm-up", 0.31, "start"),
        deck("/music/b.flac", "Roman Flügel", "D.I.S.C.O", "8A", 119.0, 1, "build", 0.5, "+1 key, sound 0.86, lifts"),
        deck("/music/c.flac", None, None, None, 120.0, 0, "peak", 0.9, "key unknown, sound 0.70, lifts"),
    )
    chain = (
        handover("blend", 64, 16, 16, 0, 8, "B's bass drops on the swap"),
        handover("echo_out", 80, 8, 0, 1, 1, "no clean blend fits"),
    )
    return timeline.build(decks, chain, 0, 72, ())


def check(index: int, notes: tuple[str, ...] = ()) -> TransitionCheck:
    return TransitionCheck(index, 1.2, 0.4, 1, 0.6, -1.1, None, notes)


def planned_document() -> outputs.Document:
    return outputs.document("20261215-0100-house-journey", NAME, CREATED, OPTIONS, planned(), None, None)


def rendered_document(report: Report) -> outputs.Document:
    return outputs.document("20261215-0100-house-journey", NAME, CREATED, OPTIONS, planned(), report, "mix.mp3")


REPORT = Report(354.2, -14.0, -1.1, (check(1), check(2, ("kicks 7 ms apart",))))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("House journey", "house-journey"),
        ("Electro & Breaks journey", "electro-breaks-journey"),
        ("Roman Flügel – D.I.S.C.O", "roman-flugel-d-i-s-c-o"),
        ("Straße Røyksopp Æther", "strasse-royksopp-aether"),
        ("warm-up/peak: 2026!", "warm-up-peak-2026"),
        ("東京", "mix"),
        ("  --  ", "mix"),
        ("A" * 80, "a" * 60),
        ("a" * 59 + " b", "a" * 59),
    ],
)
def test_slugs_keep_only_letters_digits_and_dashes(text: str, expected: str) -> None:
    found = outputs.slug(text)
    assert found == expected
    assert MIX_ID.fullmatch(found)


def test_claims_a_fresh_folder_for_each_mix(tmp_path: Path) -> None:
    created = datetime(2026, 12, 15, 1, 0, 30)
    folders = [outputs.folder_for(tmp_path / "mixes", "Electro & Breaks journey", created) for _ in range(3)]
    assert [folder.name for folder in folders] == [
        "20261215-0100-electro-breaks-journey",
        "20261215-0100-electro-breaks-journey-2",
        "20261215-0100-electro-breaks-journey-3",
    ]
    assert all(folder.is_dir() and folder.parent == tmp_path / "mixes" for folder in folders)


def test_clears_away_mixes_whose_maker_stopped_before_finishing(tmp_path: Path) -> None:
    mixes = tmp_path / "mixes"
    ended = subprocess.Popen([sys.executable, "-c", "pass"])
    ended.wait()
    abandoned = outputs.folder_for(mixes, "abandoned", datetime(2026, 12, 15, 1, 0))
    (abandoned / "mix.mp3").write_bytes(b"half an mp3")
    finished = outputs.folder_for(mixes, "finished", datetime(2026, 12, 15, 1, 5))
    (finished / "mix.json").write_text("{}")
    for folder in (abandoned, finished):
        (folder / ".owner").write_text(str(ended.pid))
    rendering = outputs.folder_for(mixes, "rendering", datetime(2026, 12, 15, 1, 10))
    (mixes / "20261215-0115-made-by-hand").mkdir()
    latest = outputs.folder_for(mixes, "latest", datetime(2026, 12, 15, 2, 0))
    assert sorted(path.name for path in mixes.iterdir()) == sorted(
        [finished.name, rendering.name, "20261215-0115-made-by-hand", latest.name]
    )


def ended_pid() -> int:
    ended = subprocess.Popen([sys.executable, "-c", "pass"])
    ended.wait()
    return ended.pid


@pytest.mark.parametrize(("owner", "made"), [("{mine}", True), ("{ended}", False), ("pid?", False), (None, False)])
def test_knows_which_mixes_are_still_being_made(tmp_path: Path, owner: str | None, made: bool) -> None:
    if owner is not None:
        (tmp_path / ".owner").write_text(owner.format(mine=os.getpid(), ended=ended_pid()))
    assert outputs.being_made(tmp_path) is made


@pytest.mark.parametrize(
    ("name", "found"),
    [
        ("20261216-1623-techno-flat", True),
        ("20261216-1623-TECHNO-FLAT", False),
        ("20261216-1624-linked", False),
        ("20261216-1625-file", False),
        ("20261216-1626-missing", False),
    ],
)
def test_finds_only_real_folders_named_exactly(tmp_path: Path, name: str, found: bool) -> None:
    (tmp_path / "20261216-1623-techno-flat").mkdir()
    (tmp_path / "20261216-1624-linked").symlink_to(tmp_path / "20261216-1623-techno-flat")
    (tmp_path / "20261216-1625-file").write_text("{}")
    assert outputs.folder_named(tmp_path, name) == (tmp_path / name if found else None)


def test_finds_no_folder_before_the_first_mix(tmp_path: Path) -> None:
    assert outputs.folder_named(tmp_path / "mixes", "20261216-1623-techno-flat") is None


def test_documents_tracks_in_mix_seconds() -> None:
    assert planned_document()["tracks"] == [
        {"index": 1, "path": "/music/a.flac", "artist": "Artist A", "title": "Opener", "key": "8A", "played_key": "8A", "shift": 0,
         "bpm": 125.0, "tempo": 120.0, "stretch": -4.0, "enters": 0.0, "start": 0.0, "leaves": 128.0, "phase": "warm-up",
         "energy": 0.31, "reason": "start"},
        {"index": 2, "path": "/music/b.flac", "artist": "Roman Flügel", "title": "D.I.S.C.O", "key": "8A", "played_key": "3A",
         "shift": 1, "bpm": 119.0, "tempo": 120.0, "stretch": 0.84, "enters": 96.0, "start": 112.0, "leaves": 224.0, "phase": "build",
         "energy": 0.5, "reason": "+1 key, sound 0.86, lifts"},
        {"index": 3, "path": "/music/c.flac", "artist": "", "title": "c", "key": None, "played_key": None, "shift": 0, "bpm": 120.0,
         "tempo": 120.0, "stretch": 0.0, "enters": 226.0, "start": 226.0, "leaves": 354.0, "phase": "peak", "energy": 0.9,
         "reason": "key unknown, sound 0.70, lifts"},
    ]


@pytest.mark.parametrize(("ratio", "shown"), [(0.96, "-4.0"), (1.0084, "0.84"), (1.0, "0.0"), (1 - 1e-9, "0.0"), (1 + 1e-9, "0.0")])
def test_shows_stretch_as_a_percentage_without_a_negative_zero(ratio: float, shown: str) -> None:
    assert str(outputs.percent_change(ratio)) == shown


def test_documents_each_transition_from_origin_to_end() -> None:
    assert planned_document()["transitions"] == [
        {"index": 1, "kind": "blend", "label": "bass swap", "origin": 96.0, "swap": 112.0, "end": 128.0, "bars": 16,
         "reasons": ["B's bass drops on the swap"], "check": None},
        {"index": 2, "kind": "echo_out", "label": "echo out", "origin": 224.0, "swap": 226.0, "end": 226.0, "bars": 0,
         "reasons": ["no clean blend fits"], "check": None},
    ]


@pytest.mark.parametrize(
    ("report", "file", "seconds", "checks"),
    [
        (None, None, 354.0, [None, None]),
        (REPORT, "mix.mp3", 354.2, [encode(REPORT.transitions[0]), encode(REPORT.transitions[1])]),
        (Report(354.1, -14.0, -1.0, (check(1),)), "mix.mp3", 354.1, [encode(check(1)), None]),
    ],
)
def test_documents_the_mix_in_the_schema_the_page_reads(report: Report | None, file: str | None, seconds: float, checks: list[object]) -> None:
    found = outputs.document("20261215-0100-house-journey", NAME, CREATED, OPTIONS, planned(), report, file)
    assert list(found) == ["id", "name", "created", "options", "seconds", "file", "tracks", "transitions", "report"]
    assert (found["id"], found["name"], found["created"], found["file"], found["seconds"]) == (
        "20261215-0100-house-journey", NAME, CREATED, file, seconds,
    )
    assert found["options"] == encode(OPTIONS)
    assert [row["check"] for row in found["transitions"]] == checks
    assert found["report"] == (encode(report) if report else None)
    assert json.loads(json.dumps(found)) == found


def test_lists_tracks_with_their_handovers() -> None:
    assert outputs.tracklist(planned_document()) == (
        "00:00  Artist A – Opener  (8A, 125.0 → 120.0 BPM)\n"
        "       ↳ bass swap, 16 bars · B's bass drops on the swap\n"
        "01:52  Roman Flügel – D.I.S.C.O  (8A → 3A, 119.0 → 120.0 BPM)\n"
        "       ↳ echo out · no clean blend fits\n"
        "03:46  c  (120.0 BPM)\n"
    )


def test_lists_hour_long_mixes_with_hours_on_every_line() -> None:
    lines = outputs.tracklist({**planned_document(), "seconds": 3700.0}).splitlines()
    assert lines[0] == "0:00:00  Artist A – Opener  (8A, 125.0 → 120.0 BPM)"
    assert lines[1].startswith(" " * 9 + "↳ bass swap")
    assert lines[2].startswith("0:01:52  Roman")


@pytest.mark.parametrize(
    ("seconds", "hours", "expected"),
    [(0.0, False, "00:00"), (59.5, False, "01:00"), (3599.4, False, "59:59"), (65.0, True, "0:01:05"), (4321.0, True, "1:12:01"), (-3.0, False, "00:00")],
)
def test_stamps_tracklist_times(seconds: float, hours: bool, expected: str) -> None:
    assert outputs.stamp(seconds, hours) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0.0, "00:00:00"),
        (1.0, "00:01:00"),
        (0.0133, "00:00:01"),
        (61.5, "01:01:38"),
        (59.999, "01:00:00"),
        (3725.04, "62:05:03"),
    ],
)
def test_counts_cue_indexes_in_75ths_of_a_second(seconds: float, expected: str) -> None:
    assert outputs.cue_time(seconds) == expected


def test_writes_a_cue_sheet_with_one_index_per_track() -> None:
    assert outputs.cue_sheet(rendered_document(REPORT)) == (
        'PERFORMER "Crate"\nTITLE "House journey"\nFILE "mix.mp3" MP3\n'
        '  TRACK 01 AUDIO\n    TITLE "Opener"\n    PERFORMER "Artist A"\n    INDEX 01 00:00:00\n'
        '  TRACK 02 AUDIO\n    TITLE "D.I.S.C.O"\n    PERFORMER "Roman Flügel"\n    INDEX 01 01:52:00\n'
        '  TRACK 03 AUDIO\n    TITLE "c"\n    PERFORMER ""\n    INDEX 01 03:46:00\n'
    )


def test_keeps_quotes_and_line_breaks_out_of_cue_strings() -> None:
    assert outputs.quoted('The "Dub"\nMix') == "\"The 'Dub' Mix\""


def tiny_mp3(path: Path, seconds: float = 2.0) -> Path:
    t = np.arange(round(seconds * 44100)) / 44100
    tone = (0.1 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    audio.write_mp3(path, [np.stack([tone, tone])])
    return path


def test_tags_the_mp3_with_readable_chapters(tmp_path: Path) -> None:
    found = rendered_document(REPORT)
    mp3 = tiny_mp3(tmp_path / "mix.mp3")
    outputs.tag(mp3, found)
    tags = ID3(mp3)
    assert tags.version == (2, 3, 0)
    assert (str(tags["TIT2"]), str(tags["TPE1"]), str(tags["TALB"])) == (NAME, "Crate", "Crate mixes")
    assert tags.getall("COMM")[0].text[0] == outputs.tracklist(found)
    assert tags.getall("CTOC")[0].child_element_ids == ["chp1", "chp2", "chp3"]
    chapters = sorted(tags.getall("CHAP"), key=lambda chapter: chapter.start_time)
    assert [(chapter.start_time, chapter.end_time, str(chapter.sub_frames["TIT2"])) for chapter in chapters] == [
        (0, 112000, "Artist A – Opener"),
        (112000, 226000, "Roman Flügel – D.I.S.C.O"),
        (226000, 354200, "c"),
    ]
    assert MP3(mp3).info.length == pytest.approx(2.0, abs=0.1)


def test_writes_mix_json_last_and_atomically(tmp_path: Path) -> None:
    tiny_mp3(tmp_path / "mix.mp3")
    found = {**rendered_document(REPORT), "report": {**encode(REPORT), "lufs": float("-inf")}}
    outputs.write(tmp_path, found)
    assert sorted(path.name for path in tmp_path.iterdir()) == ["mix.cue", "mix.json", "mix.mp3", "tracklist.txt"]
    written = json.loads((tmp_path / "mix.json").read_text())
    assert written == {**found, "report": {**encode(REPORT), "lufs": None}}
    assert (tmp_path / "tracklist.txt").read_text() == outputs.tracklist(found)
    assert (tmp_path / "mix.cue").read_text() == outputs.cue_sheet(found)
    assert str(ID3(tmp_path / "mix.mp3")["TIT2"]) == NAME
    stamps = {path.name: path.stat().st_mtime_ns for path in tmp_path.iterdir()}
    assert stamps["mix.json"] >= max(stamps.values())


def test_writes_a_tracklist_but_no_cue_sheet_for_a_plan(tmp_path: Path) -> None:
    folder = outputs.folder_for(tmp_path, NAME, datetime(2026, 12, 15, 1, 0))
    outputs.write(folder, planned_document())
    assert sorted(path.name for path in folder.iterdir()) == ["mix.json", "tracklist.txt"]
    assert outputs.load(tmp_path, folder.name) == json.loads(json.dumps(planned_document()))


def saved(mixes_dir: Path, mix_id: str, name: str, created: str, peak: float | None) -> None:
    folder = mixes_dir / mix_id
    folder.mkdir(parents=True)
    report = None if peak is None else {**encode(REPORT), "peak_dbtp": peak}
    document = {**planned_document(), "id": mix_id, "name": name, "created": created, "report": report, "file": report and "mix.mp3"}
    (folder / "mix.json").write_text(json.dumps(document))


def test_lists_mixes_newest_first(tmp_path: Path) -> None:
    saved(tmp_path, "20261213-2100-house-journey", "House journey", "2026-12-13T21:00:00", -1.1)
    saved(tmp_path, "20261215-0900-techno-rise", "Techno rise", "2026-12-15T09:00:00", None)
    saved(tmp_path, "20261214-2315-house-peak", "House peak", "2026-12-14T23:15:00", -0.3)
    saved(tmp_path, "not a mix", "Stray", "2026-12-16T09:00:00", -1.1)
    (tmp_path / "20261214-2330-broken").mkdir()
    (tmp_path / "20261214-2330-broken" / "mix.json").write_text('{"id": ')
    (tmp_path / "20261214-2340-rendering").mkdir()
    assert outputs.list_mixes(tmp_path) == [
        {"id": "20261215-0900-techno-rise", "name": "Techno rise", "created": "2026-12-15T09:00:00", "seconds": 354.0, "tracks": 3,
         "clipped": False, "file": None},
        {"id": "20261214-2315-house-peak", "name": "House peak", "created": "2026-12-14T23:15:00", "seconds": 354.0, "tracks": 3,
         "clipped": True, "file": "mix.mp3"},
        {"id": "20261213-2100-house-journey", "name": "House journey", "created": "2026-12-13T21:00:00", "seconds": 354.0, "tracks": 3,
         "clipped": False, "file": "mix.mp3"},
    ]


def test_lists_nothing_before_the_first_mix(tmp_path: Path) -> None:
    assert outputs.list_mixes(tmp_path / "mixes") == []


@pytest.mark.parametrize(
    ("mix_id", "found"),
    [("20261213-2100-house-journey", True), ("20261201-0000-missing", False), ("..", False), ("not a mix", False), ("a/b", False)],
)
def test_loads_a_mix_only_by_a_safe_id(tmp_path: Path, mix_id: str, found: bool) -> None:
    saved(tmp_path, "20261213-2100-house-journey", "House journey", "2026-12-13T21:00:00", -1.1)
    saved(tmp_path, "not a mix", "Stray", "2026-12-16T09:00:00", -1.1)
    loaded = outputs.load(tmp_path, mix_id)
    assert (loaded is not None) == found
    assert loaded is None or loaded["id"] == mix_id


@pytest.mark.parametrize(
    ("report", "expected"),
    [
        (None, "Planned only: no audio was rendered."),
        (
            REPORT,
            "QA: -14.0 LUFS, peak -1.1 dBTP\n  1. bass swap, 16 bars: nothing noted\n  2. echo out: kicks 7 ms apart",
        ),
        (
            replace(REPORT, peak_dbtp=-0.3),
            "QA: -14.0 LUFS, peak -0.3 dBTP, above -0.5 dBTP so it may clip\n  1. bass swap, 16 bars: nothing noted\n  2. echo out: kicks 7 ms apart",
        ),
    ],
)
def test_sums_up_the_quality_checks(report: Report | None, expected: str) -> None:
    found = rendered_document(report) if report else planned_document()
    assert outputs.quality(found) == expected
