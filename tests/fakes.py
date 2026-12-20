import hashlib
import os
import plistlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from crate import models

STICK: dict[str, object] = {
    "MountPoint": "/Volumes/TOMDJ",
    "VolumeName": "TOMDJ",
    "FilesystemType": "msdos",
    "FilesystemName": "MS-DOS FAT32",
    "FilesystemUserVisibleName": "MS-DOS (FAT32)",
    "DeviceIdentifier": "disk4s1",
    "Content": "Windows_FAT_32",
    "VolumeUUID": "D0B48A0F-F4A7-3441-B4DF-7C9D3DB21FAF",
    "WholeDisk": False,
    "WritableVolume": True,
    "VolumeAllocationBlockSize": 32768,
}


def tool(folder: Path, monkeypatch: pytest.MonkeyPatch, name: str, script: str) -> Path:
    binaries = folder / "bin"
    binaries.mkdir(parents=True, exist_ok=True)
    path = binaries / name
    path.write_text("#!/bin/sh\n" + script)
    path.chmod(0o755)
    monkeypatch.setenv("PATH", f"{binaries}{os.pathsep}{os.environ['PATH']}")
    return path


def diskutil(folder: Path, monkeypatch: pytest.MonkeyPatch, info: dict[str, object] | None) -> Path:
    log = folder / "diskutil.log"
    if info is None:
        tool(folder, monkeypatch, "diskutil", f'echo "$@" >> "{log}"\nexit 1\n')
        return log
    plist = folder / "diskutil.plist"
    plist.write_bytes(plistlib.dumps(info))
    tool(folder, monkeypatch, "diskutil", f'echo "$@" >> "{log}"\ncat "{plist}"\n')
    return log


def pgrep(folder: Path, monkeypatch: pytest.MonkeyPatch, running: bool) -> Path:
    log = folder / "pgrep.log"
    tool(folder, monkeypatch, "pgrep", f'echo "$@" >> "{log}"\nexit {0 if running else 1}\n')
    return log


def statvfs(monkeypatch: pytest.MonkeyPatch, free: int, fragment: int = 512) -> None:
    monkeypatch.setattr(os, "statvfs", lambda _: SimpleNamespace(f_bavail=free // fragment, f_frsize=fragment))


def disk_full_half_way(monkeypatch: pytest.MonkeyPatch) -> None:
    def half_written(path: Path, data: str, *rest: object, **options: object) -> int:
        with path.open("w") as file:
            file.write(data[: len(data) // 2])
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "write_text", half_written)


def contents(folder: Path) -> dict[str, str]:
    return {str(path.relative_to(folder)): path.read_text() for path in sorted(folder.rglob("*")) if path.is_file()}


def model(models_dir: Path, name: str) -> Path:
    files = [name] if name in models.MIXING else [f"{name}{suffix}" for suffix in models.SUFFIXES]
    models_dir.mkdir(parents=True, exist_ok=True)
    for file in files:
        (models_dir / file).write_bytes(b"weights")
    return models_dir / files[0]


def beat_model(folder: Path, monkeypatch: pytest.MonkeyPatch, size: int = 2_000_000) -> list[str]:
    inference = pytest.importorskip("beat_this.inference")
    from crate.mix import grid

    weights = bytes(size)
    source = folder / "published.ckpt"
    source.write_bytes(weights)
    loaded: list[str] = []
    monkeypatch.setattr(grid, "checkpoint_url", source.as_uri)
    monkeypatch.setitem(models.CHECKSUMS, grid.CHECKPOINT, hashlib.sha256(weights).hexdigest())
    monkeypatch.setattr(inference, "Audio2Frames", lambda checkpoint_path, device, float16: loaded.append(checkpoint_path))
    return loaded
