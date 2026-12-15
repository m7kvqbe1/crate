import json
import threading
import time
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from crate_sort import db, sticks
from crate_sort.config import Config
from crate_sort.device import export, volume

MINUTES = 60.0
FLAC_BYTES = 30_000_000
MP3_BYTES = 9_000_000


def library(tmp_path: Path, files: dict[str, tuple[int, float]]) -> Config:
    config = Config(home=tmp_path / "home", roots=())
    config.home.mkdir()
    with closing(db.connect(config.database_path)) as connection:
        for path, (size, seconds) in files.items():
            connection.execute("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/music', ?, 1, ?)", (path, size, path))
            connection.execute("INSERT INTO analysis (path, mtime, duration) VALUES (?, 1, ?)", (path, seconds))
        connection.commit()
    crate = {"id": "vibe-1", "name": "Deep", "folder": "House", "description": "", "tracks": list(files)}
    config.playlists_path.write_text(json.dumps({"vibes": [crate], "mixes": [], "roles": []}))
    return config


def stick(path: Path, **changes: object) -> volume.Volume:
    found = volume.Volume(str(path), path.name, "FAT32", "disk4s1", "Windows_FAT_32", "6E5F-1A2B", False, True, 32768)
    return replace(found, **changes)


def plugged(tmp_path: Path, *names: str) -> list[Path]:
    paths = [tmp_path / "Volumes" / name for name in names]
    for path in paths:
        path.mkdir(parents=True)
    return paths


class FakeExport:
    def __init__(self, layout: export.Layout | None = None, failure: Exception | None = None) -> None:
        self.layout = layout or export.Layout((), (), (), 0, 0, ())
        self.failure = failure
        self.reached = threading.Event()
        self.carry_on = threading.Event()
        self.ran: list[tuple[Path, export.Options]] = []

    def wait(self, stop: threading.Event | None) -> None:
        deadline = time.monotonic() + 5
        while not self.carry_on.is_set() and not (stop is not None and stop.is_set()) and time.monotonic() < deadline:
            time.sleep(0.01)

    def preview(self, config: Config, target: Path, options: export.Options, report: export.Report) -> export.Preview:
        self.ran.append((target, options))
        report(export.Progress("planning", "/music/a.flac", 1, 2))
        self.reached.set()
        self.carry_on.wait(5)
        report(export.Progress("planning", "/music/b.flac", 2, 2))
        if self.failure:
            raise self.failure
        place = export.Destination(root=target, workspace=config.home / "device" / "x", label=target.name, warnings=("a warning",))
        return export.Preview(place, self.layout)

    def write(self, config: Config, target: Path, options: export.Options, report: export.Report, stop: threading.Event | None) -> export.Summary:
        self.ran.append((target, options))
        report(export.Progress("audio", "/Contents/Anton Zap/a.aiff", 1, 2))
        self.reached.set()
        self.wait(stop)
        if stop is not None and stop.is_set():
            raise export.Stopped("stopped after 1 of 2 files (audio)")
        if self.failure:
            raise self.failure
        report(export.Progress("writing", "/PIONEER/rekordbox/export.pdb", 1, 1))
        return export.Summary(target, target.name, True, 2, 1, 1, 0, 0, 2, ())


def settle(found: sticks.Sticks) -> sticks.Job:
    worker = found.worker
    assert worker is not None
    worker.join(5)
    return found.current()
