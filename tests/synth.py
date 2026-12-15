from dataclasses import dataclass

import numpy as np
from scipy.signal import fftconvolve

from crate_sort.mix.model import BEATS_PER_BAR, SAMPLE_RATE


@dataclass(frozen=True)
class Synth:
    audio: np.ndarray
    rate: int
    bpm: float
    bar_zero: float
    bars: int
    intro: int
    outro: int
    breakdowns: tuple[tuple[int, int], ...]
    wander: float = 0.0
    wander_seconds: float = 60.0
    steps: tuple[tuple[int, int, float], ...] = ()

    @property
    def period(self) -> float:
        return 60.0 / self.bpm

    def drift(self, beat: np.ndarray | float) -> np.ndarray:
        return timing_shift(np.asarray(beat, dtype=np.float64), self.period, self.wander, self.wander_seconds, self.steps)

    def beat_time(self, beat: np.ndarray | float) -> np.ndarray | float:
        return self.bar_zero + np.asarray(beat) * self.period + self.drift(beat)

    def bar_time(self, bar: np.ndarray | float) -> np.ndarray | float:
        return self.beat_time(bar * BEATS_PER_BAR)


def timing_shift(
    beats: np.ndarray, period: float, wander: float, wander_seconds: float, steps: tuple[tuple[int, int, float], ...]
) -> np.ndarray:
    bars = np.floor(beats / BEATS_PER_BAR)
    stepped = sum((shift * ((bars >= start) & (bars < end)) for start, end, shift in steps), np.zeros_like(beats))
    return wander * np.sin(2 * np.pi * beats * period / wander_seconds) + stepped


def kick(rate: int) -> np.ndarray:
    t = np.arange(int(0.3 * rate)) / rate
    frequency = 48.0 + 110.0 * np.exp(-t * 35.0)
    body = np.sin(2 * np.pi * np.cumsum(frequency) / rate) * np.exp(-t * 9.0)
    click = 0.5 * np.diff(np.random.default_rng(7).standard_normal(len(t)), prepend=0.0) * np.exp(-t * 1500.0)
    return body + click


def bass(rate: int, frequency: float = 55.0) -> np.ndarray:
    t = np.arange(int(0.25 * rate)) / rate
    return np.sin(2 * np.pi * frequency * t) * np.minimum(t * 300.0, 1.0) * np.exp(-t * 4.0)


def hat(rate: int, seed: int) -> np.ndarray:
    noise = np.random.default_rng(seed).standard_normal(int(0.04 * rate))
    t = np.arange(len(noise)) / rate
    return 0.25 * np.diff(noise, prepend=0.0) * np.exp(-t * 120.0)


def hits(times: np.ndarray, sound: np.ndarray, n: int, rate: int) -> np.ndarray:
    indices = np.round(np.asarray(times) * rate).astype(int)
    impulses = np.bincount(indices[(indices >= 0) & (indices < n)], minlength=n).astype(np.float64)
    return fftconvolve(impulses, sound)[:n]


def track(
    bpm: float = 124.0,
    bars: int = 64,
    intro: int = 16,
    outro: int = 16,
    breakdowns: tuple[tuple[int, int], ...] = ((32, 40),),
    lead: float = 0.5,
    rate: int = SAMPLE_RATE,
    seed: int = 0,
    tone: float = 220.0,
    wander: float = 0.0,
    wander_seconds: float = 60.0,
    steps: tuple[tuple[int, int, float], ...] = (),
    bass_level: float = 1.0,
) -> Synth:
    period = 60.0 / bpm
    n = int(round((lead + bars * BEATS_PER_BAR * period + 1.0) * rate))
    bar_index = np.arange(bars)
    quiet = np.array([any(start <= bar < end for start, end in breakdowns) for bar in bar_index], dtype=bool)
    groove = (bar_index >= intro) & (bar_index < bars - outro) & ~quiet
    beats = np.arange(bars * BEATS_PER_BAR)
    owner = beats // BEATS_PER_BAR
    times = lead + beats * period + timing_shift(beats.astype(np.float64), period, wander, wander_seconds, steps)
    t = np.arange(n) / rate
    arranged = (t >= lead + intro * BEATS_PER_BAR * period) & (t < lead + (bars - outro) * BEATS_PER_BAR * period)
    pad = 0.05 * arranged * sum(np.sin(2 * np.pi * frequency * t) for frequency in (tone, tone * 1.26, tone * 1.5))
    signal = (
        0.9 * hits(times[~quiet[owner]], kick(rate), n, rate)
        + bass_level * hits(times[groove[owner]] + period / 2, bass(rate), n, rate)
        + hits(times + period / 2, hat(rate, seed), n, rate)
        + pad
    )
    scaled = signal * (0.8 / float(np.max(np.abs(signal))))
    return Synth(
        np.stack([scaled, scaled]).astype(np.float32),
        rate,
        bpm,
        lead,
        bars,
        intro,
        outro,
        breakdowns,
        wander,
        wander_seconds,
        steps,
    )
