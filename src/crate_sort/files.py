import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def staged(target: Path, suffix: str) -> Iterator[Path]:
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=".", suffix=suffix)
    os.close(handle)
    try:
        yield Path(name)
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)
