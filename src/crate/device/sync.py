import os
import shutil
import tempfile
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from crate.device.paths import CONTENTS, RECORD_FOLDER, TEMP_PREFIX, USBANLZ

APPLE_DOUBLE = b"\x00\x05\x16\x07"
SIDECAR = "._"
MANAGED = (CONTENTS, USBANLZ, "/PIONEER/rekordbox", "/PIONEER/Artwork", RECORD_FOLDER)
CHUNK = 1 << 20


@dataclass(frozen=True)
class Existing:
    files: dict[str, str]
    folders: dict[str, str]


def location(root: Path, stick_path: str) -> Path:
    return root / stick_path.lstrip("/")


def stick_path(root: Path, path: Path) -> str:
    return "/" + path.relative_to(root).as_posix()


def write(target: Path, fill: Callable[[BinaryIO], object]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, staged = tempfile.mkstemp(dir=target.parent, prefix=TEMP_PREFIX, suffix=target.suffix)
    try:
        with os.fdopen(handle, "wb") as file:
            fill(file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(staged, target)
    finally:
        Path(staged).unlink(missing_ok=True)


def copy(source: Path, target: Path) -> None:
    with source.open("rb") as file:
        write(target, lambda out: shutil.copyfileobj(file, out, CHUNK))


def put(target: Path, data: bytes) -> None:
    write(target, lambda out: out.write(data))


def walked(root: Path, top: str) -> Iterator[tuple[Path, list[str], list[str]]]:
    for folder, folders, names in os.walk(location(root, top)):
        yield Path(folder), folders, names


def leftover(name: str) -> bool:
    return name.startswith((SIDECAR, TEMP_PREFIX))


def keyed(found: Iterable[str]) -> dict[str, str]:
    return {path.lower(): path for path in found}


def existing(root: Path) -> Existing:
    files = (stick_path(root, folder / name) for top in (CONTENTS, USBANLZ) for folder, _, names in walked(root, top) for name in names)
    folders = (stick_path(root, folder / name) for folder, names, _ in walked(root, CONTENTS) for name in names)
    return Existing(keyed(path for path in files if not leftover(PurePosixPath(path).name)), keyed(folders))


def entries(root: Path) -> Callable[[str], bool]:
    @cache
    def names(folder: Path) -> frozenset[str]:
        return frozenset(os.listdir(folder)) if folder.is_dir() else frozenset()

    def exact(path: str) -> bool:
        parts = PurePosixPath(path).parts[1:]
        return bool(parts) and all(part in names(root.joinpath(*parts[:index])) for index, part in enumerate(parts))

    return exact


def size(root: Path, path: str) -> int | None:
    try:
        return location(root, path).stat().st_size
    except OSError:
        return None


def remove(root: Path, paths: Iterable[str]) -> list[str]:
    gone = [path for path in paths if location(root, path).is_file()]
    for path in gone:
        location(root, path).unlink(missing_ok=True)
    return gone


def apple_double(path: Path) -> bool:
    try:
        with path.open("rb") as file:
            return file.read(len(APPLE_DOUBLE)) == APPLE_DOUBLE
    except OSError:
        return False


def stale(path: Path) -> bool:
    return path.is_file() and (path.name.startswith(TEMP_PREFIX) or (path.name.startswith(SIDECAR) and apple_double(path)))


def sidecars(root: Path) -> set[Path]:
    tops = [PurePosixPath(top).parts for top in MANAGED]
    folders = {root.joinpath(*parts[1 : depth + 1]) for parts in tops for depth in range(1, len(parts))}
    return {folder.parent / f"{SIDECAR}{folder.name}" for folder in folders}


def leftovers(root: Path) -> list[Path]:
    inside = {folder / name for top in MANAGED for folder, _, names in walked(root, top) for name in names}
    return sorted(path for path in inside | sidecars(root) if stale(path))


def parents(path: str) -> list[str]:
    top = next((top for top in MANAGED if path.startswith(f"{top}/")), None)
    return [str(folder) for folder in PurePosixPath(path).parents if top and str(folder).startswith(f"{top}/")]


def unlink_stale(found: Iterable[Path]) -> list[Path]:
    gone = [path for path in found if stale(path)]
    for path in gone:
        path.unlink(missing_ok=True)
    return gone


def clean(root: Path) -> list[Path]:
    return unlink_stale(leftovers(root))


def prune(root: Path, removed: Iterable[str]) -> None:
    for folder in sorted({parent for path in removed for parent in parents(path)}, key=len, reverse=True):
        target = location(root, folder)
        if target.is_dir():
            unlink_stale(list(target.iterdir()))
        if target.is_dir() and not any(target.iterdir()):
            target.rmdir()
            unlink_stale([target.parent / f"{SIDECAR}{target.name}"])
