import subprocess
import sys
import time
from collections.abc import Callable

from crate.pipeline import BEAT_GRIDS, GRACE_SECONDS, UPDATE, Command, Pipeline, Plan, Resuming, Status, Then, unheeded

STAMP = "2026-12-15T21:00:00+00:00"
SLEEPER = """
import os, subprocess, sys, time
helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
print(os.getpid(), helper.pid, flush=True)
time.sleep(60)
"""
TETHERED = "from crate import pipeline\npipeline.stop_with_stdin()\n" + SLEEPER
STUBBORN = """
import os, signal, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
print(os.getpid(), flush=True)
time.sleep(60)
"""
WAITING = """
import os, sys, time
print("@progress 0.500 grouping vibes", flush=True)
deadline = time.monotonic() + 10
while not os.path.exists(sys.argv[1]) and time.monotonic() < deadline:
    time.sleep(0.01)
print("6 vibe playlists")
"""


def printing(*lines: str) -> str:
    return "\n".join(f"print({line!r}, flush=True)" for line in lines)


def failing(code: int, *lines: str) -> str:
    return "\n".join(["import sys", *(f"print({line!r}, file=sys.stderr, flush=True)" for line in lines), f"sys.exit({code})"])


def meeting(mine: str, theirs: str, *lines: str, pause: float = 0.0) -> str:
    return "\n".join(
        [
            "import pathlib, sys, time",
            "folder = pathlib.Path(sys.argv[1])",
            f"(folder / {mine!r}).touch()",
            "deadline = time.monotonic() + 10",
            f"while not (folder / {theirs!r}).exists() and time.monotonic() < deadline:",
            "    time.sleep(0.01)",
            f"assert (folder / {theirs!r}).exists(), 'ran alone'",
            f"time.sleep({pause})",
            printing(*lines),
        ]
    )


def scripted(scripts: dict[str, str], *args: str) -> Command:
    def command(name: str) -> list[str]:
        return [sys.executable, "-c", scripts[name], *args]

    return command


def unexpected(name: str) -> list[str]:
    raise AssertionError(f"no step should run, not even {name}")


def pipeline(scripts: dict[str, str], *args: str, grace: float = GRACE_SECONDS, plan: Plan = UPDATE, then: Then = unheeded) -> Pipeline:
    return Pipeline(scripted(scripts, *args), clock=lambda: STAMP, grace=grace, plan=plan, then=then)


def beats(script: str | None = None, *args: str) -> Resuming:
    job = pipeline({"grids": script}, *args, plan=BEAT_GRIDS) if script is not None else Pipeline(unexpected, plan=BEAT_GRIDS)
    return Resuming(job)


def until(runner: Pipeline, check: Callable[[Status], bool]) -> Status:
    for _ in range(1000):
        status = runner.status()
        if check(status):
            return status
        time.sleep(0.01)
    raise AssertionError(f"the pipeline never got there: {runner.status()}")


def until_true(check: Callable[[], list[Status]]) -> list[Status]:
    for _ in range(1000):
        found = check()
        if found:
            return found
        time.sleep(0.01)
    raise AssertionError("it never happened")


def settled(runner: Pipeline) -> Status:
    return until(runner, lambda status: status.state != "running")


def logged(runner: Pipeline) -> Status:
    return until(runner, lambda status: bool(status.log))


def alive(pid: int) -> bool:
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


def gone(pid: int) -> bool:
    for _ in range(200):
        if not alive(pid):
            return True
        time.sleep(0.01)
    return False
