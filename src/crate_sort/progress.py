import os
import re
import time
from collections.abc import Callable

SWITCH = "CRATE_PROGRESS"
INTERVAL = 0.25
LINE = re.compile(r"@progress (\d+(?:\.\d+)?)(?: (.*))?")

Report = Callable[[float, str], None]
Clock = Callable[[], float]


def line(share: float, message: str) -> str:
    return f"@progress {min(max(share, 0.0), 1.0):.3f} {' '.join(message.splitlines())}"


def parse(text: str) -> tuple[float, str] | None:
    found = LINE.fullmatch(text)
    return (min(float(found[1]), 1.0), found[2] or "") if found else None


def quiet(share: float, message: str) -> None:
    return None


class Reporter:
    def __init__(self, clock: Clock = time.monotonic, interval: float = INTERVAL) -> None:
        self.clock = clock
        self.interval = interval
        self.last: float | None = None

    def __call__(self, share: float, message: str) -> None:
        moment = self.clock()
        if share < 1 and self.last is not None and moment - self.last < self.interval:
            return
        self.last = moment
        print(line(share, message), flush=True)


def reporter(clock: Clock = time.monotonic, interval: float = INTERVAL) -> Report:
    return Reporter(clock, interval) if os.environ.get(SWITCH) == "1" else quiet
