import logging
from pathlib import Path

import fakes
import pytest

from crate import runs
from crate.config import Config
from crate.runs import Run


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return Config(home=tmp_path, roots=())


@pytest.mark.parametrize(
    ("given", "kept"),
    [
        ([{"id": "a", "name": " Friday ", "tracks": ["/1", "/2", "/1"]}], [{"id": "a", "name": "Friday", "tracks": ["/1", "/2"]}]),
        ([{"id": "a", "name": "Empty", "tracks": []}], []),
        ([{"id": "a", "name": "  ", "tracks": ["/1"]}], []),
    ],
)
def test_saves_runs_in_order_without_repeats(config: Config, given: list[Run], kept: list[Run]) -> None:
    assert runs.save(config.runs_path, config.backups_dir, given) == len(kept)
    assert runs.load(config.runs_path, config.backups_dir) == kept


def test_starts_with_no_runs(config: Config) -> None:
    assert runs.load(config.runs_path, config.backups_dir) == []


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
def test_updates_runs_without_losing_ones_saved_elsewhere(config: Config, changed: list[Run], deleted: list[str], kept: list[Run]) -> None:
    runs.save(config.runs_path, config.backups_dir, [FRIDAY, LATE])
    assert runs.update(config.runs_path, config.backups_dir, changed, deleted) == kept
    assert runs.load(config.runs_path, config.backups_dir) == kept


def test_keeps_the_saved_runs_when_a_save_fails_part_way(config: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    runs.save(config.runs_path, config.backups_dir, [FRIDAY])
    saved = fakes.contents(config.home)
    fakes.disk_full_half_way(monkeypatch)
    with pytest.raises(OSError, match="No space left"):
        runs.update(config.runs_path, config.backups_dir, [LATE], [])
    assert fakes.contents(config.home) == saved


def test_falls_back_to_the_last_saved_runs_when_the_file_is_damaged(config: Config, caplog: pytest.LogCaptureFixture) -> None:
    runs.save(config.runs_path, config.backups_dir, [FRIDAY])
    runs.update(config.runs_path, config.backups_dir, [LATE], [])
    config.runs_path.write_text('[{"id": "run-1", "na')
    with caplog.at_level(logging.WARNING):
        assert runs.load(config.runs_path, config.backups_dir) == [LATE, FRIDAY]
    assert [path.read_text() for path in config.home.glob("runs.json.broken-*")] == ['[{"id": "run-1", "na']
    assert "runs.json" in caplog.text
