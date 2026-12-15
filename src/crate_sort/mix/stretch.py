from collections.abc import Callable
from itertools import accumulate, repeat, takewhile

import numpy as np
from pedalboard import time_stretch
from scipy.signal import resample_poly

from crate_sort.mix.model import SAMPLE_RATE

BLOCK = 4096
MIN_BLOCK = 1024
MAX_BLOCK = 524288
PIVOT = {True: 1920, False: 1088}
LEAD = {True: 1216, False: 2304}
PITCH_NUDGE = 1e-20
VARISPEED: dict[float, tuple[int, int]] = {0.0: (1, 1), 1.0: (84, 89), -1.0: (89, 84)}
NO_CHANGES = np.empty(0, dtype=np.int64)

Predict = Callable[[np.ndarray], np.ndarray]


def pitch_dither(n: int, block: int = BLOCK) -> np.ndarray:
    return np.where((np.arange(n) // block) % 2 == 0, 0.0, PITCH_NUDGE)


def varispeed(audio: np.ndarray, semitones: float) -> tuple[np.ndarray, float]:
    if float(semitones) not in VARISPEED:
        raise ValueError(f"can only shift by -1, 0 or +1 semitone, not {semitones}")
    up, down = VARISPEED[float(semitones)]
    if up == down:
        return audio, 1.0
    return np.ascontiguousarray(resample_poly(audio, up, down, axis=-1), dtype=np.float32), up / down


def respaced(factor: float | np.ndarray, length: int, scale: float) -> float | np.ndarray:
    if not isinstance(factor, np.ndarray):
        return float(factor) * scale
    source = np.minimum((np.arange(length) / scale).astype(np.int64), len(factor) - 1)
    return np.ascontiguousarray(factor[source] * scale)


def beat_staircase(n: int, beat_positions: np.ndarray, factors: np.ndarray, before: float | None = None) -> np.ndarray:
    beats = np.clip(np.asarray(beat_positions, dtype=np.int64), 0, n)
    steps = np.asarray(factors, dtype=np.float64)
    first = steps[0] if before is None else float(before)
    edges = np.concatenate([[0], beats, [n]])
    return np.repeat(np.concatenate([[first], steps]), np.diff(edges))


def change_points(n: int, factor: float | np.ndarray, high_quality: bool) -> np.ndarray:
    dither = np.arange(BLOCK, n, BLOCK) if high_quality else NO_CHANGES
    tempo = np.flatnonzero(np.diff(factor)) + 1 if isinstance(factor, np.ndarray) else NO_CHANGES
    return np.union1d(dither, tempo)


def block_starts(n: int, changes: np.ndarray) -> np.ndarray:
    def following(start: int, _: None) -> int:
        index = int(np.searchsorted(changes, start, side="right"))
        distance = int(changes[index]) - start if index < len(changes) else n - start
        return start + min(max(MIN_BLOCK, min(MAX_BLOCK, distance)), n - start)

    return np.fromiter(takewhile(lambda start: start < n, accumulate(repeat(None), following, initial=0)), dtype=np.int64)


def segments(n: int, factor: float | np.ndarray, high_quality: bool) -> tuple[np.ndarray, np.ndarray]:
    if not isinstance(factor, np.ndarray):
        return np.zeros(1, dtype=np.int64), np.array([1.0 / float(factor)])
    starts = block_starts(n, change_points(n, factor, high_quality))
    return starts, 1.0 / factor[starts]


def predictor(n: int, factor: float | np.ndarray, high_quality: bool = True) -> Predict:
    starts, rates = segments(n, factor, high_quality)
    knots = np.maximum(starts - LEAD[high_quality], 0)
    at_knots = np.concatenate([[0.0], np.cumsum(np.diff(knots) * rates[:-1])])

    def elapsed(positions: np.ndarray) -> np.ndarray:
        index = np.maximum(np.searchsorted(knots, positions, side="right") - 1, 0)
        return at_knots[index] + (positions - knots[index]) * rates[index]

    pivot = PIVOT[high_quality]
    origin = pivot - elapsed(np.float64(pivot))

    def predict(positions: np.ndarray) -> np.ndarray:
        return origin + elapsed(np.asarray(positions, dtype=np.float64))

    return predict


def fit(output: np.ndarray, length: int) -> np.ndarray:
    kept = output[..., :length]
    missing = length - kept.shape[-1]
    if missing <= 0:
        return kept
    return np.concatenate([kept, np.zeros((*kept.shape[:-1], missing), dtype=kept.dtype)], axis=-1)


def stretch(
    audio: np.ndarray, factor: float | np.ndarray, semitones: float = 0.0, high_quality: bool = True, rate: int = SAMPLE_RATE
) -> tuple[np.ndarray, Predict]:
    source = np.ascontiguousarray(audio, dtype=np.float32)
    n = source.shape[-1]
    shifted, scale = varispeed(source, semitones)
    length = shifted.shape[-1]
    given = np.ascontiguousarray(factor, dtype=np.float64) if isinstance(factor, np.ndarray) else float(factor)
    ratio = respaced(given, length, scale)
    pitch = pitch_dither(length) if high_quality else 0.0
    output = time_stretch(shifted, rate, ratio, pitch_shift_in_semitones=pitch, high_quality=high_quality)
    inner = predictor(length, ratio, high_quality)

    def predict(positions: np.ndarray) -> np.ndarray:
        return inner(np.asarray(positions, dtype=np.float64) * scale)

    return fit(output.reshape(*source.shape[:-1], -1), int(np.ceil(predict(np.float64(n))))), predict
