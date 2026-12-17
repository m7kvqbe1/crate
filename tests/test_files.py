import json
import logging
import os
from pathlib import Path

import fakes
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


def saved_values(target: Path, backups: Path) -> list[object]:
    return [json.loads(path.read_text()) for path in files.backups_of(target, backups)]


def test_keeps_only_the_last_ten_saves_that_changed_something(tmp_path: Path) -> None:
    target, backups = tmp_path / "runs.json", tmp_path / "backups"
    for number in [*range(12), 11, 11]:
        files.save_json(target, backups, [number])
    assert saved_values(target, backups) == [[number] for number in range(2, 12)]
    assert sorted(path.name for path in (backups / "runs").iterdir()) == sorted(path.name for path in files.backups_of(target, backups))


@pytest.mark.parametrize("damage", [b"", b'[{"id": "run-1", "na', b"\xff\xfe[]"])
def test_falls_back_to_the_newest_backup_that_reads_and_puts_it_back(tmp_path: Path, damage: bytes, caplog: pytest.LogCaptureFixture) -> None:
    target, backups = tmp_path / "runs.json", tmp_path / "backups"
    files.save_json(target, backups, ["good"])
    files.save_json(target, backups, ["newest"])
    newest = files.backups_of(target, backups)[-1]
    newest.write_text("[")
    target.write_bytes(damage)
    with caplog.at_level(logging.WARNING):
        assert files.load_json(target, backups, []) == ["good"]
    assert json.loads(target.read_text()) == ["good"]
    assert [path.read_bytes() for path in tmp_path.glob("runs.json.broken-*")] == [damage]
    assert "runs.json" in caplog.text


def test_moves_a_damaged_file_aside_even_without_a_backup(tmp_path: Path) -> None:
    target = tmp_path / "curated.json"
    target.write_text("[{")
    assert files.load_json(target, tmp_path / "backups", []) == []
    assert [path.read_text() for path in tmp_path.glob("curated.json.broken-*")] == ["[{"]
    assert not target.exists()


def test_leaves_a_deleted_file_deleted(tmp_path: Path) -> None:
    target, backups = tmp_path / "curated.json", tmp_path / "backups"
    files.save_json(target, backups, [{"name": "Dub"}])
    target.unlink()
    assert files.load_json(target, backups, []) == []
    assert not target.exists()


def test_leaves_a_damaged_file_in_place_when_the_backup_cannot_be_put_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target, backups = tmp_path / "runs.json", tmp_path / "backups"
    files.save_json(target, backups, ["good"])
    target.write_text("[")
    fakes.disk_full_half_way(monkeypatch)
    with pytest.raises(OSError, match="No space left"):
        files.load_json(target, backups, [])
    assert sorted(path.name for path in tmp_path.iterdir()) == ["backups", "runs.json"]
    assert target.read_text() == "["


def refused(*_: object) -> None:
    raise OSError(5, "Input/output error")


@pytest.mark.parametrize(("owner", "name"), [(files.os, "replace"), (files, "synced")])
def test_keeps_the_damaged_file_in_place_until_the_backup_has_replaced_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, owner: object, name: str
) -> None:
    target, backups = tmp_path / "runs.json", tmp_path / "backups"
    files.save_json(target, backups, ["good"])
    target.write_text("[")
    monkeypatch.setattr(owner, name, refused)
    with pytest.raises(OSError, match="Input/output error"):
        files.load_json(target, backups, [])
    assert target.read_text() == "["


def test_keeps_the_newest_save_when_the_clock_goes_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target, backups = tmp_path / "runs.json", tmp_path / "backups"
    for number in range(10):
        files.save_json(target, backups, [number])
    monkeypatch.setattr(files, "moment", lambda: "19700101-000000-000000")
    files.save_json(target, backups, ["after"])
    target.write_text("[")
    assert files.load_json(target, backups, []) == ["after"]
