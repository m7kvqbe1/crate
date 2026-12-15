# Waveform rules follow baken (https://github.com/M-Igashi/baken), MIT License, Copyright (c) 2025 Jesse Pinkman (JPHFA).
import math
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import chain
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from crate_sort.device.model import Waveforms
from crate_sort.mix import audio

COLUMNS_PER_SECOND = 150
FULL_SCALE = 1.0
LOWPASS_HZ = 150.0
LOWPASS_ORDER = 2
DETAIL_SCALE = 31.5
DETAIL_TOP = 31
WHITE_STEPS = 8
WHITEST = 7
PREVIEW_COLUMNS = 400
PREVIEW_SCALE = 24
PREVIEW_FLOOR = 2
PREVIEW_WHITEST = 5
TINY_COLUMNS = 100
TINY_SCALE = 15
TINY_FLOOR = 1
HEIGHT_BITS = 5


@dataclass(frozen=True)
class Columns:
    peak: np.ndarray
    low: np.ndarray
    power: np.ndarray
    samples: np.ndarray

    def arrays(self) -> tuple[np.ndarray, ...]:
        return self.peak, self.low, self.power, self.samples


def edges(first: int, last: int, rate: int) -> np.ndarray:
    return np.floor(np.arange(first, last + 1) * rate / COLUMNS_PER_SECOND + 0.5).astype(np.int64)


def column_count(samples: int, rate: int) -> int:
    return max(1, math.ceil(samples * COLUMNS_PER_SECOND / rate))


def gathered(values: np.ndarray, bounds: np.ndarray, reducer: np.ufunc) -> np.ndarray:
    sizes = np.diff(bounds)
    result = np.zeros(len(sizes))
    filled = sizes > 0
    if filled.any():
        result[filled] = reducer.reduceat(values[: bounds[-1]], bounds[:-1][filled])
    return result


def reduced(signal: np.ndarray, low: np.ndarray, bounds: np.ndarray) -> Columns:
    return Columns(
        gathered(np.abs(signal), bounds, np.maximum),
        gathered(np.abs(low), bounds, np.maximum),
        gathered(np.square(signal), bounds, np.add),
        np.diff(bounds),
    )


def joined(parts: list[Columns]) -> Columns:
    return Columns(*(np.concatenate(values) for values in zip(*(part.arrays() for part in parts))))


def closing(first: int, end: int, rate: int) -> np.ndarray:
    bounds = edges(first, math.floor((end + 1) * COLUMNS_PER_SECOND / rate) + 1, rate)
    return bounds[bounds <= end]


def measure(blocks: Iterable[np.ndarray], rate: int) -> Columns:
    sections = butter(LOWPASS_ORDER, LOWPASS_HZ, fs=rate, output="sos")
    state = np.zeros((len(sections), 2))
    held, held_low, start, done = np.zeros(0), np.zeros(0), 0, 0
    parts: list[Columns] = []
    for block in filter(len, blocks):
        filtered, state = sosfilt(sections, block, zi=state)
        held, held_low = np.concatenate([held, block]), np.concatenate([held_low, filtered])
        bounds = closing(done, start + len(held), rate) - start
        parts.append(reduced(held, held_low, bounds))
        held, held_low, start, done = held[bounds[-1] :], held_low[bounds[-1] :], start + int(bounds[-1]), done + len(bounds) - 1
    total = start + len(held)
    tail = np.minimum(edges(done, column_count(total, rate), rate), total) - start
    return joined([*parts, reduced(held, held_low, tail)])


def detail_heights(columns: Columns) -> np.ndarray:
    top = float(columns.peak.max(initial=0.0))
    if top <= 0:
        return np.zeros(len(columns.peak), dtype=np.int64)
    return np.minimum(np.floor(DETAIL_SCALE * np.square(columns.peak / top)), DETAIL_TOP).astype(np.int64)


def detail_whiteness(columns: Columns) -> np.ndarray:
    share = np.divide(columns.low, columns.peak, out=np.zeros_like(columns.peak), where=columns.peak > 0)
    darkness = np.minimum(np.floor(WHITE_STEPS * np.clip(share, 0.0, 1.0)), WHITEST).astype(np.int64)
    return np.where(columns.peak > 0, WHITEST - darkness, WHITEST)


def packed(whiteness: np.ndarray, heights: np.ndarray) -> bytes:
    return (np.left_shift(whiteness, HEIGHT_BITS) | heights).astype(np.uint8).tobytes()


def groups(count: int, parts: int) -> tuple[np.ndarray, np.ndarray]:
    index = np.arange(parts)
    starts = np.minimum(index * count // parts, count - 1)
    return starts, np.clip((index + 1) * count // parts, starts + 1, count)


def group_sums(values: np.ndarray, parts: int) -> np.ndarray:
    starts, ends = groups(len(values), parts)
    running = np.concatenate([[0.0], np.cumsum(values, dtype=np.float64)])
    return running[ends] - running[starts]


def ratio(top: np.ndarray, bottom: np.ndarray, otherwise: float) -> np.ndarray:
    return np.divide(top, bottom, out=np.full(len(top), otherwise), where=bottom > 0)


def group_rms(columns: Columns, parts: int) -> np.ndarray:
    return np.sqrt(ratio(group_sums(columns.power, parts), group_sums(columns.samples, parts), 0.0))


def preview_shades(whiteness: np.ndarray, heights: np.ndarray) -> np.ndarray:
    weights = group_sums(heights, PREVIEW_COLUMNS)
    shade = ratio(group_sums(whiteness * heights, PREVIEW_COLUMNS), weights, float(WHITEST))
    return np.floor(shade * PREVIEW_WHITEST / WHITEST + 0.5).astype(np.int64)


def scaled(values: np.ndarray) -> np.ndarray:
    top = float(values.max(initial=0.0))
    return values / top if top > 0 else np.zeros_like(values)


def preview(columns: Columns, whiteness: np.ndarray, heights: np.ndarray) -> bytes:
    levels = np.floor(PREVIEW_SCALE * scaled(group_rms(columns, PREVIEW_COLUMNS)) + 0.5).astype(np.int64)
    floor = levels < PREVIEW_FLOOR
    return packed(np.where(floor, PREVIEW_WHITEST, preview_shades(whiteness, heights)), np.where(floor, PREVIEW_FLOOR, levels))


def tiny(columns: Columns) -> bytes:
    heights = np.floor(TINY_SCALE * np.sqrt(scaled(group_rms(columns, TINY_COLUMNS))) + 0.5).astype(np.int64)
    return np.clip(heights, TINY_FLOOR, TINY_SCALE).astype(np.uint8).tobytes()


def waveforms(columns: Columns) -> Waveforms:
    whiteness, heights = detail_whiteness(columns), detail_heights(columns)
    return Waveforms(preview(columns, whiteness, heights), tiny(columns), packed(whiteness, heights))


def fitted(columns: Columns, count: int) -> Columns:
    missing = max(count - len(columns.peak), 0)
    return Columns(*(np.concatenate([values[:count], np.zeros(missing, dtype=values.dtype)]) for values in columns.arrays()))


def mono(blocks: Iterable[np.ndarray]) -> Iterator[np.ndarray]:
    return (np.clip(block, -FULL_SCALE, FULL_SCALE, dtype=np.float64).mean(axis=0) for block in blocks)


def analyse(path: Path, rate: int, lead: int = 0, length: int | None = None) -> Waveforms:
    columns = measure(chain([np.zeros(lead)], mono(audio.stream(str(path), rate))), rate)
    return waveforms(columns if length is None else fitted(columns, column_count(length, rate)))
