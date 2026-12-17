import os
import re
import shutil
import tempfile
from collections.abc import Iterable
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
REKORDBOX = tuple(name + suffix for name in ("exportLibrary.db", "exportExt.pdb", "exportSyncCore.db") for suffix in ("", "-wal", "-shm"))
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


def prune(folder: Path) -> None:
    every = listed(folder)
    keep = {*every[:KEPT], *[backup for backup in every if backup.rekordbox][:1]}
    half_made = [entry for entry in folder.iterdir() if entry.name.startswith(TEMP_PREFIX)]
    for path in [*(backup.path for backup in every if backup not in keep), *half_made]:
        with suppress(OSError):
            discard(path)


def take(folder: Path, files: Iterable[Path], record: Manifest) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    building = Path(tempfile.mkdtemp(dir=folder, prefix=TEMP_PREFIX))
    try:
        for file in files:
            sync.copy(file, building / file.name)
        manifest.save(building / RECORD, record)
        taken = building.rename(folder / datetime.now().strftime(STAMP))
    finally:
        shutil.rmtree(building, ignore_errors=True)
    prune(folder)
    return taken


def needed(files: Iterable[Path], space: Space) -> int:
    return sum(space.footprint(file.stat().st_size) for file in files)
