from pathlib import Path

import fakes
import pytest

from crate import runs
from crate.runs import Run


@pytest.mark.parametrize(
    ("given", "kept"),
    [
        ([{"id": "a", "name": " Friday ", "tracks": ["/1", "/2", "/1"]}], [{"id": "a", "name": "Friday", "tracks": ["/1", "/2"]}]),
        ([{"id": "a", "name": "Empty", "tracks": []}], []),
        ([{"id": "a", "name": "  ", "tracks": ["/1"]}], []),
    ],
)
def test_saves_runs_in_order_without_repeats(tmp_path: Path, given: list[Run], kept: list[Run]) -> None:
    path = tmp_path / "runs.json"
    assert runs.save(path, given) == len(kept)
    assert runs.load(path) == kept


def test_starts_with_no_runs(tmp_path: Path) -> None:
    assert runs.load(tmp_path / "runs.json") == []


FRIDAY: Run = {"id": "run-1", "name": "Friday", "tracks": ["/1", "/2"]}
LATE: Run = {"id": "mix-20261215-0300-late-one", "name": "Late one", "tracks": ["/3", "/4"]}


@pytest.mark.parametrize(
    ("changed", "deleted", "kept"),
    [
        ([{**FRIDAY, "name": "Friday night"}], [], [{**FRIDAY, "name": "Friday night"}, LATE]),
        ([], ["run-1"], [LATE]),
        ([FRIDAY, {"id": "run-2", "name": "Sunday", "tracks": ["/5"]}], [], [FRIDAY, {"id": "run-2", "name": "Sunday", "tracks": ["/5"]}, LATE]),
        ([FRIDAY], ["mix-20261215-0300-late-one"], [FRIDAY]),
    ],
)
def test_updates_runs_without_losing_ones_saved_elsewhere(tmp_path: Path, changed: list[Run], deleted: list[str], kept: list[Run]) -> None:
    path = tmp_path / "runs.json"
    runs.save(path, [FRIDAY, LATE])
    assert runs.update(path, changed, deleted) == kept
    assert runs.load(path) == kept


def test_keeps_the_saved_runs_when_a_save_fails_part_way(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "runs.json"
    runs.save(path, [FRIDAY])
    fakes.disk_full_half_way(monkeypatch)
    with pytest.raises(OSError, match="No space left"):
        runs.update(path, [LATE], [])
    assert runs.load(path) == [FRIDAY]
    assert list(tmp_path.iterdir()) == [path]
