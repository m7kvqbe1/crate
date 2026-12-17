import fcntl
import hashlib
import json
import os
import sqlite3
import subprocess
import threading
import time
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Literal

from crate import db, ffmpeg, rekordbox, tree
from crate.config import Config
from crate.device import anlz, anlzverify, backups, manifest, media, paths, pdb, sync, verify, volume
from crate.device.manifest import Delivery, Manifest
from crate.device.model import DeviceAudio
from crate.device.volume import Space, Volume
from crate.mix.model import Grid, encode
from crate.tree import Node

PDB_PATH = "/PIONEER/rekordbox/export.pdb"
RECORD_PATH = f"{paths.RECORD_FOLDER}/manifest.json"
ARTWORK_PATHS = tuple(str(PurePosixPath(pdb.ARTWORK_PATH).parent / name) for name in pdb.ARTWORK_SIZES)
FIXED = (*ARTWORK_PATHS, PDB_PATH)
REKORDBOX_COPY = tuple(str(PurePosixPath(PDB_PATH).with_name(name)) for name in backups.REKORDBOX)
FILE_TYPE_NAMES = {number: name for name, number in pdb.FILE_TYPES.items()}
NAMED_AS = {FILE_TYPE_NAMES[media.FILE_TYPES[kind]]: suffixes for kind, suffixes in media.SUFFIXES.items()}
ANLZ_VERSION = 1
SAVE_EVERY = 20
ANLZ_FILE_BYTES = 8192
ANLZ_BYTES_PER_SECOND = 160
PDB_BYTES = 256 * 1024
PDB_BYTES_PER_TRACK = 1024
RECORD_BYTES_PER_TRACK = 1024
DROP_SHARE = 0.1
DROP_FLOOR = 5
PRUNE_HINT = "pass --prune to remove them anyway"
SWAPPED = "the {label} plugged in now isn't the stick you picked: look again and pick it"
ARTWORK_BYTES = 64 * 1024
DEFAULT_WORKERS = min(4, os.cpu_count() or 1)
UNITS = ("bytes", "KB", "MB", "GB", "TB")
RUNNING = "rekordbox is running: quit it first, because it rewrites any device library it can see"
STAYS = "so its copy on the stick stays as it is"
ANALYSIS_STAYS = "so its waveforms and beat grid on the stick stay as they are"
SAME_SAMPLES = frozenset({"", "aiff"})
MISSING = object()

Action = Literal["copy", "transcode", "keep"]


class ExportError(Exception):
    def __init__(self, problems: Sequence[str], dropping: int = 0) -> None:
        super().__init__("\n".join(problems))
        self.problems = tuple(problems)
        self.dropping = dropping


class Stopped(Exception):
    pass


@dataclass(frozen=True)
class Progress:
    step: str
    file: str
    done: int
    total: int


Report = Callable[[Progress], None]


def quiet(_: Progress) -> None:
    return None


@dataclass(frozen=True)
class Options:
    format: media.Target = "aiff"
    analysis: bool = True
    workers: int = DEFAULT_WORKERS
    stage: bool = False
    prune: bool = False
    prune_up_to: int = 0
    stick: str | None = None


@dataclass(frozen=True)
class Destination:
    root: Path
    workspace: Path
    label: str
    cluster: int = 0
    refusals: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    stick: bool = True

    @property
    def manifest_path(self) -> Path:
        return self.workspace / "manifest.json"

    @property
    def staging(self) -> Path:
        return self.workspace / "staging"

    @property
    def backups(self) -> Path:
        return self.workspace / "backups"


@dataclass(frozen=True)
class Track:
    source: str
    artist: str | None
    album: str | None
    size: int
    mtime: float
    missing: bool = False


@dataclass(frozen=True)
class Planned:
    track: Track
    path: str
    action: Action
    plan: media.Plan | None = None
    delivery: Delivery | None = None
    renamed: bool = False

    @property
    def reason(self) -> str:
        return self.plan.reason if self.plan else ""


@dataclass(frozen=True)
class Layout:
    planned: tuple[Planned, ...]
    removed: tuple[str, ...]
    skipped: tuple[str, ...]
    needed: int
    free: int
    refusals: tuple[str, ...]
    dropping: int = 0
    cleared: tuple[str, ...] = ()
    backup: int = 0

    def of(self, action: Action) -> list[Planned]:
        return [item for item in self.planned if item.action == action]


@dataclass(frozen=True)
class Preview:
    destination: Destination
    layout: Layout

    @property
    def refusals(self) -> tuple[str, ...]:
        return (*self.destination.refusals, *self.layout.refusals)


@dataclass(frozen=True)
class Summary:
    root: Path
    label: str
    stick: bool
    tracks: int
    copied: int
    transcoded: int
    kept: int
    removed: int
    analysed: int
    warnings: tuple[str, ...]
    stick_warnings: tuple[str, ...] = ()
    left_off: int = 0
    cleared: int = 0
    backup: Path | None = None


@dataclass(frozen=True)
class Replaced:
    cleared: tuple[str, ...] = ()
    backup: Path | None = None


class Ledger:
    def __init__(self, path: Path, found: Manifest) -> None:
        self.path = path
        self.before = found
        self.deliveries = found.tracks
        self.claims = set(found.audio)
        self.files = dict(found.files)
        self.changes = 0

    def manifest(self) -> Manifest:
        return Manifest(tuple(self.deliveries.values()), tuple(sorted(self.claims)), dict(sorted(self.files.items())))

    def save(self) -> None:
        manifest.save(self.path, self.manifest())
        self.changes = 0

    def note(self) -> None:
        self.changes += 1
        if self.changes >= SAVE_EVERY:
            self.save()

    def record(self, delivery: Delivery) -> None:
        path = delivery.audio.path.lower()
        clashing = [source for source, found in self.deliveries.items() if source != delivery.source and found.audio.path.lower() == path]
        for source in clashing:
            del self.deliveries[source]
        self.deliveries[delivery.source] = delivery
        self.note()


def size_text(count: int) -> str:
    power = next((power for power in reversed(range(len(UNITS))) if count >= 1000**power), 0)
    return f"{count} bytes" if power == 0 else f"{count / 1000**power:.1f} {UNITS[power]}"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def halted(stop: threading.Event | None) -> bool:
    return stop is not None and stop.is_set()


def stop_before(step: str, stop: threading.Event | None) -> None:
    if halted(stop):
        raise Stopped(f"stopped before {step}")


def folder_key(target: Path) -> str:
    return "folder-" + hashlib.sha256(str(target).encode()).hexdigest()[:12]


def workspace(config: Config, target: Path, found: Volume | None) -> Path:
    return config.home / "device" / (found.uuid if found and found.uuid else folder_key(target))


def stick(config: Config, target: Path) -> Destination:
    found = volume.inspect(target)
    return Destination(
        root=target,
        workspace=workspace(config, target, found),
        label=found.label if found else str(target),
        cluster=found.cluster if found else 0,
        refusals=(*([RUNNING] if volume.rekordbox_running() else []), *volume.refusals(target, found)),
        warnings=tuple(volume.warnings(found)) if found else (),
    )


def staged_folder(config: Config, target: Path) -> Destination:
    found = volume.inspect(target)
    mounted = found is not None and Path(found.mount_point) == target
    refusals = (f"{target} is the root of {found.label}: export to it with crate usb {target}",) if found and mounted else ()
    return Destination(target, config.home / "device" / folder_key(target), str(target), refusals=refusals, stick=False)


def destination(config: Config, target: Path, options: Options) -> Destination:
    resolved = target.expanduser().resolve()
    place = staged_folder(config, resolved) if options.stage else stick(config, resolved)
    missing = [ffmpeg.message()] if ffmpeg.missing() else []
    swapped = [] if options.stick is None or options.stick == place.workspace.name else [SWAPPED.format(label=place.label)]
    return replace(place, refusals=(*place.refusals, *missing, *swapped))


def because(error: OSError) -> str:
    return (error.strerror or str(error)).lower()


def matches(destination: Destination, found: Manifest) -> bool:
    library = sync.location(destination.root, PDB_PATH)
    return library.is_file() and found.files.get(PDB_PATH) == digest(library.read_bytes())


def from_stick(destination: Destination) -> Manifest:
    try:
        found = manifest.load(sync.location(destination.root, RECORD_PATH))
        return found if matches(destination, found) else Manifest()
    except (manifest.ManifestError, OSError):
        return Manifest()


def onto_stick(destination: Destination, record: Manifest) -> list[str]:
    target = sync.location(destination.root, RECORD_PATH)
    data = manifest.dumped(record)
    try:
        if not (target.is_file() and target.read_bytes() == data):
            sync.put(target, data)
    except OSError as error:
        return [f"couldn't keep Crate Dig's record of {destination.label} on it ({because(error)}), so another Mac can't update it"]
    return []


def on_the_mac(destination: Destination) -> Manifest | None:
    return manifest.load(destination.manifest_path) if destination.manifest_path.exists() else None


def trusted(destination: Destination, mac: Manifest | None) -> Manifest:
    if mac is not None and (not sync.location(destination.root, RECORD_PATH).is_file() or matches(destination, mac)):
        return mac
    found = from_stick(destination)
    return mac if mac is not None and not found.files else found


def recorded(destination: Destination) -> Manifest:
    return trusted(destination, on_the_mac(destination))


def records(destination: Destination) -> tuple[Manifest | None, Manifest]:
    try:
        mac = on_the_mac(destination)
        return mac, trusted(destination, mac)
    except manifest.ManifestError as error:
        raise ExportError([str(error)]) from error


def previous(destination: Destination) -> Manifest:
    return records(destination)[1]


def adopted(destination: Destination) -> Manifest:
    mac, found = records(destination)
    if found is not mac and found.files:
        manifest.save(destination.manifest_path, found)
    return found


def library(config: Config) -> Node:
    if not config.playlists_path.exists():
        raise ExportError(["there are no playlists yet: run crate cluster first"])
    return tree.load(config)


@contextmanager
def locked(folder: Path) -> Iterator[None]:
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ExportError(["another export to this stick is already running"]) from error
        yield


def run_all[T, R](
    step: str,
    items: Sequence[T],
    work: Callable[[T], R],
    name: Callable[[T], str],
    options: Options,
    report: Report,
    stop: threading.Event | None,
) -> Iterator[tuple[T, R]]:
    queue = iter(items)
    workers = max(options.workers, 1)
    finished = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {}
        while True:
            while len(pending) < workers and not halted(stop) and (item := next(queue, MISSING)) is not MISSING:
                pending[pool.submit(work, item)] = item
            if not pending:
                break
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                item = pending.pop(future)
                finished += 1
                report(Progress(step, name(item), finished, len(items)))
                yield item, future.result()
    if finished < len(items) or halted(stop):
        raise Stopped(f"stopped after {finished} of {len(items)} files ({step})")


def stat(path: str) -> os.stat_result | None:
    try:
        return os.stat(path)
    except OSError:
        return None


def track(path: str, row: sqlite3.Row) -> Track:
    found = stat(path)
    if found is None:
        return Track(path, row["artist"], row["album"], 0, 0.0, missing=True)
    return Track(path, row["artist"], row["album"], found.st_size, found.st_mtime)


def wanted(connection: sqlite3.Connection, root: Node) -> tuple[list[Track], list[str]]:
    order = list(dict.fromkeys(tree.paths(root)))
    rows = {row["path"]: row for row in connection.execute("SELECT path, artist, album FROM tracks")}
    known = paths.stored(connection, "track")
    position = {path: index for index, path in enumerate(order)}
    ranked = sorted(order, key=lambda path: (path not in known, known[path].id if path in known else position[path]))
    unknown = [f"{path} isn't in the library" for path in ranked if path not in rows]
    return [track(path, rows[path]) for path in ranked if path in rows], unknown


def presence(root: Path) -> Callable[[DeviceAudio], bool]:
    exact = sync.entries(root)

    def present(audio: DeviceAudio) -> bool:
        return exact(audio.path) and sync.size(root, audio.path) == audio.size

    return present


def on_stick(delivery: Delivery | None, present: Callable[[DeviceAudio], bool]) -> bool:
    return delivery is not None and present(delivery.audio)


def named_as_held(audio: DeviceAudio) -> bool:
    return PurePosixPath(audio.path).suffix.lower() in NAMED_AS.get(audio.file_type, frozenset())


def current(delivery: Delivery | None, track: Track, options: Options, present: Callable[[DeviceAudio], bool]) -> bool:
    return (
        delivery is not None
        and not track.missing
        and (delivery.size, delivery.mtime) == (track.size, track.mtime)
        and delivery.format in ("", options.format)
        and named_as_held(delivery.audio)
        and delivery.audio.sample_rate in media.COPY_RATES
        and present(delivery.audio)
    )


def read_plan(track: Track, options: Options) -> media.Plan | str:
    try:
        return media.plan(media.source(Path(track.source)), options.format)
    except (media.MediaError, OSError) as error:
        return f"can't read {track.source}: {error}"


def read_plans(
    tracks: Sequence[Track], options: Options, report: Report, stop: threading.Event | None
) -> tuple[dict[str, media.Plan], dict[str, str]]:
    found = dict(run_all("planning", tracks, lambda track: read_plan(track, options), lambda track: track.source, options, report, stop))
    plans = {track.source: plan for track, plan in found.items() if isinstance(plan, media.Plan)}
    return plans, {track.source: problem for track, problem in found.items() if isinstance(problem, str)}


def unplanned(tracks: Sequence[Track], unreadable: Mapping[str, str]) -> dict[str, str]:
    return {**{track.source: f"{track.source} is missing" for track in tracks if track.missing}, **unreadable}


def explained(problems: Mapping[str, str], recovered: Collection[str], outcome: str = STAYS) -> list[str]:
    return [f"{problem}, {outcome}" if source in recovered else problem for source, problem in problems.items()]


def first_claims(claims: Iterable[tuple[str, str]], taken: Iterable[str] = ()) -> dict[str, str]:
    held = {path.lower() for path in taken}
    found: dict[str, str] = {}
    for source, path in claims:
        if source not in found and path.lower() not in held:
            found[source] = path
            held.add(path.lower())
    return found


def recorded_paths(sources: Iterable[str], known: Mapping[str, Delivery]) -> list[tuple[str, str]]:
    return [(source, known[source].audio.path) for source in sources]


def reusable(delivery: Delivery | None, plan: media.Plan) -> str | None:
    return delivery.audio.path if delivery and PurePosixPath(delivery.audio.path).suffix.lower() == plan.extension else None


def reused_paths(tracks: Sequence[Track], plans: Mapping[str, media.Plan], known: Mapping[str, Delivery]) -> dict[str, str]:
    found = {track.source: reusable(known.get(track.source), plans[track.source]) for track in tracks if track.source in plans}
    return {source: path for source, path in found.items() if path}


def anlz_folder_of(path: str) -> str:
    return "/".join(PurePosixPath(path).parts[3:5]).upper()


def fresh_paths(
    fresh: Sequence[tuple[Track, media.Plan]], existing: sync.Existing, owned: Collection[str], fixed: Sequence[str]
) -> dict[str, str]:
    foreign = {key: path for key, path in existing.files.items() if key not in owned}
    analysis = f"{paths.USBANLZ.lower()}/"
    folders = [*(anlz_folder_of(path) for key, path in foreign.items() if key.startswith(analysis)), *map(paths.anlz_folder, fixed)]
    sources = [paths.Source(track.source, track.artist, track.album, plan.extension) for track, plan in fresh]
    return paths.plan(sources, taken=[*foreign.values(), *fixed], folders=folders, spellings={**existing.files, **existing.folders})


def planned_track(track: Track, plan: media.Plan, path: str, delivery: Delivery | None) -> Planned:
    expected = paths.file_name(PurePosixPath(track.source).stem, plan.extension)
    renamed = PurePosixPath(path).name.lower() != expected.lower()
    return Planned(track, path, "copy" if plan.copy else "transcode", plan, delivery, renamed)


def analysis_bytes(seconds: float, space: Space) -> int:
    return 2 * space.footprint(ANLZ_FILE_BYTES + round(seconds * ANLZ_BYTES_PER_SECOND))


def anlz_missing(existing: sync.Existing, file_path: str) -> bool:
    return any(path.lower() not in existing.files for path in anlz_paths(file_path))


def first_analyses(planned: Sequence[Planned], existing: sync.Existing) -> list[float]:
    kept = [item.delivery for item in planned if item.action == "keep" and item.delivery]
    return [delivery.audio.duration for delivery in kept if anlz_missing(existing, delivery.audio.path)]


def needed_bytes(planned: Sequence[Planned], space: Space, options: Options, unanalysed: Sequence[float] = ()) -> int:
    plans = [item.plan for item in planned if item.plan]
    audio = sum(space.footprint(media.delivered_size(plan)) for plan in plans)
    seconds = [*(plan.source.duration for plan in plans), *unanalysed]
    analysis = sum(analysis_bytes(duration, space) for duration in seconds) if options.analysis else 0
    library = space.footprint(PDB_BYTES + PDB_BYTES_PER_TRACK * len(planned)) + space.footprint(RECORD_BYTES_PER_TRACK * len(planned))
    return audio + analysis + library + len(ARTWORK_PATHS) * space.footprint(ARTWORK_BYTES)


def on_the_stick(root: Path, found: Manifest) -> list[Delivery]:
    return [delivery for delivery in found.deliveries if sync.location(root, delivery.audio.path).is_file()]


def removable(root: Path, found: Manifest, planned: Sequence[Planned]) -> tuple[str, ...]:
    wanted = {item.track.source for item in planned}
    return tuple(sorted(delivery.audio.path for delivery in on_the_stick(root, found) if delivery.source not in wanted))


def too_many(gone: int, total: int) -> bool:
    return gone > 0 and (gone == total or gone > max(DROP_FLOOR, total * DROP_SHARE))


def pruning(destination: Destination, found: Manifest, removed: Sequence[str], options: Options) -> tuple[int, list[str]]:
    gone, total = len(removed), len(on_the_stick(destination.root, found))
    if options.prune or gone <= options.prune_up_to or not too_many(gone, total):
        return 0, []
    check = "check the music is reachable and the playlists are the ones you meant"
    return gone, [f"this would remove {gone} of the {total} tracks on {destination.label}, with any cues set on the deck: {check}"]


def ours(destination: Destination, found: Manifest) -> bool:
    return PDB_PATH.lower() in found.owned and sync.location(destination.root, PDB_PATH).is_file()


def rekordbox_copy(destination: Destination) -> tuple[str, ...]:
    return tuple(path for path in REKORDBOX_COPY if sync.location(destination.root, path).is_file())


def held_library(destination: Destination) -> list[Path]:
    return [sync.location(destination.root, path) for path in (PDB_PATH, *REKORDBOX_COPY) if sync.location(destination.root, path).is_file()]


def backup_bytes(destination: Destination, found: Manifest, room: Space) -> int:
    record = [destination.manifest_path] if destination.manifest_path.is_file() else []
    return backups.needed([*held_library(destination), *record], room) if ours(destination, found) else 0


def cramped(destination: Destination, needed: int, room: Space) -> list[str]:
    if needed <= room.free:
        return []
    return [
        f"backing up the library on {destination.label} needs {size_text(needed)} on your Mac, but it has {size_text(room.free)} free"
    ]


def foreign(destination: Destination, found: Manifest) -> list[str]:
    checked = FIXED if ours(destination, found) else (*FIXED, *REKORDBOX_COPY)
    present = [path for path in checked if path.lower() not in found.owned and sync.location(destination.root, path).exists()]
    move = "use another stick, or move its PIONEER folder aside first"
    return [f"{destination.label} already has {', '.join(present)}, which Crate Dig didn't write: {move}"] if present else []


def layout(
    destination: Destination,
    options: Options,
    connection: sqlite3.Connection,
    root: Node,
    found: Manifest,
    report: Report,
    stop: threading.Event | None,
) -> Layout:
    tracks, unknown = wanted(connection, root)
    known = found.tracks
    present = presence(destination.root)
    up_to_date = [track.source for track in tracks if current(known.get(track.source), track, options, present)]
    kept = first_claims(recorded_paths(up_to_date, known))
    stale = [track for track in tracks if track.source not in kept and not track.missing]
    plans, unreadable = read_plans(stale, options, report, stop)
    problems = unplanned(tracks, unreadable)
    left = [source for source in problems if on_stick(known.get(source), present)]
    stranded = first_claims(recorded_paths(left, known), kept.values())
    held = {**kept, **stranded}
    reused = first_claims(reused_paths(stale, plans, known).items(), held.values())
    fixed = [*held.values(), *reused.values()]
    fresh = [(track, plans[track.source]) for track in stale if track.source in plans and track.source not in reused]
    listing = sync.existing(destination.root)
    chosen = {**fresh_paths(fresh, listing, found.owned, fixed), **reused}
    planned = tuple(
        Planned(track, held[track.source], "keep", delivery=known[track.source])
        if track.source in held
        else planned_track(track, plans[track.source], chosen[track.source], known.get(track.source))
        for track in tracks
        if track.source in held or track.source in plans
    )
    space = volume.space(destination.root, destination.cluster)
    needed = needed_bytes(planned, space, options, first_analyses(planned, listing))
    short = [f"{destination.label} needs {size_text(needed)} but has {size_text(space.free)} free"] if needed > space.free else []
    removed = removable(destination.root, found, planned)
    dropping, guarded = pruning(destination, found, removed, options)
    room = volume.space(destination.backups)
    backup = backup_bytes(destination, found, room)
    refusals = (*foreign(destination, found), *short, *cramped(destination, backup, room), *guarded)
    warnings = (*unknown, *explained(problems, stranded))
    cleared = rekordbox_copy(destination) if ours(destination, found) else ()
    return Layout(planned, removed, warnings, needed, space.free, refusals, dropping, cleared, backup)


def preview(config: Config, target: Path, options: Options, report: Report = quiet) -> Preview:
    place = destination(config, target, options)
    with closing(db.connect(config.database_path)) as connection:
        return Preview(place, layout(place, options, connection, library(config), previous(place), report, None))


def device_audio(path: str, found: media.Probe) -> DeviceAudio:
    kind = FILE_TYPE_NAMES[found.file_type]
    frames = found.frames if found.header else None
    return DeviceAudio(path, kind, found.sample_rate, found.sample_depth, found.bitrate, float(int(found.duration)), found.size, frames)


def delivered(root: Path, item: Planned, plan: media.Plan) -> Delivery | str:
    if not Path(item.track.source).is_file():
        return f"{item.track.source} is missing"
    target = sync.location(root, item.path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        if plan.copy:
            sync.copy(Path(item.track.source), target)
            found = media.probed(plan.source)
        else:
            media.transcode(plan, target)
            found = media.probe(target)
    except media.MediaError as error:
        return str(error)
    return Delivery(item.track.source, item.track.size, item.track.mtime, "" if plan.copy else plan.format, device_audio(item.path, found))


def deliver_all(
    destination: Destination, options: Options, planned: Sequence[Planned], ledger: Ledger, report: Report, stop: threading.Event | None
) -> tuple[dict[str, Delivery], dict[str, str]]:
    jobs = [(item, item.plan) for item in planned if item.plan]
    fresh: dict[str, Delivery] = {}
    failures: dict[str, str] = {}

    def work(job: tuple[Planned, media.Plan]) -> Delivery | str:
        return delivered(destination.root, *job)

    for (item, _), outcome in run_all("audio", jobs, work, lambda job: job[0].path, options, report, stop):
        if isinstance(outcome, str):
            failures[item.track.source] = outcome
            continue
        fresh[item.track.source] = outcome
        ledger.record(outcome)
    return fresh, failures


def fingerprint(delivery: Delivery, grid: Grid | None) -> str:
    facts = [ANLZ_VERSION, encode(delivery.audio), delivery.size, delivery.mtime, delivery.format, encode(grid)]
    return digest(json.dumps(facts, sort_keys=True).encode())[:24]


def staged(staging: Path, delivery: Delivery) -> bool:
    return all(path.is_file() for path in anlz.locations(staging, delivery.audio.path))


def cached(staging: Path, delivery: Delivery, grid: Grid | None) -> bool:
    return delivery.anlz == fingerprint(delivery, grid) and staged(staging, delivery)


def analysed_before(staging: Path, delivery: Delivery) -> bool:
    return bool(delivery.anlz) and staged(staging, delivery)


def unchanged(delivery: Delivery) -> bool:
    found = stat(delivery.source)
    return found is not None and (found.st_size, found.st_mtime) == (delivery.size, delivery.mtime)


def analysed_audio(root: Path, delivery: Delivery) -> tuple[Path, Path]:
    stick = sync.location(root, delivery.audio.path)
    source = Path(delivery.source) if unchanged(delivery) else stick
    return source if delivery.format == "" else stick, source if delivery.format in SAME_SAMPLES else stick


def analysed(destination: Destination, delivery: Delivery, grid: Grid | None) -> Delivery | str:
    probed, decoded = analysed_audio(destination.root, delivery)
    try:
        anlz.write(destination.staging, anlz.analyse(decoded, delivery.audio.path, media.probe(probed), grid))
    except (media.MediaError, subprocess.SubprocessError, OSError, ValueError) as error:
        return f"couldn't analyse {delivery.audio.path}: {error}"
    return replace(delivery, anlz=fingerprint(delivery, grid))


def analyse_all(
    destination: Destination,
    options: Options,
    deliveries: Mapping[str, Delivery],
    grids: Mapping[str, Grid],
    ledger: Ledger,
    report: Report,
    stop: threading.Event | None,
) -> tuple[dict[str, Delivery], dict[str, str]]:
    stale = [delivery for delivery in deliveries.values() if not cached(destination.staging, delivery, grids.get(delivery.source))]
    fresh: dict[str, Delivery] = {}
    failures: dict[str, str] = {}

    def work(delivery: Delivery) -> Delivery | str:
        return analysed(destination, delivery, grids.get(delivery.source))

    for delivery, outcome in run_all("analysis", stale, work, lambda delivery: delivery.audio.path, options, report, stop):
        if isinstance(outcome, str):
            failures[delivery.source] = outcome
            continue
        fresh[delivery.source] = outcome
        ledger.record(outcome)
    return fresh, failures


def tempos(grids: Mapping[str, Grid], sources: Collection[str]) -> dict[str, int]:
    return {source: anlz.tempo(grids[source]) for source in sources if source in grids and grids[source].mixable}


def build(config: Config, connection: sqlite3.Connection, root: Node, outcome: "Outcome", staging: Path) -> bytes:
    vibes = json.loads(config.playlists_path.read_text())["vibes"]
    deck = rekordbox.deck_notes(config, connection, vibes)
    audio = {source: delivery.audio for source, delivery in outcome.deliveries.items()}
    data = pdb.export(pdb.from_db(connection, root, audio, time.time(), outcome.analysed, deck, outcome.tempos))
    sync.put(sync.location(staging, PDB_PATH), data)
    if not all(sync.location(staging, path).is_file() for path in ARTWORK_PATHS):
        pdb.write_artwork(staging)
    return data


def analysis_problems(staging: Path, row: verify.TrackRow) -> list[str]:
    if not row.analyze_path:
        return []
    dat = sync.location(staging, row.analyze_path)
    ext = dat.with_suffix(anlz.EXT)
    if not (dat.is_file() and ext.is_file()):
        return [f"{row.file_path} has no analysis files at {row.analyze_path}"]
    return [f"{row.file_path}: {problem}" for problem in anlzverify.problems(dat.read_bytes(), ext.read_bytes(), row.file_path)]


def track_problems(root: Path, staging: Path, exact: Callable[[str], bool], row: verify.TrackRow) -> list[str]:
    if not exact(row.file_path):
        return [f"{row.file_path} isn't on the stick under exactly that name"]
    found = sync.size(root, row.file_path)
    wrong = [f"{row.file_path} is {found} bytes on the stick, but export.pdb says {row.size}"] if found != row.size else []
    return [*wrong, *analysis_problems(staging, row)]


def problems(root: Path, staging: Path, data: bytes, count: int) -> list[str]:
    found = verify.problems(data)
    if found:
        return found
    rows = verify.tracks(data)
    exact = sync.entries(root)
    counted = [f"export.pdb has {len(rows)} tracks, but {count} were delivered"] if len(rows) != count else []
    return [*counted, *(problem for row in rows for problem in track_problems(root, staging, exact, row))]


def anlz_paths(file_path: str) -> tuple[str, str]:
    dat = paths.analyze_path(file_path)
    return dat, str(PurePosixPath(dat).with_suffix(anlz.EXT))


def changed(destination: Destination, ledger: Ledger, path: str) -> bool:
    data = sync.location(destination.staging, path).read_bytes()
    return ledger.files.get(path) != digest(data) or not sync.location(destination.root, path).is_file()


def publish(destination: Destination, ledger: Ledger, files: Sequence[str], report: Report, stop: threading.Event | None) -> int:
    writes = [path for path in files if changed(destination, ledger, path)]
    for index, path in enumerate(writes, 1):
        if halted(stop):
            raise Stopped(f"stopped after {index - 1} of {len(writes)} files (writing)")
        data = sync.location(destination.staging, path).read_bytes()
        sync.put(sync.location(destination.root, path), data)
        ledger.files[path] = digest(data)
        ledger.note()
        report(Progress("writing", path, index, len(writes)))
    return len(writes)


def backed_up(destination: Destination, record: Manifest, spare: Collection[Path] = ()) -> Path | None:
    held = held_library(destination)
    if not held:
        return None
    try:
        return backups.take(destination.backups, held, record, spare)
    except OSError as error:
        problem = f"couldn't back up the library on {destination.label} to your Mac ({because(error)}), so it was left as it was"
        raise ExportError([problem]) from error


def replace_library(
    destination: Destination, record: Manifest, target: Path, data: bytes, report: Report, spare: Collection[Path] = ()
) -> Replaced:
    kept = backed_up(destination, record, spare)
    cleared = sync.remove(destination.root, REKORDBOX_COPY)
    sync.put(target, data)
    if target.read_bytes() != data:
        raise ExportError(["export.pdb didn't read back as written" + (f"; the previous library is in {kept}" if kept else "")])
    report(Progress("writing", PDB_PATH, 1, 1))
    return Replaced(tuple(cleared), kept)


def publish_library(destination: Destination, ledger: Ledger, data: bytes, report: Report) -> Replaced:
    target = sync.location(destination.root, PDB_PATH)
    current = target.is_file() and target.read_bytes() == data
    replaced = Replaced() if current else replace_library(destination, ledger.before, target, data, report)
    ledger.files[PDB_PATH] = digest(data)
    return replaced


def tidy(destination: Destination, ledger: Ledger, deliveries: Mapping[str, Delivery], files: Collection[str]) -> list[str]:
    root = destination.root
    audio = {delivery.audio.path.lower() for delivery in deliveries.values()}
    keep = {path.lower() for path in files}
    owned = ledger.claims | {delivery.audio.path for delivery in ledger.deliveries.values()}
    unwanted = sorted(path for path in owned if path.lower() not in audio)
    stale = sorted(path for path in ledger.files if path.lower() not in keep)
    removed = {path.lower() for path in sync.remove(root, unwanted)}
    taken_off = [source for source, delivery in ledger.deliveries.items() if source not in deliveries and delivery.audio.path.lower() in removed]
    sync.remove(root, stale)
    sync.prune(root, [*unwanted, *stale])
    sync.clean(root)
    ledger.deliveries = dict(deliveries)
    ledger.claims = set()
    ledger.files = {path: ledger.files[path] for path in files}
    return taken_off


def tidy_staging(staging: Path, files: Collection[str]) -> None:
    keep = {path.lower() for path in files}
    stale = [path for key, path in sync.existing(staging).files.items() if key not in keep]
    sync.remove(staging, stale)
    sync.prune(staging, stale)


@dataclass(frozen=True)
class Outcome:
    deliveries: dict[str, Delivery]
    fresh: frozenset[str]
    reanalysed: int
    analysed: frozenset[str]
    tempos: dict[str, int]
    warnings: tuple[str, ...]


def previous_copies(root: Path, failed: Collection[str], ledger: Ledger) -> dict[str, Delivery]:
    present = presence(root)
    return {source: ledger.deliveries[source] for source in failed if on_stick(ledger.deliveries.get(source), present)}


def final_deliveries(planned: Sequence[Planned], fresh: Mapping[str, Delivery], previous: Mapping[str, Delivery]) -> dict[str, Delivery]:
    kept = [item.delivery for item in planned if item.action == "keep" and item.delivery]
    ranked = [*fresh.values(), *kept, *previous.values()]
    held = first_claims((delivery.source, delivery.audio.path) for delivery in ranked)
    found = {delivery.source: delivery for delivery in ranked if held.get(delivery.source) == delivery.audio.path}
    return {item.track.source: found[item.track.source] for item in planned if item.track.source in found}


def prepare(
    config: Config, place: Destination, options: Options, plan: Layout, ledger: Ledger, report: Report, stop: threading.Event | None
) -> Outcome:
    fresh, failed = deliver_all(place, options, plan.planned, ledger, report, stop)
    previous = previous_copies(place.root, failed, ledger)
    delivered_now = final_deliveries(plan.planned, fresh, previous)
    grids = anlz.stored_grids(config, delivered_now) if options.analysis else {}
    reanalysed, unanalysed = analyse_all(place, options, delivered_now, grids, ledger, report, stop) if options.analysis else ({}, {})
    deliveries = {source: reanalysed.get(source, delivery) for source, delivery in delivered_now.items()}
    ready = (source for source, delivery in deliveries.items() if analysed_before(place.staging, delivery))
    sources = frozenset(ready) if options.analysis else frozenset()
    warnings = (*explained(failed, previous), *explained(unanalysed, sources, ANALYSIS_STAYS))
    return Outcome(deliveries, frozenset(fresh), len(reanalysed), sources, tempos(grids, sources), warnings)


def publish_all(
    config: Config,
    place: Destination,
    options: Options,
    connection: sqlite3.Connection,
    root: Node,
    outcome: Outcome,
    ledger: Ledger,
    report: Report,
    stop: threading.Event | None,
) -> tuple[list[str], Replaced]:
    report(Progress("library", PDB_PATH, 0, 1))
    data = build(config, connection, root, outcome, place.staging)
    report(Progress("checking", PDB_PATH, 0, 1))
    wrong = problems(place.root, place.staging, data, len(outcome.deliveries))
    if wrong:
        raise ExportError(["the new library failed its checks, so export.pdb and the analysis files were left as they were:", *wrong])
    files = [*(path for source in outcome.analysed for path in anlz_paths(outcome.deliveries[source].audio.path)), *ARTWORK_PATHS]
    ledger.files.update({path: ledger.files.get(path, "") for path in (*files, PDB_PATH)})
    ledger.save()
    publish(place, ledger, sorted(files), report, stop)
    stop_before("writing export.pdb", stop)
    replaced = publish_library(place, ledger, data, report)
    report(Progress("tidying", str(place.root), 0, 1))
    if options.analysis:
        tidy_staging(place.staging, files)
    return tidy(place, ledger, outcome.deliveries, (*files, PDB_PATH)), replaced


def summary(
    place: Destination,
    plan: Layout,
    outcome: Outcome,
    removed: Sequence[str],
    left_off: int,
    replaced: Replaced,
    unkept: Sequence[str] = (),
) -> Summary:
    def delivered_by(action: Action) -> int:
        return sum(item.track.source in outcome.fresh for item in plan.of(action))

    return Summary(
        root=place.root,
        label=place.label,
        stick=place.stick,
        tracks=len(outcome.deliveries),
        copied=delivered_by("copy"),
        transcoded=delivered_by("transcode"),
        kept=len(outcome.deliveries) - len(outcome.fresh),
        removed=len(removed),
        analysed=outcome.reanalysed,
        warnings=(*plan.skipped, *outcome.warnings, *unkept),
        stick_warnings=place.warnings,
        left_off=left_off,
        cleared=len(replaced.cleared),
        backup=replaced.backup,
    )


def run(
    config: Config,
    place: Destination,
    options: Options,
    connection: sqlite3.Connection,
    root: Node,
    found: Manifest,
    plan: Layout,
    report: Report,
    stop: threading.Event | None,
) -> Summary:
    place.root.mkdir(parents=True, exist_ok=True)
    sync.clean(place.root)
    ledger = Ledger(place.manifest_path, found)
    ledger.claims |= {item.path for item in plan.planned if item.plan}
    ledger.save()
    try:
        outcome = prepare(config, place, options, plan, ledger, report, stop)
        removed, replaced = publish_all(config, place, options, connection, root, outcome, ledger, report, stop)
    finally:
        ledger.save()
    unkept = onto_stick(place, ledger.manifest())
    return summary(place, plan, outcome, removed, len(set(tree.paths(root)) - outcome.deliveries.keys()), replaced, unkept)


def export(config: Config, target: Path, options: Options, report: Report = quiet, stop: threading.Event | None = None) -> Summary:
    place = destination(config, target, options)
    if place.refusals:
        raise ExportError(place.refusals)
    with locked(place.workspace), closing(db.connect(config.database_path)) as connection:
        root = library(config)
        found = adopted(place)
        plan = layout(place, options, connection, root, found, report, stop)
        if plan.refusals:
            raise ExportError(plan.refusals, plan.dropping)
        return run(config, place, options, connection, root, found, plan, report, stop)


def listed(items: Sequence[str]) -> list[str]:
    return [f"  {item}" for item in items]


def describe(found: Preview) -> str:
    plan, place = found.layout, found.destination
    kind = f"{place.label}" if place.stick else "a staging folder"
    head = [
        f"Export to {place.root} ({kind})",
        f"  copy {len(plan.of('copy'))}, transcode {len(plan.of('transcode'))}, keep {len(plan.of('keep'))}, remove {len(plan.removed)}",
        f"  needs {size_text(plan.needed)}, {size_text(plan.free)} free",
        *([f"  backs up {size_text(plan.backup)} of the library to your Mac first"] if plan.backup else []),
    ]
    sections = {
        "Copy": [f"{item.track.source} -> {item.path}" for item in plan.of("copy")],
        "Transcode": [f"{item.track.source} -> {item.path} ({item.reason})" for item in plan.of("transcode")],
        "Remove": list(plan.removed),
        "Clear rekordbox's copy of the library, keeping it on your Mac": list(plan.cleared),
        "Renamed to avoid a collision": [f"{item.track.source} -> {item.path}" for item in plan.planned if item.renamed],
        "Warnings": [*place.warnings, *plan.skipped],
        "Would refuse": [*found.refusals, *([PRUNE_HINT] if plan.dropping else [])],
    }
    return "\n".join([*head, *(line for title, items in sections.items() if items for line in (f"{title}:", *listed(items)))])


def summarise(summary: Summary) -> str:
    counts = ", ".join(
        f"{number} {name}"
        for name, number in (
            ("copied", summary.copied),
            ("transcoded", summary.transcoded),
            ("kept", summary.kept),
            ("removed", summary.removed),
            ("analysed", summary.analysed),
        )
    )
    noted = (*summary.stick_warnings, *summary.warnings)
    warnings = ["Warnings:", *listed(noted)] if noted else []
    files = "file" if summary.cleared == 1 else "files"
    cleared = [f"Cleared rekordbox's copy of the library: {summary.cleared} {files}"] if summary.cleared else []
    kept = [f"Kept a copy of the old library on your Mac in {summary.backup}"] if summary.backup else []
    eject = [f"Eject {summary.label} before unplugging it."] if summary.stick else []
    return "\n".join([f"Exported {summary.tracks} tracks to {summary.root}: {counts}", *kept, *cleared, *warnings, *eject])
