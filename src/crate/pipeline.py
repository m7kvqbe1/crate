import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
import traceback
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal

from crate import progress

STEPS = {"scan": "Scan", "discogs": "Discogs", "analyse": "Analyse", "cluster": "Cluster", "export": "Export"}
STAGES = (("scan",), ("discogs", "analyse"), ("cluster",), ("export",))
GRIDS = "grids"
RETRIES = {"analyse": ["--retry-errors"]}
LOG_LINES = 400
LINE_CHARS = 500
GRACE_SECONDS = 5.0
FELL_SHORT = 3
DONE_CODES = {"discogs": (0, FELL_SHORT)}
STOP_WITH_STDIN = "CRATE_STOP_WITH_STDIN"
ENVIRONMENT = {progress.SWITCH: "1", STOP_WITH_STDIN: "1", "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}

PipelineState = Literal["idle", "running", "done", "failed", "stopped"]
StepState = Literal["waiting", "running", "done", "failed", "skipped", "stopped"]
Command = Callable[[str], list[str]]
Clock = Callable[[], str]
Then = Callable[["Status"], None]


@dataclass(frozen=True)
class Step:
    name: str
    label: str
    state: StepState = "waiting"
    share: float | None = None
    message: str | None = None
    summary: str | None = None
    started: str | None = None
    finished: str | None = None


@dataclass(frozen=True)
class Status:
    state: PipelineState = "idle"
    steps: tuple[Step, ...] = ()
    log: tuple[str, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class Ending:
    state: PipelineState
    error: str | None = None


@dataclass(frozen=True)
class Plan:
    steps: Mapping[str, str]
    stages: tuple[tuple[str, ...], ...]


UPDATE = Plan(STEPS, STAGES)
BEAT_GRIDS = Plan({GRIDS: "Beat grids"}, ((GRIDS,),))


class InvalidSteps(ValueError):
    pass


def step_command(name: str) -> list[str]:
    return [sys.executable, "-m", "crate", name]


def stamp(moment: datetime) -> str:
    return moment.astimezone().isoformat(timespec="seconds")


def now() -> str:
    return stamp(datetime.now())


def problems(steps: object, plan: Plan = UPDATE) -> list[str]:
    if not isinstance(steps, list) or not steps:
        return [f"choose one or more steps: {', '.join(plan.steps)}"]
    unknown = [f"unknown step {json.dumps(step)}" for step in steps if not isinstance(step, str) or step not in plan.steps]
    repeated = [f"{name} is listed more than once" for name in plan.steps if steps.count(name) > 1]
    return list(dict.fromkeys(unknown + repeated))


def changed(status: Status, index: int, change: Callable[[Step], Step]) -> Status:
    return replace(status, steps=tuple(change(step) if position == index else step for position, step in enumerate(status.steps)))


def heard(status: Status, index: int, text: str) -> Status:
    report = progress.parse(text)
    if report is not None:
        share, message = report
        return changed(status, index, lambda step: replace(step, share=share, message=message[:LINE_CHARS] or None))
    line = text[:LINE_CHARS]
    noted = changed(status, index, lambda step: replace(step, summary=line)) if line.strip() else status
    return replace(noted, log=(*status.log, line)[-LOG_LINES:])


def finished(step: Step, state: StepState, moment: str) -> Step:
    return replace(step, state=state, share=1.0 if state == "done" else step.share, finished=moment)


def concluded(status: Status, ending: Ending) -> Status:
    steps = tuple(replace(step, state="skipped") if step.state == "waiting" else step for step in status.steps)
    return replace(status, state=ending.state, steps=steps, error=ending.error)


def stages(steps: tuple[Step, ...], plan: Plan = UPDATE) -> list[list[int]]:
    positions = {step.name: index for index, step in enumerate(steps)}
    found = ([positions[name] for name in stage if name in positions] for stage in plan.stages)
    return [stage for stage in found if stage]


def first(endings: list[Ending | None]) -> Ending | None:
    found = [ending for ending in endings if ending is not None]
    return next((ending for ending in found if ending.state == "failed"), next(iter(found), None))


def outcome(name: str, code: int, stopping: bool) -> StepState:
    if stopping:
        return "stopped"
    return "done" if code in DONE_CODES.get(name, (0,)) else "failed"


def ending(step: Step, state: StepState, code: int) -> Ending | None:
    endings: dict[StepState, Ending | None] = {
        "done": None,
        "failed": Ending("failed", f"{step.label} failed with exit code {code}"),
        "stopped": Ending("stopped"),
    }
    return endings[state]


def signal_group(process: subprocess.Popen[str], signum: signal.Signals) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signum)


def end(processes: list[subprocess.Popen[str]], grace: float) -> None:
    for process in processes:
        signal_group(process, signal.SIGTERM)
    deadline = time.monotonic() + grace
    for process in processes:
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(max(deadline - time.monotonic(), 0))
    for process in processes:
        signal_group(process, signal.SIGKILL)
        process.wait()


def stop_at_end_of_stdin() -> None:
    while os.read(0, 4096):
        pass
    os.killpg(os.getpid(), signal.SIGTERM)


def unheeded(status: Status) -> None:
    return None


def stop_with_stdin() -> None:
    if os.environ.get(STOP_WITH_STDIN) == "1":
        threading.Thread(target=stop_at_end_of_stdin, name="stop-with-stdin", daemon=True).start()


class Pipeline:
    def __init__(
        self,
        command: Command = step_command,
        clock: Clock = now,
        grace: float = GRACE_SECONDS,
        plan: Plan = UPDATE,
        then: Then = unheeded,
    ) -> None:
        self.command = command
        self.clock = clock
        self.grace = grace
        self.plan = plan
        self.then = then
        self.lock = threading.Lock()
        self.current = Status()
        self.stopping = threading.Event()
        self.processes: dict[int, subprocess.Popen[str]] = {}
        self.worker: threading.Thread | None = None
        self.retry = False

    def status(self) -> Status:
        with self.lock:
            return self.current

    def update(self, change: Callable[[Status], Status]) -> None:
        with self.lock:
            self.current = change(self.current)

    def check(self, steps: object, retry: object = False) -> None:
        found = [*problems(steps, self.plan), *([] if isinstance(retry, bool) else ["retry must be true or false"])]
        if found:
            raise InvalidSteps("; ".join(found))

    def start(self, steps: object, retry: object = False) -> Status | None:
        self.check(steps, retry)
        chosen = [name for name in self.plan.steps if isinstance(steps, list) and name in steps]
        with self.lock:
            if self.current.state == "running":
                return None
            self.stopping.clear()
            self.retry = retry is True
            self.current = Status("running", tuple(Step(name, self.plan.steps[name]) for name in chosen))
            self.worker = threading.Thread(target=self.work, name="pipeline", daemon=True)
            self.worker.start()
            return self.current

    def stop(self) -> None:
        with self.lock:
            self.stopping.set()
            processes, worker = list(self.processes.values()), self.worker
        end(processes, self.grace)
        if worker is not None:
            worker.join()

    def launch(self, index: int) -> subprocess.Popen[str] | None:
        with self.lock:
            if self.stopping.is_set():
                return None
            name = self.current.steps[index].name
            process = subprocess.Popen(
                [*self.command(name), *(RETRIES.get(name, []) if self.retry else [])],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env={**os.environ, **ENVIRONMENT},
                encoding="utf-8",
                errors="replace",
                start_new_session=True,
            )
            self.processes[index] = process
            self.current = changed(self.current, index, lambda step: replace(step, state="running", started=self.clock()))
            return process

    def settle(self, index: int, code: int) -> StepState:
        with self.lock:
            self.processes.pop(index, None)
            state = outcome(self.current.steps[index].name, code, self.stopping.is_set())
            self.current = changed(self.current, index, lambda step: finished(step, state, self.clock()))
            return state

    def run(self, index: int, step: Step) -> Ending | None:
        try:
            process = self.launch(index)
        except OSError as error:
            self.update(lambda status: changed(status, index, lambda found: finished(found, "failed", self.clock())))
            return Ending("failed", f"{step.label} couldn't start: {error}")
        if process is None:
            return Ending("stopped")
        with process:
            for text in process.stdout or ():
                self.update(lambda status: heard(status, index, text.rstrip("\n")))
            code = process.wait()
        return ending(step, self.settle(index, code), code)

    def run_stage(self, stage: list[int], steps: tuple[Step, ...]) -> Ending | None:
        with ThreadPoolExecutor(len(stage), thread_name_prefix="pipeline-step") as pool:
            return first(list(pool.map(lambda index: self.run(index, steps[index]), stage)))

    def work(self) -> None:
        try:
            steps = self.status().steps
            result = next((found for stage in stages(steps, self.plan) if (found := self.run_stage(stage, steps)) is not None), Ending("done"))
        except Exception as error:
            traceback.print_exc()
            result = Ending("failed", str(error) or type(error).__name__)
        self.update(lambda status: concluded(status, result))
        self.then(self.status())


class Resuming:
    def __init__(self, job: Pipeline) -> None:
        self.job = job
        self.lock = threading.Lock()
        self.paused = False

    def pause(self) -> None:
        with self.lock:
            self.paused = self.paused or self.job.status().state == "running"
        self.job.stop()

    def resume(self, update: Status) -> None:
        with self.lock:
            wanted, self.paused = update.state != "stopped" and (self.paused or update.state == "done"), False
        if wanted:
            self.job.start([GRIDS])
