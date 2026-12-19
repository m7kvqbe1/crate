import os
import pty
import queue
import re
import shutil
import signal
import subprocess
import threading
from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from crate.ffmpeg import BUNDLED

VARIABLE = "CRATE_BAKEN"
LIBRARIES = "CRATE_LIBRARIES"
FALLBACK = "DYLD_FALLBACK_LIBRARY_PATH"
DEFAULT_FALLBACK = "/usr/local/lib:/usr/lib"
MESSAGES = {
    True: "Crate can't find the baken it comes with. Reinstall Crate from the latest release",
    False: "Crate needs baken to write USB sticks. Install it with Homebrew: brew install M-Igashi/tap/baken",
}
BAR = re.compile(r"(\d+)/(\d+)")
ESCAPES = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
POLL_SECONDS = 0.1
STOP_SECONDS = 10
VERSION_SECONDS = 10


class BakenError(Exception):
    pass


@dataclass(frozen=True)
class Finished:
    code: int
    lines: tuple[str, ...]
    errors: tuple[str, ...]


Tick = Callable[[int, int], None]
Halted = Callable[[], bool]


def binary() -> str | None:
    named = os.environ.get(VARIABLE)
    if named:
        return named if Path(named).is_file() else None
    return shutil.which("baken")


def message() -> str:
    return MESSAGES[os.environ.get(BUNDLED) == "1"]


def needed() -> str:
    found = binary()
    if found is None:
        raise BakenError(message())
    return found


def environment() -> dict[str, str]:
    folder = os.environ.get(LIBRARIES)
    if not folder:
        return dict(os.environ)
    return {**os.environ, FALLBACK: f"{folder}:{os.environ.get(FALLBACK) or DEFAULT_FALLBACK}"}


def version() -> str:
    found = binary()
    if found is None:
        return ""
    try:
        answered = subprocess.run(
            [found, "--version"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=VERSION_SECONDS,
            check=False,
            env=environment(),
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return answered.stdout.strip() if answered.returncode == 0 else ""


def readable(text: str) -> tuple[str, ...]:
    return tuple(line.strip() for line in ESCAPES.sub("", text).splitlines() if line.strip() and not BAR.search(line))


def drained(master: int) -> Iterator[str]:
    while True:
        try:
            chunk = os.read(master, 4096)
        except OSError:
            return
        if not chunk:
            return
        yield chunk.decode(errors="replace")


def watch_bar(master: int, ticks: "queue.Queue[tuple[int, int]]", said: list[str]) -> None:
    for text in drained(master):
        said.append(text)
        for done, total in BAR.findall(ESCAPES.sub("", text)):
            ticks.put((int(done), int(total)))


def signal_group(process: subprocess.Popen[str], number: int) -> None:
    with suppress(ProcessLookupError):
        os.killpg(process.pid, number)


def finish(process: subprocess.Popen[str]) -> None:
    signal_group(process, signal.SIGTERM)
    try:
        process.wait(STOP_SECONDS)
    except subprocess.TimeoutExpired:
        signal_group(process, signal.SIGKILL)
        process.wait()


def run(arguments: list[str], tick: Tick, halted: Halted) -> Finished | None:
    master, slave = pty.openpty()
    ticks: queue.Queue[tuple[int, int]] = queue.Queue()
    said: list[str] = []
    try:
        process = subprocess.Popen(
            [needed(), *arguments],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=slave,
            text=True,
            start_new_session=True,
            env=environment(),
        )
    finally:
        os.close(slave)
    bar = threading.Thread(target=watch_bar, args=(master, ticks, said), daemon=True)
    bar.start()
    lines: list[str] = []
    reader = threading.Thread(target=lambda: lines.extend(line.rstrip("\n") for line in process.stdout or ()), daemon=True)
    reader.start()
    try:
        while process.poll() is None:
            if halted():
                return None
            try:
                tick(*ticks.get(timeout=POLL_SECONDS))
            except queue.Empty:
                pass
    finally:
        finish(process)
        reader.join()
        bar.join(STOP_SECONDS)
        os.close(master)
    return Finished(process.returncode, tuple(lines), readable("".join(said)))
