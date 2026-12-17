import os
from pathlib import Path

import pytest

from crate import files


def test_moves_the_finished_file_into_place(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    target.write_text("old")
    with files.staged(target, ".json") as temp:
        temp.write_text("new")
    assert target.read_text() == "new"
    assert list(tmp_path.iterdir()) == [target]


def test_keeps_the_old_file_when_writing_fails_part_way(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    target.write_text("old")
    with pytest.raises(OSError, match="disk full"), files.staged(target, ".json") as temp:
        temp.write_text("ha")
        raise OSError("disk full")
    assert target.read_text() == "old"
    assert list(tmp_path.iterdir()) == [target]


def test_stages_beside_the_target_without_letting_others_read_it(tmp_path: Path) -> None:
    with files.staged(tmp_path / "token", ".token") as temp:
        assert (temp.parent, temp.name.startswith("."), temp.suffix, temp.stat().st_mode & 0o777) == (tmp_path, True, ".token", 0o600)


def test_flushes_the_file_to_disk_before_replacing_the_old_one_then_the_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "runs.json"
    target.write_text("old")
    synced: list[tuple[int, str]] = []
    monkeypatch.setattr(files, "synced", lambda handle: synced.append((os.fstat(handle).st_ino, target.read_text())))
    with files.staged(target, ".json") as temp:
        temp.write_text("new")
    assert synced == [(target.stat().st_ino, "old"), (tmp_path.stat().st_ino, "new")]


@pytest.mark.parametrize(("refusal", "calls"), [(None, ["full"]), (OSError(45, "Operation not supported"), ["full", "fsync"])])
def test_asks_the_drive_to_flush_its_cache_and_falls_back_to_fsync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, refusal: OSError | None, calls: list[str]
) -> None:
    made: list[str] = []

    def full(handle: int, command: int) -> None:
        made.append("full")
        if refusal:
            raise refusal

    monkeypatch.setattr(files.fcntl, "F_FULLFSYNC", 51, raising=False)
    monkeypatch.setattr(files.fcntl, "fcntl", full)
    monkeypatch.setattr(files.os, "fsync", lambda handle: made.append("fsync"))
    files.flush(tmp_path, files.synced)
    assert made == calls
