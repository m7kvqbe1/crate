import re
from collections.abc import Sequence
from pathlib import Path

import pytest

from crate.device import backups, manifest
from crate.device.manifest import Manifest
from crate.device.paths import TEMP_PREFIX
from crate.device.volume import Space


def stamp(day: int) -> str:
    return f"202612{day:02d}-104300-000000"


def backup(folder: Path, day: int, *names: str) -> Path:
    path = folder / stamp(day)
    path.mkdir(parents=True)
    for name in ("export.pdb", "manifest.json", *names):
        (path / name).write_bytes(b"library")
    return path


def test_copies_the_library_and_crates_record_into_a_dated_folder(tmp_path: Path) -> None:
    stick = tmp_path / "stick"
    stick.mkdir()
    files = [stick / "export.pdb", stick / "exportLibrary.db", stick / "exportLibrary.db-wal"]
    for file in files:
        file.write_bytes(file.name.encode())
    record = Manifest(claims=("/Contents/A/B/a.mp3",), files={"/PIONEER/rekordbox/export.pdb": "abc"})
    taken = backups.take(tmp_path / "backups", files, record)
    assert taken.parent == tmp_path / "backups"
    assert re.fullmatch(r"\d{8}-\d{6}-\d{6}", taken.name)
    assert {path.name: path.read_bytes() for path in taken.iterdir() if path.name != "manifest.json"} == {
        file.name: file.name.encode() for file in files
    }
    assert manifest.load(taken / "manifest.json") == record
    assert backups.listed(tmp_path / "backups") == [backups.Backup(taken, taken.name, True)]


def test_leaves_no_half_made_backup_when_a_file_cannot_be_copied(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        backups.take(tmp_path / "backups", [tmp_path / "export.pdb"], Manifest())
    assert list((tmp_path / "backups").iterdir()) == []


@pytest.mark.parametrize(
    ("rekordbox", "kept"),
    [
        ((), range(3, 13)),
        ((11,), range(3, 13)),
        ((1,), (1, *range(3, 13))),
        ((1, 2), range(2, 13)),
    ],
    ids=["none hold rekordbox's copy", "a recent one does", "only the oldest does", "the two oldest do"],
)
def test_keeps_the_newest_ten_and_the_newest_holding_rekordboxs_copy(tmp_path: Path, rekordbox: tuple[int, ...], kept: Sequence[int]) -> None:
    for day in range(1, 13):
        backup(tmp_path, day, *(["exportSyncCore.db"] if day in rekordbox else []))
    backups.prune(tmp_path)
    assert sorted(path.name for path in tmp_path.iterdir()) == [stamp(day) for day in kept]


def test_counts_older_export_pdb_copies_as_backups_of_export_pdb_alone(tmp_path: Path) -> None:
    for day in range(1, 7):
        (tmp_path / f"export-{stamp(day)}.pdb").write_bytes(b"library")
    for day in range(7, 13):
        backup(tmp_path, day, ".DS_Store")
    (tmp_path / ".DS_Store").write_bytes(b"finder")
    (tmp_path / f"{TEMP_PREFIX}abc").mkdir()
    backups.prune(tmp_path)
    older = [f"export-{stamp(day)}.pdb" for day in range(3, 7)]
    assert sorted(path.name for path in tmp_path.iterdir()) == [".DS_Store", *(stamp(day) for day in range(7, 13)), *older]
    assert not any(backup.rekordbox for backup in backups.listed(tmp_path))


def test_keeps_a_new_backup_when_older_ones_cannot_be_cleared(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path / "backups"
    for day in range(1, 12):
        backup(folder, day)
    library = tmp_path / "export.pdb"
    library.write_bytes(b"library")

    def stuck(path: Path) -> None:
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(backups, "discard", stuck)
    taken = backups.take(folder, [library], Manifest())
    assert (taken / "export.pdb").read_bytes() == b"library"
    assert len(backups.listed(folder)) == 12


def test_lists_nothing_before_the_first_backup(tmp_path: Path) -> None:
    assert backups.listed(tmp_path / "backups") == []


def test_needs_room_for_every_file_in_whole_blocks(tmp_path: Path) -> None:
    sizes = {"export.pdb": 1, "exportLibrary.db": 4096, "manifest.json": 4097}
    for name, size in sizes.items():
        (tmp_path / name).write_bytes(b"x" * size)
    assert backups.needed([tmp_path / name for name in sizes], Space(0, 4096)) == 4096 + 4096 + 8192


@pytest.mark.parametrize(
    ("names", "holds"),
    [
        (
            ("export.pdb", "exportExt.pdb", "exportLibrary.db-wal", "exportSyncCore.db", "manifest.json"),
            ["export.pdb", "exportExt.pdb", "rekordbox's OneLibrary copy"],
        ),
        (("export.pdb", "exportExt.pdb-shm", "manifest.json"), ["export.pdb", "exportExt.pdb"]),
        (("export.pdb", "exportLibrary.db", "manifest.json"), ["export.pdb", "rekordbox's OneLibrary copy"]),
    ],
    ids=["everything", "exportExt.pdb alone", "OneLibrary alone"],
)
def test_says_what_a_backup_holds_and_its_size(tmp_path: Path, names: tuple[str, ...], holds: list[str]) -> None:
    folder = tmp_path / stamp(17)
    folder.mkdir()
    for name in names:
        (folder / name).write_bytes(b"x" * len(name))
    (found,) = backups.listed(tmp_path)
    assert (backups.holds(found), backups.size(found), backups.when(found)) == (holds, sum(map(len, names)), "17 Dec 2026 10:43:00")


def test_reads_an_older_export_pdb_copy_as_a_backup_of_export_pdb_alone(tmp_path: Path) -> None:
    older = tmp_path / f"export-{stamp(3)}.pdb"
    older.write_bytes(b"library")
    (found,) = backups.listed(tmp_path)
    assert backups.contents(found) == {"export.pdb": older}
    assert (backups.holds(found), backups.size(found), backups.when(found)) == (["export.pdb"], 7, "3 Dec 2026 10:43:00")
