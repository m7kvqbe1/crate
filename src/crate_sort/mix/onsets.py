from functools import cache
from itertools import pairwise

import numpy as np
from scipy.signal import butter, sosfiltfilt

EDGES = (120.0, 250.0, 800.0, 3000.0, 8000.0)
SMOOTHING = 0.01
FLOOR_DB = 60.0
ON_BEAT = 0.125
PEAK_PERCENTILE = 95


@cache
def filters(rate: int) -> tuple[np.ndarray, ...]:
    edges = [edge for edge in EDGES if edge < 0.45 * rate]
    return (
        butter(4, edges[0], "lowpass", fs=rate, output="sos"),
        *(butter(4, pair, "bandpass", fs=rate, output="sos") for pair in pairwise(edges)),
        butter(4, edges[-1], "highpass", fs=rate, output="sos"),
    )


def band_onsets(mono: np.ndarray, rate: int, hop: int) -> np.ndarray:
    signal = np.asarray(mono, dtype=np.float64)
    frames = max(-(-len(signal) // hop), 1)
    if len(signal) < 8 * hop or not np.any(signal):
        return np.zeros((len(filters(rate)), frames))
    taps = np.hanning(max(round(SMOOTHING * rate / hop), 1) + 2)[1:-1]
    blocks = np.arange(0, len(signal), hop)
    floor = float(np.mean(signal**2)) * 10 ** (-FLOOR_DB / 10)
    return np.array(
        [
            rise(
                np.convolve(np.add.reduceat(sosfiltfilt(sos, signal) ** 2, blocks) / hop, taps / taps.sum(), mode="same"),
                floor,
                len(taps),
            )
            for sos in filters(rate)
        ]
    )


def rise(power: np.ndarray, floor: float, guard: int) -> np.ndarray:
    level = 10 * np.log10(np.maximum(power, floor))
    return np.where(np.arange(len(level)) >= guard, np.maximum(np.diff(level, prepend=level[:1]), 0.0), 0.0)


def frame_times(frames: int, hop: int, rate: int) -> np.ndarray:
    return np.arange(frames) * hop / rate


def onset_envelope(mono: np.ndarray, rate: int, hop: int = 64) -> tuple[np.ndarray, np.ndarray]:
    rows = band_onsets(mono, rate, hop)
    return frame_times(rows.shape[1], hop, rate), rows.sum(axis=0)


def spacing(marks: np.ndarray) -> np.ndarray:
    return np.diff(marks, append=2 * marks[-1] - marks[-2])


def nearest(points: np.ndarray, marks: np.ndarray) -> np.ndarray:
    after = np.clip(np.searchsorted(marks, points), 1, len(marks) - 1)
    return np.where(points - marks[after - 1] <= marks[after] - points, after - 1, after)


def phase_offset(times: np.ndarray, strength: np.ndarray, marks: np.ndarray) -> tuple[float, float]:
    if len(marks) < 2 or not len(times):
        return 0.0, 0.0
    index = nearest(times, marks)
    periods = spacing(marks)[index]
    phase = (times - marks[index]) / periods
    near = np.abs(phase) <= ON_BEAT
    if not near.any():
        return 0.0, 0.0
    weights = np.maximum(strength[near] - np.percentile(strength[near], PEAK_PERCENTILE), 0.0)
    resultant = complex(np.sum(weights * np.exp(2j * np.pi * phase[near])))
    total = float(weights.sum())
    if total == 0 or abs(resultant) == 0:
        return 0.0, 0.0
    angle = float(np.angle(resultant)) / (2 * np.pi)
    return angle * float(np.median(periods[near])), abs(resultant) / total


def grid_offset_ms(mono: np.ndarray, rate: int, beats: np.ndarray) -> float:
    marks = np.sort(np.asarray(beats, dtype=np.float64))
    times, strength = onset_envelope(mono, rate)
    return phase_offset(times, strength, marks)[0] * 1000

