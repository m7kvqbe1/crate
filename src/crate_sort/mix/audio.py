import subprocess
from collections.abc import Iterable, Iterator
from functools import partial, reduce
from pathlib import Path
from typing import IO, cast

import numpy as np
from pedalboard.io import AudioFile
from pyloudnorm.iirfilter import IIRfilter
from scipy.signal import resample_poly, sosfilt

from crate_sort.mix.model import SAMPLE_RATE

MAX_SECONDS = 20 * 60
STREAM_SECONDS = 10
FRAME_BYTES = 2 * np.dtype(np.float32).itemsize
SILENCE_LUFS = -70.0
MP3_KBPS = 320
LOUDNESS_CHUNK = 1 << 18
LOUDNESS_OFFSET = -0.691
GATE_SECONDS = 0.4
GATE_OVERLAP = 0.75
ABSOLUTE_GATE = -70.0
RELATIVE_GATE = -10.0
K_WEIGHTING = ((4.0, 1 / np.sqrt(2), 1500.0, "high_shelf"), (0.0, 0.5, 38.0, "high_pass"))
PEAK_BLOCK = 30 * SAMPLE_RATE
PEAK_MARGIN = 2048
PEAK_FLAT = 64
PEAK_RAMP = np.concatenate([np.sin(np.linspace(0.0, np.pi / 2, PEAK_MARGIN - PEAK_FLAT)) ** 2, np.ones(PEAK_FLAT)]).astype(
    np.float32
)

Carried = tuple[np.ndarray, float, tuple[np.ndarray, ...]]


def decode(path: str, rate: int = SAMPLE_RATE) -> np.ndarray:
    output = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "2", "-ar", str(rate), "-t", str(MAX_SECONDS), "-f", "f32le", "-"],
        check=True,
        capture_output=True,
        timeout=300,
    ).stdout
    return np.ascontiguousarray(np.frombuffer(output, dtype=np.float32).reshape(-1, 2).T)


def stream(path: str, rate: int = SAMPLE_RATE, seconds: int = STREAM_SECONDS) -> Iterator[np.ndarray]:
    command = ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "2", "-ar", str(rate), "-f", "f32le", "-"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        blocks = iter(partial(cast(IO[bytes], process.stdout).read, seconds * rate * FRAME_BYTES), b"")
        yield from (np.frombuffer(block, dtype=np.float32).reshape(-1, 2).T for block in blocks)
    if process.returncode:
        raise subprocess.CalledProcessError(process.returncode, command)


def mono(stereo: np.ndarray) -> np.ndarray:
    return np.ascontiguousarray(stereo.mean(axis=0), dtype=np.float32)


def gating_blocks(samples: int, rate: int) -> tuple[np.ndarray, np.ndarray]:
    step = 1.0 - GATE_OVERLAP
    count = int(np.round((samples / rate - GATE_SECONDS) / (GATE_SECONDS * step))) + 1
    index = np.arange(max(count, 0), dtype=np.float64)
    lower = (GATE_SECONDS * (index * step) * rate).astype(np.int64)
    upper = (GATE_SECONDS * (index * step + 1) * rate).astype(np.int64)
    return np.minimum(lower, samples), np.minimum(upper, samples)


def block_power(signal: np.ndarray, rate: int) -> np.ndarray:
    lower, upper = gating_blocks(signal.shape[-1], rate)
    edges = np.union1d(lower, upper)
    totals = cumulative_power(signal, rate, edges)
    return (totals[np.searchsorted(edges, upper)] - totals[np.searchsorted(edges, lower)]) / (GATE_SECONDS * rate)


def integrated_lufs(stereo: np.ndarray, rate: int = SAMPLE_RATE) -> float:
    signal = np.atleast_2d(stereo)
    if signal.shape[-1] < GATE_SECONDS * rate:
        return SILENCE_LUFS
    power = block_power(signal, rate)
    audible = power[power >= 10 ** ((ABSOLUTE_GATE - LOUDNESS_OFFSET) / 10)]
    if not audible.size:
        return SILENCE_LUFS
    kept = audible[audible > np.mean(audible) * 10 ** (RELATIVE_GATE / 10)]
    return float(LOUDNESS_OFFSET + 10 * np.log10(np.mean(kept)))


def oversampled_peak_db(signal: np.ndarray, oversample: int = 4) -> float:
    upsampled = resample_poly(np.asarray(signal, dtype=np.float64), oversample, 1, axis=-1)
    return float(20 * np.log10(max(float(np.max(np.abs(upsampled), initial=0.0)), 1e-12)))


def block_peak_db(signal: np.ndarray, start: int, oversample: int) -> float:
    samples = signal.shape[-1]
    end = min(start + PEAK_BLOCK, samples)
    low, high = max(start - PEAK_MARGIN, 0), min(end + PEAK_MARGIN, samples)
    window = np.concatenate(
        [
            PEAK_RAMP if start > 0 else np.ones(0, dtype=np.float32),
            np.ones(end - start, dtype=np.float32),
            PEAK_RAMP[::-1] if high < samples else np.ones(high - end, dtype=np.float32),
        ]
    )
    return oversampled_peak_db(signal[..., low:high] * window, oversample)


def true_peak_db(signal: np.ndarray, oversample: int = 4) -> float:
    return max(block_peak_db(signal, start, oversample) for start in range(0, max(signal.shape[-1], 1), PEAK_BLOCK))


def write_mp3(path: Path, chunks: Iterable[np.ndarray], rate: int = SAMPLE_RATE) -> None:
    with AudioFile(str(path), "w", rate, 2, quality=MP3_KBPS) as file:
        for chunk in chunks:
            file.write(np.ascontiguousarray(chunk, dtype=np.float32))


def k_weighting(rate: int) -> np.ndarray:
    stages = [IIRfilter(gain, quality, frequency, rate, kind) for gain, quality, frequency, kind in K_WEIGHTING]
    return np.array([np.concatenate([stage.passband_gain * stage.b, stage.a]) / stage.a[0] for stage in stages])


def cumulative_power(signal: np.ndarray, rate: int, edges: np.ndarray) -> np.ndarray:
    sections = k_weighting(rate)

    def step(carried: Carried, start: int) -> Carried:
        state, total, found = carried
        weighted, following = sosfilt(sections, signal[..., start : start + LOUDNESS_CHUNK], zi=state)
        running = total + np.cumsum(np.square(weighted).sum(axis=0))
        inside = edges[(edges > start) & (edges <= start + running.size)]
        return following, float(running[-1]), (*found, running[inside - start - 1])

    initial: Carried = (np.zeros((len(sections), signal.shape[0], 2)), 0.0, ())
    _, _, found = reduce(step, range(0, signal.shape[-1], LOUDNESS_CHUNK), initial)
    return np.concatenate([np.zeros(np.count_nonzero(edges == 0)), *found])


def short_term(mono_or_stereo: np.ndarray, rate: int, window: float = 3.0, hop: float = 0.25) -> tuple[np.ndarray, np.ndarray]:
    signal = np.atleast_2d(np.asarray(mono_or_stereo, dtype=np.float32))
    length, step = max(round(window * rate), 1), max(round(hop * rate), 1)
    starts = np.arange(0, signal.shape[-1] - length + 1, step)
    edges = np.union1d(starts, starts + length)
    totals = cumulative_power(signal, rate, edges)
    power = (totals[np.searchsorted(edges, starts + length)] - totals[np.searchsorted(edges, starts)]) / length
    loudness = LOUDNESS_OFFSET + 10 * np.log10(np.maximum(power, 1e-20))
    return (starts + length / 2) / rate, np.maximum(loudness, SILENCE_LUFS)
