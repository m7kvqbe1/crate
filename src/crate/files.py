import fcntl
import hashlib
import json
import logging
import os
import re
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path

BACKUPS_KEPT = 10
BACKUP_NAME = re.compile(r"(\d+)-[\d-]+\.json")
log = logging.getLogger(__name__)


def synced(handle: int) -> None:
    try:
        fcntl.fcntl(handle, fcntl.F_FULLFSYNC)
    except (AttributeError, OSError):
        os.fsync(handle)


def flush(path: Path, sync: Callable[[int], None] = os.fsync) -> None:
    handle = os.open(path, os.O_RDONLY)
    try:
        sync(handle)
    finally:
        os.close(handle)


@contextmanager
def staged(target: Path, suffix: str) -> Iterator[Path]:
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=".", suffix=suffix)
    os.close(handle)
    try:
        yield Path(name)
        flush(Path(name), synced)
        os.replace(name, target)
        flush(target.parent, synced)
    finally:
        Path(name).unlink(missing_ok=True)


def written(target: Path, text: str) -> None:
    with staged(target, target.suffix) as temp:
        temp.write_text(text, encoding="utf-8")


def moment() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")


def numbered(target: Path, backups: Path) -> list[tuple[int, Path]]:
    found = ((BACKUP_NAME.fullmatch(path.name), path) for path in (backups / target.stem).glob("*.json"))
    return sorted((int(match[1]), path) for match, path in found if match)


def backups_of(target: Path, backups: Path) -> list[Path]:
    return [path for _, path in numbered(target, backups)]


def clean(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8")
        json.loads(text)
    except (OSError, ValueError):
        return None
    return text


def backed_up(target: Path, backups: Path, text: str) -> None:
    folder = backups / target.stem
    folder.mkdir(parents=True, exist_ok=True)
    latest = max((number for number, _ in numbered(target, backups)), default=0)
    written(folder / f"{latest + 1}-{moment()}.json", text)
    for old in backups_of(target, backups)[:-BACKUPS_KEPT]:
        old.unlink(missing_ok=True)


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


def save_json(target: Path, backups: Path, value: object) -> None:
    text = json.dumps(value, indent=1)
    written(target, text)
    kept = backups_of(target, backups)
    if not kept or clean(kept[-1]) != text:
        backed_up(target, backups, text)


def set_aside(target: Path, aside: Path) -> None:
    with suppress(FileNotFoundError):
        target.rename(aside)


def put_back(target: Path, aside: Path, text: str) -> None:
    with staged(target, target.suffix) as temp:
        temp.write_text(text, encoding="utf-8")
        with suppress(FileNotFoundError):
            os.link(target, aside)


def restored[T](target: Path, backups: Path, empty: T) -> T:
    aside = target.with_name(f"{target.name}.broken-{moment()}")
    text = next(filter(None, map(clean, reversed(backups_of(target, backups)))), None)
    if text is None:
        set_aside(target, aside)
        log.warning("Couldn't read %s and there's no backup of it, so it's been moved to %s", target, aside.name)
        return empty
    put_back(target, aside, text)
    log.warning("Couldn't read %s, so it's been moved to %s and the last good backup put back", target, aside.name)
    return json.loads(text)


def load_json[T](target: Path, backups: Path, empty: T) -> T:
    if not target.exists():
        return empty
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return restored(target, backups, empty)
