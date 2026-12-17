from pathlib import Path

import fakes
import pytest

from crate.device import volume
from crate.device.volume import Space, Volume

TARGET = Path("/Volumes/TOMDJ")
CONFIRMED = "only an MBR partition of type 0x0C (FAT32 LBA) is confirmed on real XDJ-700s"
SECOND = "TOMDJ is partition 2; players read the first partition unless another holds the library"
EXFAT = {"FilesystemType": "exfat", "FilesystemName": "ExFAT", "FilesystemUserVisibleName": "ExFAT"}
FAT16 = {"FilesystemName": "MS-DOS FAT16", "FilesystemUserVisibleName": "MS-DOS (FAT16)", "Content": "Windows_FAT_16"}
HFS = {"FilesystemType": "hfs", "FilesystemName": "Journaled HFS+", "FilesystemUserVisibleName": "Mac OS Extended (Journaled)"}
REFORMAT = "TOMDJ is HFS+, where players like the CDJ-3000 can't find Crate Dig's library: format it as MS-DOS (FAT32), which every player reads"


def stick(**changes: object) -> dict[str, object]:
    return {**fakes.STICK, **changes}


def described(**changes: object) -> Volume:
    found = volume.described(stick(**changes))
    assert found is not None
    return found


def test_reads_the_volume_from_diskutil(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = fakes.diskutil(tmp_path, monkeypatch, fakes.STICK)
    assert volume.inspect(TARGET) == Volume(
        "/Volumes/TOMDJ", "TOMDJ", "FAT32", "disk4s1", "Windows_FAT_32", "D0B48A0F-F4A7-3441-B4DF-7C9D3DB21FAF", False, True, 32768
    )
    assert log.read_text() == "info -plist /Volumes/TOMDJ\n"


@pytest.mark.parametrize("info", [None, stick(MountPoint="")], ids=["unknown to diskutil", "not mounted"])
def test_finds_no_volume_where_diskutil_has_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, info: dict[str, object] | None) -> None:
    fakes.diskutil(tmp_path, monkeypatch, info)
    assert volume.inspect(TARGET) is None


def test_finds_no_volume_when_diskutil_prints_nonsense(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fakes.tool(tmp_path, monkeypatch, "diskutil", "echo '<plist><dict><key>'\n")
    assert volume.inspect(TARGET) is None


@pytest.mark.parametrize(
    ("changes", "file_system"),
    [
        ({}, "FAT32"),
        (FAT16, "FAT16"),
        (HFS, "HFS+"),
        (EXFAT, "ExFAT"),
        ({"FilesystemType": "apfs", "FilesystemName": "APFS", "FilesystemUserVisibleName": "APFS"}, "APFS"),
        ({"FilesystemName": "MS-DOS FAT12", "FilesystemUserVisibleName": "MS-DOS (FAT12)"}, "MS-DOS (FAT12)"),
    ],
)
def test_names_the_file_system(changes: dict[str, object], file_system: str) -> None:
    assert volume.file_system(stick(**changes)) == file_system


@pytest.mark.parametrize(
    ("target", "changes", "refusals"),
    [
        (TARGET, {}, []),
        (TARGET, FAT16, []),
        (TARGET / "Contents", {}, ["/Volumes/TOMDJ/Contents is not the root of a volume: export to /Volumes/TOMDJ instead"]),
        (TARGET, EXFAT, ["TOMDJ is ExFAT, and only FAT16 or FAT32 sticks work in every Pioneer player"]),
        (TARGET, {**HFS, "Content": "Apple_HFS"}, [REFORMAT]),
        (TARGET, {"WritableVolume": False}, ["TOMDJ is read-only"]),
    ],
)
def test_refuses_anything_but_the_root_of_a_writable_fat_volume(
    target: Path, changes: dict[str, object], refusals: list[str]
) -> None:
    assert volume.refusals(target, described(**changes)) == refusals


def test_refuses_a_path_that_is_not_a_volume() -> None:
    assert volume.refusals(TARGET, None) == ["/Volumes/TOMDJ is not the root of a mounted volume"]


@pytest.mark.parametrize(
    ("changes", "warnings"),
    [
        ({}, []),
        ({"Content": "DOS_FAT_32"}, [f"TOMDJ has partition type 0x0B (DOS_FAT_32); {CONFIRMED}"]),
        ({"DeviceIdentifier": "disk4s2"}, [SECOND]),
        (
            {"Content": "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7", "DeviceIdentifier": "disk4s2"},
            [f"TOMDJ is on a GUID partition map; {CONFIRMED}", SECOND],
        ),
        ({"DeviceIdentifier": "disk4", "WholeDisk": True, "Content": ""}, [f"TOMDJ has no partition table; {CONFIRMED}"]),
        ({"Content": "Apple_HFS", "FilesystemType": "hfs"}, [f"TOMDJ has partition type 0xAF (Apple_HFS); {CONFIRMED}"]),
        ({"Content": "Mystery"}, [f"TOMDJ has partition type Mystery; {CONFIRMED}"]),
    ],
)
def test_warns_about_partitions_not_confirmed_on_an_xdj_700(changes: dict[str, object], warnings: list[str]) -> None:
    assert volume.warnings(described(**changes)) == warnings


@pytest.mark.parametrize("running", [True, False])
def test_asks_pgrep_for_rekordbox_by_its_exact_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, running: bool) -> None:
    log = fakes.pgrep(tmp_path, monkeypatch, running)
    assert volume.rekordbox_running() is running
    assert log.read_text() == "-x rekordbox\n"


@pytest.mark.parametrize(("cluster", "unit"), [(32768, 32768), (0, 512)])
def test_measures_free_space_in_whole_clusters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cluster: int, unit: int) -> None:
    fakes.statvfs(monkeypatch, free=10 << 20)
    found = volume.space(tmp_path / "not" / "made" / "yet", cluster)
    assert found == Space(10 << 20, unit)
    assert [found.footprint(size) for size in (0, 1, unit, unit + 1)] == [0, unit, unit, 2 * unit]
