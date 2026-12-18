import hashlib
import json
import os
import shutil
import struct
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from crate.device.verify import TrackRow
from crate.rekordbox import Sent, location

MAGIC = b"PMAI"
PPTH = b"PPTH"
SECTION_HEAD = 12
PATH_HEAD = 16
SUFFIXES = (".EXT", ".2EX", ".DAT")
OPTIONAL = frozenset({".2EX"})
UNREADABLE = (OSError, ValueError, struct.error)


@dataclass(frozen=True)
class Held:
    file: str
    print: str


@dataclass(frozen=True)
class Offer:
    row: TrackRow
    path: str


def sections(data: bytes) -> list[bytes]:
    if data[:4] != MAGIC:
        raise ValueError("not an analysis file")

    def walk(at: int) -> list[bytes]:
        if at + SECTION_HEAD > len(data):
            return []
        size = struct.unpack_from(">I", data, at + 8)[0]
        if size < SECTION_HEAD or at + size > len(data):
            raise ValueError("corrupt analysis section")
        return [data[at : at + size], *walk(at + size)]

    return walk(struct.unpack_from(">I", data, 4)[0])


def path_in(data: bytes) -> str | None:
    found = next((part for part in sections(data) if part[:4] == PPTH), None)
    if found is None:
        return None
    size = struct.unpack_from(">I", found, SECTION_HEAD)[0]
    return found[PATH_HEAD : PATH_HEAD + size].decode("utf-16-be").rstrip("\0")


def renamed(data: bytes, path: str) -> bytes:
    body = f"{path}\0".encode("utf-16-be")
    named = PPTH + struct.pack(">III", PATH_HEAD, PATH_HEAD + len(body), len(body)) + body
    parts = sections(data)
    kept = [named if part[:4] == PPTH else part for part in parts] if any(part[:4] == PPTH for part in parts) else [named, *parts]
    head = struct.unpack_from(">I", data, 4)[0]
    return data[:8] + struct.pack(">I", head + sum(map(len, kept))) + data[12:head] + b"".join(kept)


def fingerprint(source: str, track: ET.Element, target: str, version: str) -> str | None:
    try:
        found = os.stat(source)
    except OSError:
        return None
    tempos = [sorted(tempo.attrib.items()) for tempo in track.iter("TEMPO")]
    text = json.dumps([target, version, found.st_size, found.st_mtime, track.get("TotalTime"), tempos])
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def tracks(tree: ET.ElementTree, files: Mapping[str, Sent]) -> dict[str, ET.Element]:
    sources = {location(sent.path): source for source, sent in files.items()}
    return {sources[found]: track for track in tree.iter("TRACK") for found in [track.get("Location")] if found in sources}


def prints(found: Mapping[str, ET.Element], target: str, version: str) -> dict[str, str]:
    marked = {source: fingerprint(source, track, target, version) for source, track in found.items()}
    return {source: mark for source, mark in marked.items() if mark is not None}


def offers(
    sources: Sequence[str], files: Mapping[str, Sent], held: Mapping[str, Held], rows: Mapping[str, TrackRow], marks: Mapping[str, str]
) -> dict[str, Offer]:
    names = Counter(Path(files[source].path).name for source in sources)

    def offer(source: str) -> Offer | None:
        sent, before = files[source], held.get(source)
        row = rows.get(before.file) if before else None
        if before is None or row is None or names[Path(sent.path).name] > 1:
            return None
        same = before.print == marks.get(source) and row.size == sent.size and bool(row.analyze_path)
        return Offer(row, sent.path) if same else None

    found = {source: offer(source) for source in sources}
    return {source: item for source, item in found.items() if item is not None}


def lay_out(stick: Path, root: Path, offer: Offer) -> bool:
    dat = stick / offer.row.analyze_path.lstrip("/")
    folder = root / dat.parent.parent.name / f"{dat.parent.name}-{dat.stem}"
    try:
        wanted = (suffix for suffix in SUFFIXES if suffix not in OPTIONAL or dat.with_suffix(suffix).is_file())
        held = {suffix: dat.with_suffix(suffix).read_bytes() for suffix in wanted}
        if any(path_in(data) != offer.row.file_path for data in held.values()):
            return False
        copies = {suffix: renamed(data, offer.path) for suffix, data in held.items()}
        folder.mkdir(parents=True, exist_ok=True)
        for suffix, data in copies.items():
            (folder / f"ANLZ0000{suffix}").write_bytes(data)
    except UNREADABLE:
        shutil.rmtree(folder, ignore_errors=True)
        return False
    return True


def measured(track: ET.Element, row: TrackRow) -> None:
    values = {"SampleRate": row.sample_rate, "BitRate": row.bitrate, **({} if track.get("TotalTime") else {"TotalTime": row.duration})}
    for name, value in values.items():
        if value:
            track.set(name, str(value))


def laid_out(stick: Path, root: Path, offered: Mapping[str, Offer], workers: int, tick: Callable[[int, int], None]) -> dict[str, Offer]:
    def collected(number: int, source: str, future: Future[bool]) -> tuple[str, bool]:
        found = future.result()
        tick(number, len(offered))
        return source, found

    pool = ThreadPoolExecutor(max_workers=max(workers, 1))
    try:
        futures = [(source, pool.submit(lay_out, stick, root, item)) for source, item in offered.items()]
        done = [collected(number, source, future) for number, (source, future) in enumerate(futures, 1)]
    finally:
        pool.shutdown(cancel_futures=True)
    return {source: offered[source] for source, found in done if found}


def offer(
    xml: Path,
    files: Mapping[str, Sent],
    held: Mapping[str, Held],
    stick: Path,
    rows: Sequence[TrackRow],
    root: Path,
    *,
    target: str,
    version: str,
    workers: int,
    tick: Callable[[int, int], None],
) -> dict[str, str]:
    tree = ET.parse(xml)
    found = tracks(tree, files)
    marks = prints(found, target, version)
    reusable = target == "aiff" and bool(version)
    offered = offers(list(found), files, held, {row.file_path: row for row in rows}, marks) if reusable else {}
    root.mkdir(parents=True, exist_ok=True)
    laid = laid_out(stick, root, offered, workers, tick)
    for source, item in laid.items():
        measured(found[source], item.row)
    tree.write(xml, encoding="UTF-8", xml_declaration=True)
    return marks
