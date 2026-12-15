from collections.abc import Callable
from dataclasses import dataclass
from functools import reduce
from typing import Literal

import numpy as np
import pedalboard
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, group_delay, sos2tf, sosfilt

from crate_sort.mix import lanes
from crate_sort.mix.model import OPEN_HIGHPASS, OPEN_LOWPASS, SAMPLE_RATE, Control, Lane

CROSSOVERS = (180.0, 3000.0)
CHUNK = 1 << 18
FILTER_ORDER = 4
MIN_CUTOFF = 15.0
NYQUIST_MARGIN = 100.0
SWEEP_OCTAVES = 1 / 12
FADE_SECONDS = 0.01
WARMUP_SECONDS = 0.25
ECHO_HIGHPASS = 200.0
ECHO_RING_SECONDS = 0.05
LIMITER_BLOCK = 8192
CHANNELS = 2
BUTTERWORTH_DAMPING = (2 * np.cos(np.pi / 8), 2 * np.cos(3 * np.pi / 8))

FilterKind = Literal["highpass", "lowpass"]
State = tuple[np.ndarray, ...]
Bands = tuple[np.ndarray, np.ndarray, np.ndarray]
Write = Callable[[Bands, slice], None]


def highpass_open(cutoff: np.ndarray) -> np.ndarray:
    return cutoff <= OPEN_HIGHPASS


def lowpass_open(cutoff: np.ndarray) -> np.ndarray:
    return cutoff >= OPEN_LOWPASS


OPEN: dict[str, Callable[[np.ndarray], np.ndarray]] = {"highpass": highpass_open, "lowpass": lowpass_open}


@dataclass(frozen=True)
class Crossover:
    low: np.ndarray
    rest: np.ndarray
    phase: np.ndarray
    mid: np.ndarray
    high: np.ndarray

    @property
    def filters(self) -> tuple[np.ndarray, ...]:
        return self.low, self.rest, self.phase, self.mid, self.high


def lr4(cutoff: float, kind: str, rate: int) -> np.ndarray:
    section = butter(2, cutoff, btype=kind, fs=rate, output="sos")
    return np.vstack([section, section])


def allpass(cutoff: float, rate: int) -> np.ndarray:
    poles = butter(2, cutoff, btype="low", fs=rate, output="sos")[0, 3:]
    return np.concatenate([poles[::-1], poles])[None, :]


def crossover(rate: int) -> Crossover:
    low, high = CROSSOVERS
    return Crossover(
        lr4(low, "low", rate), lr4(low, "high", rate), allpass(high, rate), lr4(high, "low", rate), lr4(high, "high", rate)
    )


def lag(frequency: float = 80.0, rate: int = SAMPLE_RATE) -> float:
    network = crossover(rate)
    _, samples = group_delay(sos2tf(np.vstack([network.low, network.phase])), w=[frequency], fs=rate)
    return float(samples[0]) / rate


def silence(sections: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
    return np.zeros((len(sections), *shape[:-1], 2))


def bands(network: Crossover, chunk: np.ndarray, state: State) -> tuple[Bands, State]:
    below, low_state = sosfilt(network.low, chunk, zi=state[0])
    above, rest_state = sosfilt(network.rest, chunk, zi=state[1])
    low, phase_state = sosfilt(network.phase, below, zi=state[2])
    mid, mid_state = sosfilt(network.mid, above, zi=state[3])
    high, high_state = sosfilt(network.high, above, zi=state[4])
    return (low, mid, high), (low_state, rest_state, phase_state, mid_state, high_state)


def crossover_pass(signal: np.ndarray, rate: int, write: Write) -> None:
    network = crossover(rate)

    def step(state: State, start: int) -> State:
        window = slice(start, start + CHUNK)
        parts, following = bands(network, signal[..., window], state)
        write(parts, window)
        return following

    reduce(step, range(0, signal.shape[-1], CHUNK), tuple(silence(sections, signal.shape) for sections in network.filters))


def split(audio: np.ndarray, rate: int = SAMPLE_RATE) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    signal = np.asarray(audio, dtype=np.float32)
    low, mid, high = np.empty_like(signal), np.empty_like(signal), np.empty_like(signal)

    def write(parts: Bands, window: slice) -> None:
        low[..., window], mid[..., window], high[..., window] = parts

    crossover_pass(signal, rate, write)
    return low, mid, high


def isolate(audio: np.ndarray, low: np.ndarray, mid: np.ndarray, high: np.ndarray, rate: int = SAMPLE_RATE) -> np.ndarray:
    signal = np.asarray(audio, dtype=np.float32)
    gains = [np.broadcast_to(np.asarray(gain, dtype=np.float32), signal.shape[-1:]) for gain in (low, mid, high)]
    output = np.empty_like(signal)

    def write(parts: Bands, window: slice) -> None:
        output[..., window] = sum(part * gain[window] for part, gain in zip(parts, gains))

    crossover_pass(signal, rate, write)
    return output


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.concatenate([[0], mask.astype(np.int8), [0]])))
    return [(int(start), int(end)) for start, end in zip(edges[::2], edges[1::2])]


def lowpass_tap(k: np.ndarray, a1: np.ndarray, a2: np.ndarray, a3: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return np.stack([a2, 1 - a3], axis=-1), a3


def highpass_tap(k: np.ndarray, a1: np.ndarray, a2: np.ndarray, a3: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return np.stack([-k * a1 - a2, k * a2 + a3 - 1], axis=-1), 1 - k * a2 - a3


TAPS: dict[str, Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]] = {
    "lowpass": lowpass_tap,
    "highpass": highpass_tap,
}


def butterworth_svf(cutoff: np.ndarray, kind: FilterKind, rate: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    g = np.tan(np.pi * np.asarray(cutoff, dtype=np.float64) / rate)[:, None]
    k = np.array(BUTTERWORTH_DAMPING)[None, :]
    a1 = 1 / (1 + g * (g + k))
    a2 = g * a1
    a3 = g * a2
    feedback = np.stack([np.stack([2 * a1 - 1, -2 * a2], axis=-1), np.stack([2 * a2, 1 - 2 * a3], axis=-1)], axis=-2)
    drive = np.stack([2 * a2, 2 * a3], axis=-1)
    tap, direct = TAPS[kind](k, a1, a2, a3)
    pole1 = -(feedback[..., 0, 0] + feedback[..., 1, 1])
    pole2 = feedback[..., 0, 0] * feedback[..., 1, 1] - feedback[..., 0, 1] * feedback[..., 1, 0]
    tap_feedback = np.einsum("...j,...jk->...k", tap, feedback)
    first = np.einsum("...j,...j->...", tap, drive)
    second = np.einsum("...j,...j->...", tap_feedback, drive)
    sections = np.stack(
        [direct, first + pole1 * direct, second + pole1 * first + pole2 * direct, np.ones_like(direct), pole1, pole2], axis=-1
    )
    into = np.stack([tap, pole1[..., None] * tap + tap_feedback], axis=-2)
    return sections, into, np.linalg.inv(into)


def sweep_blocks(cutoff: np.ndarray, block: int) -> np.ndarray:
    coarse = np.arange(0, cutoff.size, block)
    octaves = np.abs(np.diff(np.log2(cutoff), prepend=np.log2(cutoff[:1])))
    needed = np.clip(np.ceil(block * np.maximum.reduceat(octaves, coarse) / SWEEP_OCTAVES), 1, block).astype(np.int64)
    steps = -(-block // needed)
    counts = -(-block // steps)
    offsets = np.arange(counts.sum()) - np.repeat(np.cumsum(counts) - counts, counts)
    starts = np.repeat(coarse, counts) + offsets * np.repeat(steps, counts)
    return starts[starts < cutoff.size]


def sweep(signal: np.ndarray, cutoff: np.ndarray, kind: FilterKind, rate: int, block: int) -> np.ndarray:
    n = signal.shape[-1]
    clipped = np.clip(cutoff, MIN_CUTOFF, rate / 2 - NYQUIST_MARGIN)
    starts = sweep_blocks(clipped, block)
    cutoffs = np.add.reduceat(clipped, starts) / np.diff(np.append(starts, n))
    changes = np.concatenate([[0], np.flatnonzero(np.diff(cutoffs)) + 1])
    bounds = np.append(starts[changes], n)
    sections, into, back = butterworth_svf(cutoffs[changes], kind, rate)
    output = np.empty_like(signal)

    def step(state: np.ndarray, index: int) -> np.ndarray:
        window = slice(bounds[index], bounds[index + 1])
        filtered, final = sosfilt(sections[index], signal[..., window], zi=np.einsum("sij,s...j->s...i", into[index], state))
        output[..., window] = filtered
        return np.einsum("sij,s...j->s...i", back[index], final)

    reduce(step, range(len(changes)), np.zeros((len(BUTTERWORTH_DAMPING), *signal.shape[:-1], 2)))
    return output


def swept(audio: np.ndarray, cutoff: np.ndarray, kind: FilterKind, rate: int = SAMPLE_RATE, block: int = 512) -> np.ndarray:
    frequencies = np.broadcast_to(np.asarray(cutoff, dtype=np.float64), np.shape(audio)[-1:])
    closed = ~OPEN[kind](frequencies)
    if not closed.any():
        return audio
    signal = np.asarray(audio, dtype=np.float32)
    fade = max(int(FADE_SECONDS * rate), 1)
    weight = smooth(closed.astype(np.float32), fade)
    warmup = int(WARMUP_SECONDS * rate)

    def filtered(start: int, end: int) -> np.ndarray:
        warm = max(start - warmup, 0)
        wet = sweep(signal[..., warm:end], frequencies[warm:end], kind, rate, block)[..., start - warm :]
        dry = signal[..., start:end]
        return dry + weight[start:end] * (wet - dry)

    spans = runs(maximum_filter1d(closed.astype(np.uint8), size=fade) > 0)
    edges = [0, *(edge for span in spans for edge in span), signal.shape[-1]]
    dry = [signal[..., start:end] for start, end in zip(edges[::2], edges[1::2])]
    wet = [filtered(start, end) for start, end in spans]
    return np.concatenate([*(piece for pair in zip(dry, wet) for piece in pair), dry[-1]], axis=-1).astype(np.float32)


def echo(
    send: np.ndarray, delay: int, feedback: float = 0.5, wet: float = 0.6, repeats: int = 12, rate: int = SAMPLE_RATE
) -> np.ndarray:
    if delay < 1:
        raise ValueError(f"echo delay must be at least one sample, got {delay}")
    signal = np.asarray(send, dtype=np.float32)
    n = signal.shape[-1]
    channels = signal.shape[:-1]

    def silent(samples: int) -> np.ndarray:
        return np.zeros((*channels, samples), dtype=np.float32)

    heard = np.flatnonzero(np.any(np.atleast_2d(signal) != 0, axis=0))
    if heard.size == 0:
        return silent(n + repeats * delay)
    start, end = int(heard[0]), min(int(heard[-1]) + 1 + int(ECHO_RING_SECONDS * rate), n)
    highpass = butter(FILTER_ORDER, ECHO_HIGHPASS, btype="highpass", fs=rate, output="sos")
    source = sosfilt(highpass, signal[..., start:end]).astype(np.float32)
    taps = sum(
        np.concatenate(
            [silent(k * delay), np.float32(wet * feedback ** (k - 1)) * source, silent((repeats - k) * delay)], axis=-1
        )
        for k in range(1, repeats + 1)
    )
    return np.concatenate([silent(start), taps, silent(n - end)], axis=-1)


def smooth(envelope: np.ndarray, samples: int = 96) -> np.ndarray:
    return uniform_filter1d(np.asarray(envelope, dtype=np.float32), size=max(samples, 1), axis=-1, mode="nearest")


def envelope(lane: Lane | None, control: Control, beat_positions: np.ndarray) -> np.ndarray:
    positions = np.asarray(beat_positions, dtype=np.float64)
    return np.concatenate(
        [
            lanes.evaluate(lane, control, positions[start : start + CHUNK]).astype(np.float32)
            for start in range(0, max(positions.size, 1), CHUNK)
        ]
    )


class Limiter:
    def __init__(self, ceiling_db: float = -1.0, rate: int = SAMPLE_RATE) -> None:
        self.rate = rate
        self.board = pedalboard.Pedalboard([pedalboard.BrickwallLimiter(ceiling_db=ceiling_db, true_peak=True)])
        self.latency = LIMITER_BLOCK - self(np.zeros((CHANNELS, LIMITER_BLOCK), dtype=np.float32)).shape[-1]
        self.board[0].reset()

    def __call__(self, chunk: np.ndarray) -> np.ndarray:
        return self.board(np.ascontiguousarray(chunk, dtype=np.float32), self.rate, buffer_size=LIMITER_BLOCK, reset=False)

    def flush(self) -> np.ndarray:
        return self(np.zeros((CHANNELS, self.latency), dtype=np.float32))
