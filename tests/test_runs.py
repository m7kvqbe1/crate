from pathlib import Path

import pytest

from crate_sort import runs
from crate_sort.runs import Run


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
