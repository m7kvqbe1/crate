import json
import math
import os
import re
import shutil
import unicodedata
from datetime import datetime
from itertools import count, zip_longest
from pathlib import Path
from typing import TypedDict

import numpy as np
from mutagen.id3 import CHAP, COMM, CTOC, ID3, TALB, TIT2, TPE1, CTOCFlags

from crate.mix.keys import shift_key
from crate.mix.model import BEATS_PER_BAR, Json, MixOptions, Placement, Report, Timeline, Transition, TransitionCheck, encode

PERFORMER = "Crate"
ALBUM = "Crate mixes"
DOCUMENT = "mix.json"
TRACKLIST = "tracklist.txt"
CUE = "mix.cue"
AUDIO = "mix.mp3"
OWNER = ".owner"
MIX_ID = re.compile(r"[0-9A-Za-z-]+")
SLUG_LENGTH = 60
FALLBACK_SLUG = "mix"
PEAK_CEILING = -0.5
LETTERS = str.maketrans(
    {
        "ß": "ss", "æ": "ae", "Æ": "Ae", "œ": "oe", "Œ": "Oe", "ø": "o", "Ø": "O", "ł": "l",
        "Ł": "L", "đ": "d", "Đ": "D", "ð": "d", "Ð": "D", "þ": "th", "Þ": "Th",
    }
)
FRAMES = 75
HOUR = 3600
TEMPO_SHOWN = 0.05
NO_OFFSET = 0xFFFFFFFF
UTF8 = 3


class TrackRow(TypedDict):
    index: int
    path: str
    artist: str
    title: str
    key: str | None
    played_key: str | None
    shift: int
    bpm: float
    tempo: float
    stretch: float
    enters: float
    start: float
    leaves: float
    phase: str
    energy: float
    reason: str


class TransitionRow(TypedDict):
    index: int
    kind: str
    label: str
    origin: float
    swap: float
    end: float
    bars: int
    reasons: list[str]
    check: Json


class Document(TypedDict):
    id: str
    name: str
    created: str
    options: Json
    seconds: float
    file: str | None
    tracks: list[TrackRow]
    transitions: list[TransitionRow]
    report: Json


class Summary(TypedDict):
    id: str
    name: str
    created: str | None
    seconds: float | None
    tracks: int
    clipped: bool
    file: str | None


def slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.translate(LETTERS)).encode("ascii", "ignore").decode()
    words = re.sub(r"[^0-9a-z]+", "-", plain.lower()).strip("-")
    return words[:SLUG_LENGTH].rstrip("-") or FALLBACK_SLUG


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def abandoned(folder: Path) -> bool:
    owner = folder / OWNER
    if (folder / DOCUMENT).exists() or not owner.is_file():
        return False
    text = owner.read_text().strip()
    return text.isdigit() and not alive(int(text))


def being_made(folder: Path) -> bool:
    owner = folder / OWNER
    text = owner.read_text().strip() if owner.is_file() else ""
    return text.isdigit() and alive(int(text))


def folder_named(mixes_dir: Path, mix_id: str) -> Path | None:
    try:
        with os.scandir(mixes_dir) as entries:
            found = [Path(entry.path) for entry in entries if entry.name == mix_id and entry.is_dir(follow_symlinks=False)]
    except OSError:
        return None
    return found[0] if found else None


def sweep(mixes_dir: Path) -> None:
    for folder in mixes_dir.iterdir():
        if folder.is_dir() and abandoned(folder):
            shutil.rmtree(folder, ignore_errors=True)


def claimed(folder: Path) -> bool:
    try:
        folder.mkdir()
    except FileExistsError:
        return False
    (folder / OWNER).write_text(str(os.getpid()))
    return True


def numbered(base: str, number: int) -> str:
    return f"{base}-{number}" if number > 1 else base


def folder_for(mixes_dir: Path, name: str, created: datetime) -> Path:
    mixes_dir.mkdir(parents=True, exist_ok=True)
    sweep(mixes_dir)
    base = f"{created:%Y%m%d-%H%M}-{slug(name)}"
    return next(folder for folder in (mixes_dir / numbered(base, number) for number in count(1)) if claimed(folder))


def at(clock: np.ndarray, beat: int) -> float:
    return round(float(clock[min(max(beat, 0), len(clock) - 1)]), 3)


def percent_change(ratio: float) -> float:
    return round((ratio - 1) * 100, 2) or 0.0


def track_row(index: int, placement: Placement, start: float, clock: np.ndarray) -> TrackRow:
    deck = placement.deck
    choice = deck.choice
    return {
        "index": index,
        "path": choice.path,
        "artist": choice.artist or "",
        "title": choice.title or Path(choice.path).stem,
        "key": choice.key,
        "played_key": shift_key(choice.key, deck.shift),
        "shift": deck.shift,
        "bpm": round(deck.analysis.grid.bpm, 2),
        "tempo": round(deck.tempo, 2),
        "stretch": percent_change(deck.stretch),
        "enters": at(clock, placement.start_beat),
        "start": start,
        "leaves": at(clock, placement.end_beat),
        "phase": choice.phase,
        "energy": round(choice.energy, 3),
        "reason": choice.reason,
    }


def transition_row(index: int, transition: Transition, origin: int, clock: np.ndarray, check: TransitionCheck | None) -> TransitionRow:
    return {
        "index": index,
        "kind": transition.kind,
        "label": transition.label,
        "origin": at(clock, origin),
        "swap": at(clock, origin + BEATS_PER_BAR * transition.swap_bar),
        "end": at(clock, origin + BEATS_PER_BAR * (transition.overlap_bars + transition.gap_bars)),
        "bars": transition.overlap_bars,
        "reasons": list(transition.reasons),
        "check": encode(check) if check else None,
    }


def document(
    mix_id: str,
    name: str,
    created: str,
    options: MixOptions,
    timeline: Timeline,
    report: Report | None,
    file: str | None,
) -> Document:
    clock = timeline.clock
    handovers = tuple(zip(timeline.transitions, timeline.origins))
    starts = (0, *(origin + BEATS_PER_BAR * transition.swap_bar for transition, origin in handovers))
    checks = report.transitions[: len(handovers)] if report else ()
    return {
        "id": mix_id,
        "name": name,
        "created": created,
        "options": encode(options),
        "seconds": round(report.seconds if report else timeline.seconds, 3),
        "file": file,
        "tracks": [
            track_row(index, placement, at(clock, start), clock)
            for index, (placement, start) in enumerate(zip(timeline.placements, starts), 1)
        ],
        "transitions": [
            transition_row(index, transition, origin, clock, check)
            for index, ((transition, origin), check) in enumerate(zip_longest(handovers, checks), 1)
        ],
        "report": encode(report) if report else None,
    }


def stamp(seconds: float, hours: bool) -> str:
    whole = math.floor(max(seconds, 0.0) + 0.5)
    return f"{whole // HOUR}:{whole // 60 % 60:02d}:{whole % 60:02d}" if hours else f"{whole // 60:02d}:{whole % 60:02d}"


def billing(row: TrackRow) -> str:
    return " – ".join(part for part in (row["artist"], row["title"]) if part)


def key_text(row: TrackRow) -> str:
    key, played = row["key"], row["played_key"]
    return f"{key} → {played}" if key and played and played != key else key or ""


def tempo_text(row: TrackRow) -> str:
    bpm, tempo = row["bpm"], row["tempo"]
    return f"{bpm:.1f} → {tempo:.1f} BPM" if abs(tempo - bpm) >= TEMPO_SHOWN else f"{bpm:.1f} BPM"


def track_line(row: TrackRow, hours: bool) -> str:
    facts = ", ".join(part for part in (key_text(row), tempo_text(row)) if part)
    return f"{stamp(row['start'], hours)}  {billing(row)}  ({facts})"


def handover_title(row: TransitionRow) -> str:
    return f"{row['label']}, {row['bars']} bars" if row["bars"] else row["label"]


def handover(row: TransitionRow) -> str:
    return " · ".join([handover_title(row), *row["reasons"]])


def tracklist(document: Document) -> str:
    hours = document["seconds"] >= HOUR
    indent = " " * (len(stamp(0.0, hours)) + 2)
    return "".join(
        f"{track_line(row, hours)}\n" + (f"{indent}↳ {handover(transition)}\n" if transition else "")
        for row, transition in zip_longest(document["tracks"], document["transitions"])
    )


def cue_time(seconds: float) -> str:
    frames = math.floor(max(seconds, 0.0) * FRAMES + 0.5)
    return f"{frames // (60 * FRAMES):02d}:{frames // FRAMES % 60:02d}:{frames % FRAMES:02d}"


def quoted(text: str) -> str:
    return '"' + " ".join(text.replace('"', "'").split()) + '"'


def cue_sheet(document: Document) -> str:
    head = (f"PERFORMER {quoted(PERFORMER)}", f"TITLE {quoted(document['name'])}", f"FILE {quoted(document['file'] or AUDIO)} MP3")
    tracks = (
        line
        for row in document["tracks"]
        for line in (
            f"  TRACK {row['index']:02d} AUDIO",
            f"    TITLE {quoted(row['title'])}",
            f"    PERFORMER {quoted(row['artist'])}",
            f"    INDEX 01 {cue_time(row['start'])}",
        )
    )
    return "\n".join((*head, *tracks)) + "\n"


def milliseconds(seconds: float) -> int:
    return max(round(seconds * 1000), 0)


def chapters(document: Document) -> list[CHAP]:
    rows = document["tracks"]
    ends = [*(row["start"] for row in rows[1:]), document["seconds"]]
    return [
        CHAP(
            element_id=f"chp{row['index']}",
            start_time=milliseconds(row["start"]),
            end_time=milliseconds(max(end, row["start"])),
            start_offset=NO_OFFSET,
            end_offset=NO_OFFSET,
            sub_frames=[TIT2(encoding=UTF8, text=[billing(row)])],
        )
        for row, end in zip(rows, ends)
    ]


def tag(mp3: Path, document: Document) -> None:
    marks = chapters(document)
    contents = CTOC(
        element_id="toc",
        flags=CTOCFlags.TOP_LEVEL | CTOCFlags.ORDERED,
        child_element_ids=[mark.element_id for mark in marks],
        sub_frames=[TIT2(encoding=UTF8, text=[document["name"]])],
    )
    frames = [
        TIT2(encoding=UTF8, text=[document["name"]]),
        TPE1(encoding=UTF8, text=[PERFORMER]),
        TALB(encoding=UTF8, text=[ALBUM]),
        COMM(encoding=UTF8, lang="eng", desc="", text=[tracklist(document)]),
        contents,
        *marks,
    ]
    tags = ID3()
    for frame in frames:
        tags.add(frame)
    tags.update_to_v23()
    tags.save(str(mp3), v2_version=3)


def finite(value: Json) -> Json:
    if isinstance(value, dict):
        return {key: finite(item) for key, item in value.items()}
    if isinstance(value, list):
        return [finite(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def write(folder: Path, document: Document) -> None:
    (folder / TRACKLIST).write_text(tracklist(document), encoding="utf-8")
    if document["file"]:
        (folder / CUE).write_text(cue_sheet(document), encoding="utf-8")
    if (folder / AUDIO).is_file():
        tag(folder / AUDIO, document)
    staged = folder / f"{DOCUMENT}.tmp"
    staged.write_text(json.dumps(finite(dict(document)), ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(staged, folder / DOCUMENT)
    (folder / OWNER).unlink(missing_ok=True)


def read(path: Path) -> Document | None:
    try:
        found = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    return found if isinstance(found, dict) else None


def summary(mix_id: str, found: Document) -> Summary:
    report = found.get("report")
    tracks = found.get("tracks")
    return {
        "id": mix_id,
        "name": found.get("name") or mix_id,
        "created": found.get("created"),
        "seconds": found.get("seconds"),
        "tracks": len(tracks) if isinstance(tracks, list) else 0,
        "clipped": clipped(report),
        "file": found.get("file"),
    }


def list_mixes(mixes_dir: Path) -> list[Summary]:
    found = {path.parent.name: read(path) for path in mixes_dir.glob(f"*/{DOCUMENT}") if MIX_ID.fullmatch(path.parent.name)}
    summaries = [summary(mix_id, item) for mix_id, item in found.items() if item is not None]
    return sorted(summaries, key=lambda item: (str(item["created"] or ""), item["id"]), reverse=True)


def load(mixes_dir: Path, mix_id: str) -> Document | None:
    return read(mixes_dir / mix_id / DOCUMENT) if MIX_ID.fullmatch(mix_id) else None


def level(report: dict[str, Json], name: str) -> float:
    value = report.get(name)
    return float(value) if isinstance(value, int | float) else 0.0


def clipped(report: Json) -> bool:
    peak = report.get("peak_dbtp") if isinstance(report, dict) else None
    return isinstance(peak, int | float) and peak > PEAK_CEILING


def check_line(row: TransitionRow, check: Json) -> str:
    notes = check.get("notes") if isinstance(check, dict) else None
    said = (" · ".join(map(str, notes)) or "nothing noted") if isinstance(notes, list) else "not checked"
    return f"  {row['index']}. {handover_title(row)}: {said}"


def quality(document: Document) -> str:
    report = document["report"]
    if not isinstance(report, dict):
        return "Planned only: no audio was rendered."
    listed = report.get("transitions")
    checks = [*(listed if isinstance(listed, list) else []), *([None] * len(document["transitions"]))]
    warning = f", above {PEAK_CEILING} dBTP so it may clip" if clipped(report) else ""
    heading = f"QA: {level(report, 'lufs'):.1f} LUFS, peak {level(report, 'peak_dbtp'):.1f} dBTP{warning}"
    return "\n".join([heading, *(check_line(row, row["check"] or check) for row, check in zip(document["transitions"], checks))])
