import fcntl
import os
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path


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
