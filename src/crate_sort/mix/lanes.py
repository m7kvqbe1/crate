from collections.abc import Callable, Iterable

import numpy as np

from crate_sort.mix.model import KILL_DB, OPEN_HIGHPASS, OPEN_LOWPASS, Control, Lane, Point

NEUTRAL: dict[str, float] = {
    "fader": 1.0,
    "trim": 0.0,
    "low": 0.0,
    "mid": 0.0,
    "high": 0.0,
    "highpass": OPEN_HIGHPASS,
    "lowpass": OPEN_LOWPASS,
    "echo": 0.0,
    "vocal": 1.0,
}

Ease = Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]
EASES: dict[str, Ease] = {
    "linear": lambda start, end, x: start + (end - start) * x,
    "sine": lambda start, end, x: start + (end - start) * np.sin(np.pi / 2 * x),
    "cosine": lambda start, end, x: start + (end - start) * (1 - np.cos(np.pi / 2 * x)),
    "log": lambda start, end, x: np.maximum(start, 1e-9) * np.power(np.maximum(end, 1e-9) / np.maximum(start, 1e-9), x),
}


def evaluate(lane: Lane | None, control: Control, beats: np.ndarray) -> np.ndarray:
    positions = np.asarray(beats, dtype=np.float64)
    points = sorted(lane.points, key=lambda point: point.beat) if lane is not None else []
    if len(points) < 2:
        return np.full(positions.shape, points[0].value if points else NEUTRAL[control])
    at = np.array([point.beat for point in points], dtype=np.float64)
    values = np.array([point.value for point in points], dtype=np.float64)
    shapes = np.array([point.curve for point in points])
    after = np.searchsorted(at, positions, side="right")
    following = np.clip(after, 1, len(points) - 1)
    previous = following - 1
    span = np.where(at[following] > at[previous], at[following] - at[previous], 1.0)
    x = np.clip((positions - at[previous]) / span, 0.0, 1.0)
    with np.errstate(all="ignore"):
        eased = np.select(
            [shapes[following] == name for name in EASES],
            [ease(values[previous], values[following], x) for ease in EASES.values()],
        )
    held = np.where(after == 0, values[0], values[-1])
    return np.where((after > 0) & (after < len(points)), eased, held)


def gain(decibels: np.ndarray) -> np.ndarray:
    levels = np.asarray(decibels, dtype=np.float64)
    return np.where(levels <= KILL_DB, 0.0, np.power(10.0, np.maximum(levels, KILL_DB) / 20.0))


def shifted(lane: Lane, offset: float) -> Lane:
    return Lane(lane.control, tuple(Point(point.beat + offset, point.value, point.curve) for point in lane.points))


def merged(lanes: Iterable[Lane]) -> tuple[Lane, ...]:
    gathered = list(lanes)
    controls = list(dict.fromkeys(lane.control for lane in gathered))
    return tuple(
        Lane(
            control,
            tuple(sorted((point for lane in gathered if lane.control == control for point in lane.points), key=lambda point: point.beat)),
        )
        for control in controls
    )


def find(lanes: Iterable[Lane], control: Control) -> Lane | None:
    return next((lane for lane in lanes if lane.control == control), None)
