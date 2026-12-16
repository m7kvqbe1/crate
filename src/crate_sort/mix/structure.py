from dataclasses import replace

import numpy as np
from pyloudnorm.iirfilter import IIRfilter
from scipy.signal import butter, find_peaks, resample_poly, sosfilt

from crate_sort.mix import audio, harmony
from crate_sort.mix.model import (
    BASSLINE_DB,
    BEATS_PER_BAR,
    BREAKDOWN_DB,
    FULL_DB,
    KICK_GAP_DB,
    PHRASE_BARS,
    QA_RATE,
    Grid,
    Section,
    Structure,
)

BANDS: dict[str, tuple[str, float | tuple[float, float]]] = {
    "low": ("lowpass", 150.0),
    "mid": ("bandpass", (150.0, 2500.0)),
    "high": ("highpass", 2500.0),
}
BASSLINE_BAND = (30.0, 150.0)
OFF_BEAT = (0.4, 0.95)
ON_BEAT = (0.0, 0.22)
ORDER = 4
ATTACK_GUARD = 0.025
POWER_FLOOR = 1e-12
LOUDNESS_OFFSET = -0.691
MAIN_PERCENTILE = 75
QUIET_DB = -12.0
STRIP_DB = -6.0
NOVELTY_FLOOR_DB = -30.0
NOVELTY_DB = 4.0
NOVELTY_PEAKS = 12
WINDOW_BARS = 8
HELD_BARS = 6
BREAKDOWN_BARS = 4
BREAK_BARS = 2
PICKUP_DB = 1.5
PICKUP_BARS = 4
RIFF_DB = 6.0


def bar_count(duration: float, grid: Grid) -> int:
    return max(int(np.floor((duration - grid.bar_zero) / grid.bar_seconds + 1e-9)), 0)


def bar_edges(grid: Grid, bars: int, rate: int, samples: int) -> np.ndarray:
    times = grid.bar_zero + np.arange(bars + 1) * grid.bar_seconds
    return np.clip(np.round(times * rate).astype(np.int64), 0, samples)


def bar_power(signal: np.ndarray, edges: np.ndarray, guard: int = 0) -> np.ndarray:
    stops = np.maximum(edges[1:] - guard, edges[:-1] + 1)
    segments = (np.asarray(signal[start:stop], dtype=np.float64) for start, stop in zip(edges[:-1], stops))
    return np.array([np.dot(segment, segment) / max(len(segment), 1) for segment in segments], dtype=np.float64)


def decibels(power: np.ndarray) -> np.ndarray:
    return 10 * np.log10(np.maximum(power, POWER_FLOOR))


def beat_portion_powers(signal: np.ndarray, rate: int, grid: Grid, bars: int, portion: tuple[float, float]) -> np.ndarray:
    beat = grid.bar_seconds / BEATS_PER_BAR
    starts = grid.bar_zero + np.arange(bars * BEATS_PER_BAR) * beat
    totals = np.concatenate([[0.0], np.cumsum(np.asarray(signal, dtype=np.float64) ** 2)])
    first, last = (np.clip(np.round((starts + share * beat) * rate).astype(np.int64), 0, len(signal)) for share in portion)
    power = (totals[last] - totals[first]) / np.maximum(last - first, 1)
    return power.reshape(bars, BEATS_PER_BAR)


def band_levels(stereo: np.ndarray, rate: int, grid: Grid, bars: int) -> dict[str, np.ndarray]:
    mono = audio.mono(np.atleast_2d(stereo))
    edges = bar_edges(grid, bars, rate, len(mono))
    guard = int(round(ATTACK_GUARD * rate))
    filters = {name: butter(ORDER, cutoff, btype=kind, fs=rate, output="sos") for name, (kind, cutoff) in BANDS.items()}
    bassline = sosfilt(butter(ORDER, BASSLINE_BAND, btype="bandpass", fs=rate, output="sos"), mono)
    off_beat = beat_portion_powers(bassline, rate, grid, bars, OFF_BEAT)
    return {name: decibels(bar_power(sosfilt(sos, mono), edges, guard)) for name, sos in filters.items()} | {
        "full": decibels(bar_power(mono, edges, guard)),
        "bassline": decibels(off_beat.mean(axis=1)),
        "typical_bassline": decibels(np.sort(off_beat, axis=1)[:, 1]),
        "on_beat": decibels(beat_portion_powers(bassline, rate, grid, bars, ON_BEAT).mean(axis=1)),
    }


def k_weighting(rate: int) -> np.ndarray:
    stages = (IIRfilter(4.0, 1 / np.sqrt(2), 1500.0, rate, "high_shelf"), IIRfilter(0.0, 0.5, 38.0, rate, "high_pass"))
    return np.array([np.concatenate([stage.b, stage.a]) for stage in stages])


def loudness_per_bar(stereo: np.ndarray, rate: int, grid: Grid, bars: int) -> np.ndarray:
    channels = np.atleast_2d(stereo)
    edges = bar_edges(grid, bars, rate, channels.shape[-1])
    weighting = k_weighting(rate)
    power = np.sum([bar_power(sosfilt(weighting, channel), edges) for channel in channels], axis=0)
    return LOUDNESS_OFFSET + decibels(power)


def audible(full: np.ndarray) -> np.ndarray:
    levels = np.asarray(full, dtype=np.float64)
    return levels > np.percentile(levels, MAIN_PERCENTILE) + QUIET_DB if len(levels) else np.zeros(0, dtype=bool)


def main_levels(levels: dict[str, np.ndarray], heard: np.ndarray) -> dict[str, float]:
    return {name: float(np.percentile(levels[name][heard], MAIN_PERCENTILE)) for name in BANDS}


def neighbours(levels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    padded = np.concatenate([levels[:1], levels, levels[-1:]])
    return padded[:-2], padded[2:]


def filled(levels: np.ndarray) -> np.ndarray:
    return np.maximum(levels, np.minimum(*neighbours(levels)))


def despiked(levels: np.ndarray, typical: np.ndarray) -> np.ndarray:
    riff = typical > np.maximum(*neighbours(typical)) + RIFF_DB
    return np.where(riff, levels, np.minimum(levels, np.maximum(*neighbours(levels))))


def without_pickups(levels: np.ndarray, typical: np.ndarray, offset: int) -> np.ndarray:
    bars = np.arange(len(levels))
    ahead = np.array([np.median(typical[bar + 1 : bar + 1 + PICKUP_BARS]) if bar + 1 < len(typical) else -np.inf for bar in bars])
    pickup = ((bars + 1 - offset) % PHRASE_BARS == 0) & (typical < ahead - PICKUP_DB)
    return np.where(pickup, np.minimum(levels, np.concatenate([levels[:1], levels[:-1]])), levels)


def held(mask: np.ndarray) -> np.ndarray:
    counts = np.convolve(mask.astype(int), np.ones(WINDOW_BARS, dtype=int))[WINDOW_BARS - 1 :]
    return mask & (counts >= HELD_BARS)


def held_span(mask: np.ndarray) -> tuple[int, int]:
    starts = np.flatnonzero(held(mask))
    ends = np.flatnonzero(held(mask[::-1]))
    return (int(starts[0]) if len(starts) else 0), (len(mask) - int(ends[0]) if len(ends) else len(mask))


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.concatenate([[0], mask.astype(int), [0]])))
    return list(zip(edges[::2].tolist(), edges[1::2].tolist()))


def closed(mask: np.ndarray) -> np.ndarray:
    gaps = [start for start, end in runs(~mask) if end - start == 1 and 0 < start and end < len(mask)]
    return mask | np.isin(np.arange(len(mask)), gaps)


def sections(low: np.ndarray, intro_end: int, outro_start: int) -> tuple[Section, ...]:
    index = np.arange(len(low))
    inside = (index >= intro_end) & (index < outro_start)
    deep = closed(inside & (low < BREAKDOWN_DB)) & inside
    shallow = closed(inside & (low < FULL_DB) & ~deep) & inside & ~deep
    breakdowns = [
        Section(start, end, "breakdown" if end - start >= BREAKDOWN_BARS else "break")
        for start, end in runs(deep)
        if end - start >= BREAK_BARS
    ]
    drops = [Section(start, end, "bass_drop") for start, end in runs(shallow) if end - start >= BREAKDOWN_BARS]
    return tuple(sorted(breakdowns + drops, key=lambda section: section.start))


def novelty(levels: np.ndarray) -> np.ndarray:
    pairs = (levels[:-1] + levels[1:]) / 2
    change = np.abs(pairs[2:] - pairs[:-2]).sum(axis=1)
    return np.concatenate([np.zeros(2), change, np.zeros(1)]) if len(levels) >= 3 else np.zeros(len(levels))


def phrase_offset(levels: dict[str, np.ndarray], main: dict[str, float], heard: np.ndarray) -> int:
    floored = np.stack([np.maximum(levels[name], main[name] + NOVELTY_FLOOR_DB) for name in BANDS], axis=1)
    strength = np.where(heard, novelty(floored), 0.0)
    peaks, _ = find_peaks(strength, height=NOVELTY_DB, distance=2)
    tallest = peaks[np.argsort(-strength[peaks], kind="stable")[:NOVELTY_PEAKS]]
    return int(np.argmax(np.bincount(tallest % PHRASE_BARS, weights=strength[tallest], minlength=PHRASE_BARS)))


def describe(levels: dict[str, np.ndarray], loudness: np.ndarray, vocal: np.ndarray) -> Structure:
    arrays = {name: np.asarray(values, dtype=np.float64) for name, values in levels.items()}
    bars = len(arrays["low"])
    if len(loudness) != bars or len(vocal) != bars:
        raise ValueError(f"expected {bars} bars of loudness and vocal, got {len(loudness)} and {len(vocal)}")
    if bars == 0:
        return Structure(0, 0, 0, 0, 0, 0, (), (), (), (), (), ())
    heard = audible(arrays["full"])
    main = main_levels(arrays, heard)
    offset = phrase_offset(arrays, main, heard)
    relative = {name: filled(arrays[name]) - main[name] for name in BANDS}
    typical = arrays["typical_bassline"]
    steady = filled(without_pickups(despiked(arrays["bassline"], typical), typical, offset))
    bassline = steady - float(np.percentile(arrays["bassline"][heard], MAIN_PERCENTILE))
    kick_gap = filled(arrays["on_beat"]) - steady
    full = (relative["low"] >= FULL_DB) & ((bassline >= BASSLINE_DB) | (kick_gap <= KICK_GAP_DB))
    intro_end, outro_start = held_span(full)
    arrangement_start, arrangement_end = held_span(full & (relative["mid"] >= STRIP_DB) & (relative["high"] >= STRIP_DB))
    return Structure(
        bars=bars,
        intro_end=intro_end,
        arrangement_start=arrangement_start,
        arrangement_end=arrangement_end,
        outro_start=outro_start,
        phrase_offset=offset,
        sections=sections(relative["low"], intro_end, outro_start),
        low=tuple(relative["low"].tolist()),
        mid=tuple(relative["mid"].tolist()),
        high=tuple(relative["high"].tolist()),
        loudness=tuple(np.asarray(loudness, dtype=np.float64).tolist()),
        vocal=tuple(np.asarray(vocal, dtype=np.float64).tolist()),
        bassline=tuple(bassline.tolist()),
        kick_gap=tuple(kick_gap.tolist()),
    )


def as_rows(values: np.ndarray) -> tuple[tuple[float, ...], ...]:
    return tuple(tuple(row) for row in values.tolist())


def bar_chroma(stereo: np.ndarray, rate: int, grid: Grid, bars: int) -> tuple[tuple[tuple[float, ...], ...], tuple[tuple[float, ...], ...]]:
    if bars == 0:
        return (), ()
    mono = resample_poly(audio.mono(np.atleast_2d(stereo)), QA_RATE, rate)
    edges = bar_edges(grid, bars, QA_RATE, len(mono)) / QA_RATE
    found = harmony.registers(mono, QA_RATE, edges)
    return as_rows(found.sum(axis=1)), as_rows(found[:, 0])


def with_chroma(shape: Structure, stereo: np.ndarray, rate: int, grid: Grid) -> Structure:
    chroma, bass = bar_chroma(stereo, rate, grid, shape.bars)
    return replace(shape, chroma=chroma, bass_chroma=bass)


def measure(stereo: np.ndarray, rate: int, grid: Grid, vocal: np.ndarray) -> Structure:
    bars = bar_count(np.atleast_2d(stereo).shape[-1] / rate, grid)
    shape = describe(band_levels(stereo, rate, grid, bars), loudness_per_bar(stereo, rate, grid, bars), vocal)
    return with_chroma(shape, stereo, rate, grid)
