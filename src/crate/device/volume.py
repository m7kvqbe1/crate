import os
import plistlib
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from xml.parsers.expat import ExpatError

SUPPORTED = frozenset({"FAT32", "FAT16"})
FILE_SYSTEMS = {"FAT32": "FAT32", "FAT16": "FAT16", "HFS+": "HFS+", "Mac OS Extended": "HFS+"}
PARTITION_TYPES = {
    "DOS_FAT_12": 0x01,
    "DOS_FAT_16_S": 0x04,
    "DOS_FAT_16": 0x06,
    "Windows_NTFS": 0x07,
    "DOS_FAT_32": 0x0B,
    "Windows_FAT_32": 0x0C,
    "Windows_FAT_16": 0x0E,
    "Linux": 0x83,
    "Apple_HFS": 0xAF,
}
FAT32_LBA = 0x0C
GUID = re.compile(r"[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}", re.IGNORECASE)
PARTITION = re.compile(r"disk\d+s(\d+)")
TIMEOUT_SECONDS = 30
CONFIRMED = "only an MBR partition of type 0x0C (FAT32 LBA) is confirmed on real XDJ-700s"
EVERY_PLAYER = "and only FAT16 or FAT32 sticks work in every Pioneer player"
WHY_NOT = {"HFS+": "where players like the CDJ-3000 can't find Crate Dig's library: format it as MS-DOS (FAT32), which every player reads"}


@dataclass(frozen=True)
class Volume:
    mount_point: str
    label: str
    file_system: str
    device: str
    content: str
    uuid: str
    whole_disk: bool
    writable: bool
    cluster: int = 0

    @property
    def partition(self) -> int | None:
        found = PARTITION.fullmatch(self.device)
        return int(found[1]) if found else None

    @property
    def partition_type(self) -> int | None:
        return PARTITION_TYPES.get(self.content)


@dataclass(frozen=True)
class Space:
    free: int
    cluster: int

    def footprint(self, size: int) -> int:
        return -(-size // self.cluster) * self.cluster


def file_system(found: dict[str, object]) -> str:
    names = f"{found.get('FilesystemName', '')} {found.get('FilesystemUserVisibleName', '')}"
    shown = str(found.get("FilesystemUserVisibleName") or found.get("FilesystemType") or "an unknown file system")
    return next((kind for mark, kind in FILE_SYSTEMS.items() if mark in names), shown)


def whole_number(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def described(found: dict[str, object]) -> Volume | None:
    if not found.get("MountPoint"):
        return None
    return Volume(
        mount_point=str(found["MountPoint"]),
        label=str(found.get("VolumeName") or found["MountPoint"]),
        file_system=file_system(found),
        device=str(found.get("DeviceIdentifier", "")),
        content=str(found.get("Content", "")),
        uuid=str(found.get("VolumeUUID") or found.get("DiskUUID") or ""),
        whole_disk=bool(found.get("WholeDisk")),
        writable=bool(found.get("WritableVolume")),
        cluster=whole_number(found.get("VolumeAllocationBlockSize")),
    )


def inspect(target: Path) -> Volume | None:
    command = ["diskutil", "info", "-plist", str(target)]
    try:
        found = plistlib.loads(subprocess.run(command, check=True, capture_output=True, timeout=TIMEOUT_SECONDS).stdout)
    except (OSError, subprocess.SubprocessError, ValueError, ExpatError):
        return None
    return described(found) if isinstance(found, dict) else None


def rekordbox_running() -> bool:
    return subprocess.run(["pgrep", "-x", "rekordbox"], capture_output=True, timeout=TIMEOUT_SECONDS).returncode == 0


def space(path: Path, cluster: int = 0) -> Space:
    found = os.statvfs(next(folder for folder in (path, *path.parents) if folder.exists()))
    return Space(found.f_bavail * found.f_frsize, max(cluster, found.f_frsize, 1))


def refusals(target: Path, found: Volume | None) -> list[str]:
    if found is None:
        return [f"{target} is not the root of a mounted volume"]
    checks = (
        (Path(found.mount_point) != target, f"{target} is not the root of a volume: export to {found.mount_point} instead"),
        (found.file_system not in SUPPORTED, f"{found.label} is {found.file_system}, {WHY_NOT.get(found.file_system, EVERY_PLAYER)}"),
        (not found.writable, f"{found.label} is read-only"),
    )
    return [text for failed, text in checks if failed]


def type_name(found: Volume) -> str:
    kind = found.partition_type
    return f"0x{kind:02X} ({found.content})" if kind is not None else found.content or "unknown"


def partition_problem(found: Volume) -> str:
    checks = (
        (found.whole_disk, "has no partition table"),
        (bool(GUID.fullmatch(found.content)), "is on a GUID partition map"),
        (found.partition_type != FAT32_LBA, f"has partition type {type_name(found)}"),
    )
    return next((text for failed, text in checks if failed), "")


def warnings(found: Volume) -> list[str]:
    problem = partition_problem(found)
    later = f"{found.label} is partition {found.partition}; players read the first partition unless another holds the library"
    return [*([f"{found.label} {problem}; {CONFIRMED}"] if problem else []), *([] if found.partition in (None, 1) else [later])]
