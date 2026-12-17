import json
import re
import sqlite3
import urllib.error
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import groupby
from pathlib import Path
from typing import Literal, TypedDict

from crate import db, discogs, progress, tagging
from crate.config import Config
from crate.discogs import Credit, Release, Track, normalise, similarity
from crate.files import written

Confidence = Literal["high", "medium", "low", "none"]
CONFIDENCES: tuple[Confidence, ...] = ("high", "medium", "low", "none")
DISAMBIGUATION = re.compile(r" \(\d+\)$")
DISC_TRACK = re.compile(r"(?:cd|disc|dvd)?(\d{1,2})[-.](\d{1,3})")
NAME_PREFIX = re.compile(r"\s*(\d{1,2}-\d{1,3}|[a-z]{1,2}\d{1,2}|\d{1,4})(?![.,]\d)(?=[\s._)-]|$)[\s._)-]*", re.IGNORECASE)
NAME_MIDDLE = re.compile(r" - ([a-z]{0,2}\d{1,2}|[a-z]) - ", re.IGNORECASE)
SIDE = re.compile(r"[a-z]{1,2}\d{0,2}")
BRACKETS = re.compile(r"\s*[(\[].*?[)\]]")
GENERIC = re.compile(r"(?:track|untitled|audio)?[\s_-]*\d*", re.IGNORECASE)
ORIGINAL = re.compile(r"\s*[(\[]original(?: mix| version)?[)\]]", re.IGNORECASE)
MIN_SCORE = 2

Key = tuple[object, ...]


@dataclass(frozen=True)
class Entry:
    index: int
    track: Track
    seconds: float | None


@dataclass(frozen=True)
class Song:
    path: str
    order: int
    number: str | None
    disc: str | None
    title: str | None
    seconds: float | None


@dataclass(frozen=True)
class Signals:
    position: bool
    title: float
    base: float
    seconds: float | None
    order: bool
    titled: bool

    @property
    def score(self) -> float:
        return (
            4 * self.position
            + title_points(self.title, self.base, self.titled)
            + duration_points(self.seconds)
            + self.order
        )


@dataclass(frozen=True)
class Pairing:
    song: Song
    entry: Entry | None
    signals: Signals | None
    confidence: Confidence
    reasons: list[str]


class PlanFile(TypedDict):
    path: str
    size: int | None
    mtime_ns: int | None
    format: str | None
    release_key: str
    release_id: int
    release: str
    position: str | None
    discogs_title: str | None
    confidence: Confidence
    reasons: list[str]
    current: dict[str, str | None]
    proposed: dict[str, str]
    changes: list[str]


def title_points(title: float, base: float, titled: bool) -> float:
    if title >= 0.98:
        return 5
    if title >= 0.9:
        return 4
    if title >= 0.75:
        return 3
    if base >= 0.9:
        return 2
    return -1 if titled and title < 0.4 and base < 0.5 else 0


def duration_points(seconds: float | None) -> float:
    if seconds is None:
        return 0
    return 3 if seconds <= 3 else 1 if seconds <= 10 else -3 if seconds > 30 else 0


def seconds_of(duration: str | None) -> float | None:
    parts = (duration or "").strip().split(":")
    if not all(part.isdigit() for part in parts) or not parts[0]:
        return None
    return float(sum(int(part) * 60**power for power, part in enumerate(reversed(parts))))


def entries(release: Release) -> list[Entry]:
    tracks = [track for track in release.get("tracklist", []) if track.get("type_", "track") == "track"]
    return [Entry(index, track, seconds_of(track.get("duration"))) for index, track in enumerate(tracks, 1)]


def number_keys(text: str, disc: int | None) -> set[Key]:
    lowered = text.strip().lower()
    split = DISC_TRACK.fullmatch(lowered)
    if split:
        found_disc, track = int(split[1]), int(split[2])
        return {("disc", found_disc, track)} | ({("index", track)} if found_disc == 1 else set())
    if SIDE.fullmatch(lowered):
        return {("pos", lowered)}
    if not lowered.isdigit():
        return set()
    number = int(lowered)
    if number >= 100 and len(lowered) >= 3:
        return {("disc", number // 100, number % 100)} | ({("index", number % 100)} if number // 100 == 1 else set())
    if disc and disc > 1:
        return {("disc", disc, number)}
    return {("index", number), ("disc", 1, number)}


def entry_keys(entry: Entry) -> set[Key]:
    position = re.sub(r"\s", "", entry.track.get("position", "")).lower()
    split = DISC_TRACK.fullmatch(position)
    keys: set[Key] = {("index", entry.index), ("pos", position)}
    if split:
        return keys | {("disc", int(split[1]), int(split[2]))}
    return keys | ({("disc", 1, int(position))} if position.isdigit() else set())


def disc_of(text: str | None) -> int | None:
    head = (text or "").split("/")[0].strip()
    return int(head) if head.isdigit() else None


def song_keys(song: Song) -> set[Key]:
    stem = Path(song.path).stem
    named = NAME_PREFIX.match(stem) or NAME_MIDDLE.search(stem)
    tagged = number_keys(song.number.split("/")[0], disc_of(song.disc)) if song.number else set()
    return tagged | (number_keys(named[1], disc_of(song.disc)) if named else set())


def name_title(path: str) -> str:
    whole = Path(path).stem
    prefix = NAME_PREFIX.match(whole)
    stem = whole[prefix.end() :] if prefix else whole
    middle = NAME_MIDDLE.search(stem)
    return stem[middle.end() :] if middle else stem


def base(title: str) -> str:
    return BRACKETS.sub("", title).split(" - ")[0]


def candidates(song: Song) -> list[str]:
    named = name_title(song.path)
    return [text for text in (song.title, named, named.split(" - ")[-1]) if text]


def ending(text: str, title: str) -> float:
    tail = normalise(title)
    return 0.9 if len(tail) >= 6 and normalise(text).endswith(tail) else 0.0


def alike(text: str, title: str) -> float:
    left, right = ORIGINAL.sub("", text), ORIGINAL.sub("", title)
    return max(similarity(left, right), ending(left, right))


def signals(song: Song, entry: Entry, counts_match: bool) -> Signals:
    title = entry.track.get("title", "")
    texts = candidates(song)
    return Signals(
        position=bool(song_keys(song) & entry_keys(entry)),
        title=max((alike(text, title) for text in texts), default=0.0),
        base=max((similarity(base(text), base(title)) for text in texts), default=0.0),
        seconds=abs(song.seconds - entry.seconds) if song.seconds is not None and entry.seconds is not None else None,
        order=counts_match and song.order == entry.index,
        titled=bool(song.title) or not GENERIC.fullmatch(name_title(song.path)),
    )


def assign(songs: list[Song], tracklist: list[Entry]) -> dict[str, tuple[Entry, Signals]]:
    counts_match = len(songs) == len(tracklist)
    scored = [(signals(song, entry, counts_match), song, entry) for song in songs for entry in tracklist]
    ranked = sorted(scored, key=lambda item: (-item[0].score, abs(item[1].order - item[2].index)))
    chosen: dict[str, tuple[Entry, Signals]] = {}
    for found, song, entry in ranked:
        taken = any(pick.index == entry.index for pick, _ in chosen.values())
        if found.score >= MIN_SCORE and song.path not in chosen and not taken:
            chosen[song.path] = (entry, found)
    return chosen


def judged(found: Signals) -> Confidence:
    strong = sum((found.position, found.title >= 0.75 or found.base >= 0.9, found.seconds is not None and found.seconds <= 3))
    clash = (found.titled and found.title < 0.4 and found.base < 0.5) or (found.seconds is not None and found.seconds > 30)
    ladder: dict[int, Confidence] = {0: "low", 1: "low" if clash else "medium"}
    return ladder.get(strong, "medium" if clash else "high")


def explained(found: Signals, entry: Entry) -> list[str]:
    position = entry.track.get("position") or str(entry.index)
    notes = [
        f"position {position} agrees" if found.position else "",
        "titles agree apart from the mix" if found.base >= 0.9 and found.title < 0.98 else f"title {found.title:.0%} alike" if found.title >= 0.4 else "",
        "title differs" if found.titled and found.title < 0.4 and found.base < 0.5 else "",
        f"length within {found.seconds:.0f} s" if found.seconds is not None and found.seconds <= 10 else "",
        f"length {found.seconds:.0f} s out" if found.seconds is not None and found.seconds > 10 else "",
        "same place in the folder" if found.order else "",
    ]
    return [note for note in notes if note]


def pairing(song: Song, pick: tuple[Entry, Signals] | None, counted: list[str]) -> Pairing:
    if pick is None:
        return Pairing(song, None, None, "none", ["no track on the Discogs release fits", *counted])
    entry, found = pick
    return Pairing(song, entry, found, judged(found), [*explained(found, entry), *counted])


def paired(songs: list[Song], tracklist: list[Entry]) -> list[Pairing]:
    chosen = assign(songs, tracklist)
    counted = [] if len(songs) == len(tracklist) else [f"{len(songs)} files, {len(tracklist)} tracks on Discogs"]
    return [pairing(song, chosen.get(song.path), counted) for song in songs]


def plain(name: str) -> str:
    return DISAMBIGUATION.sub("", name.strip())


def joiner(join: str) -> str:
    stripped = join.strip()
    return ", " if stripped in ("", ",") else f" {stripped} "


def credited(artists: list[Credit]) -> str:
    names = [artist.get("anv") or plain(artist.get("name", "")) for artist in artists]
    joins = [joiner(artist.get("join", "")) for artist in artists[:-1]] + [""]
    return "".join(name + join for name, join in zip(names, joins))


def year_of(release: Release) -> str | None:
    released = (release.get("released") or "")[:4]
    return str(release["year"]) if release.get("year") else released if released.isdigit() and released != "0000" else None


def catalogue(release: Release) -> str | None:
    catno = (release.get("labels") or [{}])[0].get("catno", "").strip()
    return catno if catno and catno.lower() != "none" else None


def proposed(release: Release, entry: Entry) -> dict[str, str]:
    label = plain((release.get("labels") or [{}])[0].get("name", ""))
    values = {
        "artist": credited(entry.track.get("artists") or release.get("artists", [])),
        "title": entry.track.get("title", "").strip(),
        "album": release.get("title", "").strip(),
        "albumartist": credited(release.get("artists", [])),
        "label": label,
        "catalognumber": catalogue(release),
        "year": year_of(release),
        "tracknumber": str(entry.index),
        "position": entry.track.get("position", "").strip(),
        "genre": ", ".join(release.get("styles") or release.get("genres") or []),
        "discogs_release_id": str(release["id"]),
        "discogs_url": f"https://www.discogs.com/release/{release['id']}",
    }
    return {field: value for field, value in values.items() if value}


@dataclass(frozen=True)
class Read:
    song: Song
    found: tagging.Opened | None
    current: dict[str, str | None]


def read(path: str, order: int) -> Read:
    found = tagging.opened(Path(path))
    if found is None:
        return Read(Song(path, order, None, None, None, None), None, dict.fromkeys(tagging.FIELDS))
    current = tagging.current(found)
    return Read(Song(path, order, current["tracknumber"], tagging.disc(found), current["title"], tagging.seconds(found)), found, current)


def stat_of(path: str) -> tuple[int | None, int | None]:
    try:
        stat = Path(path).stat()
    except OSError:
        return None, None
    return stat.st_size, stat.st_mtime_ns


def disagreeing(release: Release, reading: Read) -> list[str]:
    own = reading.current.get("discogs_release_id")
    return [f"the file says Discogs release {own}"] if own and own != str(release["id"]) else []


def capped(confidence: Confidence, doubts: list[str]) -> Confidence:
    return "medium" if doubts and confidence == "high" else confidence


def file_entry(key: str, release: Release, pairing: Pairing, reading: Read) -> PlanFile:
    values = proposed(release, pairing.entry) if pairing.entry else {}
    size, mtime_ns = stat_of(pairing.song.path)
    missing = ["can't read the file's tags"] if reading.found is None else []
    doubts = disagreeing(release, reading)
    return PlanFile(
        path=pairing.song.path,
        size=size,
        mtime_ns=mtime_ns,
        format=reading.found.codec.name if reading.found else None,
        release_key=key,
        release_id=release["id"],
        release=f"{credited(release.get('artists', []))} - {release.get('title', '')}",
        position=pairing.entry.track.get("position") if pairing.entry else None,
        discogs_title=pairing.entry.track.get("title") if pairing.entry else None,
        confidence=capped(pairing.confidence, doubts) if reading.found else "none",
        reasons=missing + pairing.reasons + doubts,
        current=reading.current,
        proposed=values if reading.found else {},
        changes=[field for field, value in values.items() if reading.current.get(field) != value] if reading.found else [],
    )


def release_files(key: str, release: Release, paths: list[str]) -> list[PlanFile]:
    readings = [read(path, order) for order, path in enumerate(paths, 1)]
    pairings = paired([reading.song for reading in readings], entries(release))
    return [file_entry(key, release, pairing, reading) for pairing, reading in zip(pairings, readings)]


def cached(fetch: discogs.Fetch, folder: Path, discogs_id: int) -> Release:
    path = folder / f"{discogs_id}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    release = fetch(discogs_id)
    folder.mkdir(parents=True, exist_ok=True)
    written(path, json.dumps(release))
    return release


def releases(connection: sqlite3.Connection) -> list[tuple[str, int, list[str]]]:
    rows = connection.execute(
        """
        SELECT r.key, r.discogs_id, t.path FROM releases r JOIN tracks t ON t.release_key = r.key
        WHERE r.discogs_id IS NOT NULL ORDER BY r.key, t.path
        """
    ).fetchall()
    return [
        (key, group[0]["discogs_id"], [row["path"] for row in group])
        for key, grouped in groupby(rows, key=lambda row: row["key"])
        if (group := list(grouped))
    ]


@dataclass(frozen=True)
class Outcome:
    files: list[PlanFile]
    missing: list[str]
    stopped: discogs.Reason | None


def planned(pending: list[tuple[str, int, list[str]]], fetch: discogs.Fetch, folder: Path) -> Iterator[list[PlanFile] | str | discogs.Unavailable]:
    report = progress.reporter()
    for index, (key, discogs_id, paths) in enumerate(pending, 1):
        try:
            release = cached(fetch, folder, discogs_id)
        except discogs.Unavailable as error:
            yield error
            return
        except urllib.error.HTTPError as error:
            print(f"[{index}/{len(pending)}] {key}: Discogs said {error.code} for release {discogs_id}", flush=True)
            yield key
            continue
        files = release_files(key, release, paths)
        high = sum(file["confidence"] == "high" for file in files)
        print(f"[{index}/{len(pending)}] {files[0]['release']}: {high}/{len(files)} high", flush=True)
        report(index / len(pending), f"matching {index}/{len(pending)}")
        yield files


def plan(config: Config, fetch: discogs.Fetch, out: Path) -> Outcome:
    pending = releases(db.connect(config.database_path))
    results = list(planned(pending, fetch, out / "discogs"))
    return Outcome(
        files=[file for result in results if isinstance(result, list) for file in result],
        missing=[result for result in results if isinstance(result, str)],
        stopped=next((result.reason for result in results if isinstance(result, discogs.Unavailable)), None),
    )


def save(outcome: Outcome, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    document = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "stopped": outcome.stopped,
        "missing_releases": outcome.missing,
        "files": outcome.files,
    }
    path = out / "plan.json"
    written(path, json.dumps(document, indent=1, ensure_ascii=False))
    return path
