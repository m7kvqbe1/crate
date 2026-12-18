import os
import re
import shutil
import tempfile
from collections.abc import Collection, Iterable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from crate.device import manifest, sync
from crate.device.manifest import Manifest
from crate.device.paths import TEMP_PREFIX
from crate.device.volume import Space

KEPT = 10
STAMP = "%Y%m%d-%H%M%S-%f"
RECORD = "manifest.json"
LIBRARY = "export.pdb"
SUFFIXES = ("", "-wal", "-shm")
REKORDBOX = tuple(name + suffix for name in ("exportLibrary.db", "exportExt.pdb", "exportSyncCore.db") for suffix in SUFFIXES)
EXTENDED = tuple("exportExt.pdb" + suffix for suffix in SUFFIXES)
ONELIBRARY = tuple(name for name in REKORDBOX if name not in EXTENDED)
TAKEN = re.compile(r"\d{8}-\d{6}-\d{6}")
EXPORT_ONLY = re.compile(rf"export-({TAKEN.pattern})\.pdb")


@dataclass(frozen=True)
class Backup:
    path: Path
    taken: str
    rekordbox: bool


def found(entry: Path) -> Backup | None:
    if entry.is_dir() and TAKEN.fullmatch(entry.name):
        return Backup(entry, entry.name, not frozenset(REKORDBOX).isdisjoint(os.listdir(entry)))
    older = EXPORT_ONLY.fullmatch(entry.name)
    return Backup(entry, older[1], False) if older and entry.is_file() else None


def listed(folder: Path) -> list[Backup]:
    entries = [found(entry) for entry in folder.iterdir()] if folder.is_dir() else []
    return sorted((backup for backup in entries if backup), key=lambda backup: backup.taken, reverse=True)


def discard(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
        return
    path.unlink(missing_ok=True)


def prune(folder: Path, spare: Collection[Path] = ()) -> None:
    every = listed(folder)
    keep = {*every[:KEPT], *[backup for backup in every if backup.rekordbox][:1]}
    half_made = [entry for entry in folder.iterdir() if entry.name.startswith(TEMP_PREFIX)]
    for path in [*(backup.path for backup in every if backup not in keep and backup.path not in spare), *half_made]:
        with suppress(OSError):
            discard(path)


def take(folder: Path, files: Iterable[Path], record: Manifest | None = None, spare: Collection[Path] = ()) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    building = Path(tempfile.mkdtemp(dir=folder, prefix=TEMP_PREFIX))
    try:
        for file in files:
            sync.copy(file, building / file.name)
        if record is not None:
            manifest.save(building / RECORD, record)
        taken = building.rename(folder / datetime.now().strftime(STAMP))
    finally:
        shutil.rmtree(building, ignore_errors=True)
    prune(folder, spare)
    return taken


def needed(files: Iterable[Path], space: Space) -> int:
    return sum(space.footprint(file.stat().st_size) for file in files)


def contents(backup: Backup) -> dict[str, Path]:
    if backup.path.is_file():
        return {LIBRARY: backup.path}
    return {path.name: path for path in backup.path.iterdir() if path.is_file()}


def holds(backup: Backup) -> list[str]:
    names = contents(backup).keys()
    parts = {
        "export.pdb": LIBRARY in names,
        "exportExt.pdb": not names.isdisjoint(EXTENDED),
        "rekordbox's OneLibrary copy": not names.isdisjoint(ONELIBRARY),
    }
    return [part for part, held in parts.items() if held]


def size(backup: Backup) -> int:
    return sum(path.stat().st_size for path in contents(backup).values())


def when(backup: Backup) -> str:
    taken = datetime.strptime(backup.taken, STAMP)
    return f"{taken.day} {taken:%b %Y %H:%M:%S}"
