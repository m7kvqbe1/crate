import threading
import time
import urllib.error
from pathlib import Path

import pytest

from crate_sort import analyse, models, setup

HEADS = [name for name in models.SOURCES if name != models.EXTRACTOR]


def written(models_dir: Path, name: str) -> Path:
    for suffix in models.SUFFIXES:
        (models_dir / f"{name}{suffix}").write_bytes(b"weights")
    return models_dir / f"{name}.onnx"


def finished(downloads: setup.Downloads) -> setup.Download:
    for _ in range(500):
        job = downloads.status()
        if job.state != "running":
            return job
        time.sleep(0.01)
    raise AssertionError("the download never finished")


def test_downloads_only_the_missing_models_one_after_another(tmp_path: Path) -> None:
    written(tmp_path, models.EXTRACTOR)
    (tmp_path / "mood_sad-discogs-effnet-1.onnx").write_bytes(b"weights")
    fetched: list[str] = []

    def fetch(models_dir: Path, name: str) -> Path:
        fetched.append(name)
        return written(models_dir, name)

    downloads = setup.Downloads(fetch)
    assert downloads.start(tmp_path) == setup.Download("running", 0, len(HEADS), HEADS[0])
    assert finished(downloads) == setup.Download("done", len(HEADS), len(HEADS))
    assert fetched == HEADS
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(models.FILES)


def test_runs_one_download_at_a_time_and_reports_progress(tmp_path: Path) -> None:
    reached = threading.Event()
    release = threading.Event()

    def fetch(models_dir: Path, name: str) -> Path:
        if name == HEADS[1]:
            reached.set()
            release.wait(5)
        return written(models_dir, name)

    downloads = setup.Downloads(fetch)
    downloads.start(tmp_path)
    assert reached.wait(5)
    assert downloads.status() == setup.Download("running", 2, len(models.SOURCES), HEADS[1])
    assert downloads.start(tmp_path) is None
    release.set()
    assert finished(downloads).state == "done"


def test_reports_a_failed_download_and_can_try_again(tmp_path: Path) -> None:
    attempts: list[str] = []

    def fetch(models_dir: Path, name: str) -> Path:
        attempts.append(name)
        if len(attempts) == 3:
            raise urllib.error.URLError("timed out")
        return written(models_dir, name)

    downloads = setup.Downloads(fetch)
    downloads.start(tmp_path)
    assert finished(downloads) == setup.Download("failed", 2, len(models.SOURCES), HEADS[1], "<urlopen error timed out>")
    assert downloads.start(tmp_path) == setup.Download("running", 0, len(models.SOURCES) - 2, HEADS[1])
    assert finished(downloads).state == "done"
    assert attempts == [models.EXTRACTOR, *HEADS[:2], *HEADS[1:]]


def test_has_nothing_to_download_once_every_model_is_there(tmp_path: Path) -> None:
    for name in models.SOURCES:
        written(tmp_path, name)
    downloads = setup.Downloads(lambda models_dir, name: pytest.fail(f"downloaded {name} again"))
    assert downloads.start(tmp_path) == setup.Download("done")


def test_fetches_every_listed_model_file_and_nothing_else(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    requested: list[str] = []

    def fetch(url: str, target: Path) -> None:
        requested.append(url)
        target.write_bytes(b"weights")

    monkeypatch.setattr(analyse, "fetch", fetch)
    downloads = setup.Downloads()
    downloads.start(tmp_path / "models")
    assert finished(downloads).state == "done"
    assert requested == [f"{models.SOURCES[name]}/{name}{suffix}" for name in models.SOURCES for suffix in models.SUFFIXES]
    assert sorted(path.name for path in (tmp_path / "models").iterdir()) == sorted(models.FILES)
