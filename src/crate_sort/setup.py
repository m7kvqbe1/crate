import threading
import traceback
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Literal

from crate_sort import analyse, models

JobState = Literal["idle", "running", "done", "failed"]
Fetch = Callable[[Path, str], Path]


@dataclass(frozen=True)
class Download:
    state: JobState = "idle"
    done: int = 0
    total: int = 0
    current: str | None = None
    error: str | None = None


class Downloads:
    def __init__(self, fetch: Fetch = analyse.download) -> None:
        self.fetch = fetch
        self.lock = threading.Lock()
        self.job = Download()

    def status(self) -> Download:
        with self.lock:
            return self.job

    def update(self, change: Callable[[Download], Download]) -> None:
        with self.lock:
            self.job = change(self.job)

    def start(self, models_dir: Path) -> Download | None:
        names = models.missing(models_dir)
        with self.lock:
            if self.job.state == "running":
                return None
            self.job = Download("running", 0, len(names), names[0]) if names else Download("done")
            started = self.job
        if names:
            threading.Thread(target=self.work, args=(models_dir, names), name="model-download", daemon=True).start()
        return started

    def work(self, models_dir: Path, names: list[str]) -> None:
        try:
            for index, name in enumerate(names):
                self.update(partial(replace, done=index, current=name))
                self.fetch(models_dir, name)
        except Exception as error:
            traceback.print_exc()
            self.update(partial(replace, state="failed", error=str(error) or type(error).__name__))
            return
        self.update(lambda _: Download("done", len(names), len(names)))
