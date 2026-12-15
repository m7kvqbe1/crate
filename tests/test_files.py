from pathlib import Path

import pytest

from crate_sort import files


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
