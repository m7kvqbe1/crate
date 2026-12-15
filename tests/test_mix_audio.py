from pathlib import Path

import numpy as np
import pyloudnorm
import pytest
import synth

from crate_sort.mix import audio
from crate_sort.mix.model import SAMPLE_RATE


def sine(seconds: float, amplitude: float = 0.1, frequency: float = 1000.0) -> np.ndarray:
    return (amplitude * np.sin(2 * np.pi * frequency * np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE)).astype(np.float32)


def noise(seconds: float, level: float = 0.05, seed: int = 0) -> np.ndarray:
    return (np.random.default_rng(seed).standard_normal((2, int(seconds * SAMPLE_RATE))) * level).astype(np.float32)


def window_loudness(signal: np.ndarray, window: float, hop: float) -> np.ndarray:
    meter = pyloudnorm.Meter(SAMPLE_RATE, block_size=window)
    length, step = round(window * SAMPLE_RATE), round(hop * SAMPLE_RATE)
    starts = range(0, signal.shape[-1] - length + 1, step)
    return np.array([meter.integrated_loudness(signal[:, start : start + length].T.astype(np.float64)) for start in starts])


def offset(original: np.ndarray, decoded: np.ndarray, search: int = 2000) -> int:
    reference = original[0, SAMPLE_RATE : 5 * SAMPLE_RATE].astype(np.float64)
    candidate = decoded[0, SAMPLE_RATE - search : 5 * SAMPLE_RATE + search].astype(np.float64)
    return int(np.argmax(np.correlate(candidate, reference, mode="valid"))) - search


@pytest.mark.parametrize("size", [None, 100000, 4097])
def test_mp3_round_trips_at_the_same_length_and_position(tmp_path: Path, size: int | None) -> None:
    made = synth.track(bars=4, intro=1, outro=1, breakdowns=()).audio
    path = tmp_path / "mix.mp3"
    step = size or made.shape[-1]
    audio.write_mp3(path, (made[:, start : start + step] for start in range(0, made.shape[-1], step)))
    decoded = audio.decode(str(path))
    assert decoded.shape[0] == 2
    assert abs(decoded.shape[-1] - made.shape[-1]) <= 0.1 * SAMPLE_RATE
    assert abs(offset(made, decoded)) <= SAMPLE_RATE // 1000
    assert audio.integrated_lufs(decoded) == pytest.approx(audio.integrated_lufs(made), abs=0.2)


def test_mp3_is_written_at_320_kbps(tmp_path: Path) -> None:
    signal = noise(10.0)
    path = tmp_path / "noise.mp3"
    audio.write_mp3(path, [signal])
    assert path.stat().st_size * 8 / 10.0 == pytest.approx(320_000, rel=0.03)


@pytest.mark.parametrize(("seconds", "window", "hop"), [(12.0, 3.0, 0.25), (12.0, 3.0, 0.1), (10.0, 0.4, 0.1), (7.0, 3.0, 1.0)])
def test_short_term_matches_pyloudnorm_on_every_window(seconds: float, window: float, hop: float) -> None:
    signal = noise(seconds)
    centres, loudness = audio.short_term(signal, SAMPLE_RATE, window, hop)
    expected = window_loudness(signal, window, hop)
    assert len(loudness) == len(expected) == len(centres)
    assert np.max(np.abs(loudness - expected)) < 0.001
    assert centres[0] == pytest.approx(window / 2)
    assert np.diff(centres) == pytest.approx(np.full(len(centres) - 1, hop))


def test_short_term_reads_a_steady_tone_flat() -> None:
    tone = sine(20.0)
    _, loudness = audio.short_term(tone, SAMPLE_RATE)
    assert np.ptp(loudness) < 0.001
    assert loudness[0] == pytest.approx(pyloudnorm.Meter(SAMPLE_RATE).integrated_loudness(tone.astype(np.float64)), abs=0.001)


def test_short_term_sums_channel_power() -> None:
    tone = sine(6.0)
    _, mono = audio.short_term(tone, SAMPLE_RATE)
    _, stereo = audio.short_term(np.stack([tone, tone]), SAMPLE_RATE)
    assert stereo - mono == pytest.approx(np.full(len(mono), 10 * np.log10(2)), abs=1e-4)


def test_short_term_follows_a_level_change_across_chunks() -> None:
    quiet, loud = noise(8.0, 0.01, seed=1), noise(8.0, 0.1, seed=2)
    centres, loudness = audio.short_term(np.concatenate([quiet, loud], axis=1), SAMPLE_RATE)
    before, after = loudness[centres + 1.5 <= 8.0], loudness[centres - 1.5 >= 8.0]
    assert np.ptp(before) < 0.5 and np.ptp(after) < 0.5
    assert np.median(after) - np.median(before) == pytest.approx(20.0, abs=0.3)


@pytest.mark.parametrize(
    ("signal", "expected"), [(np.zeros((2, 5 * SAMPLE_RATE), dtype=np.float32), 9), (np.zeros(SAMPLE_RATE, dtype=np.float32), 0)]
)
def test_short_term_floors_silence_and_skips_short_input(signal: np.ndarray, expected: int) -> None:
    centres, loudness = audio.short_term(signal, SAMPLE_RATE)
    assert len(centres) == len(loudness) == expected
    assert np.all(loudness == audio.SILENCE_LUFS)


@pytest.mark.parametrize("frequency", [60.013, 9001.37, 17003.11])
def test_measures_true_peak_in_blocks_without_edge_overshoot(frequency: float) -> None:
    t = np.arange(65 * SAMPLE_RATE) / SAMPLE_RATE
    tone = (0.5 * np.sin(2 * np.pi * frequency * t) * np.minimum(1.0, np.minimum(t, t[-1] - t) / 0.5)).astype(np.float32)
    stereo = np.stack([tone, 0.8 * tone])
    assert audio.true_peak_db(stereo) == pytest.approx(audio.oversampled_peak_db(stereo), abs=0.01)
