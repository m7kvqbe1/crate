import math

import numpy as np
import pytest
import synth
from scipy.signal import butter, hilbert, sosfiltfilt

from crate_sort.mix import stretch
from crate_sort.mix.model import SAMPLE_RATE

BARS = 16
ONSET_SHARE = 0.5


def kicks(bars: int = BARS, bpm: float = 124.0) -> synth.Synth:
    return synth.track(bpm=bpm, bars=bars, intro=bars, outro=0, breakdowns=())


def onsets(audio: np.ndarray, expected: np.ndarray, rate: int = SAMPLE_RATE, half_window: float = 0.05) -> np.ndarray:
    mono = np.atleast_2d(audio).mean(axis=0).astype(np.float64)
    envelope = np.abs(hilbert(sosfiltfilt(butter(4, 150.0, "low", fs=rate, output="sos"), mono)))
    width = int(half_window * rate)
    starts = np.round(np.asarray(expected) * rate).astype(int) - width
    columns = np.arange(2 * width)
    rows = envelope[np.clip(starts[:, None] + columns[None, :], 0, len(envelope) - 1)]
    picked = np.arange(len(rows))
    peak = np.argmax(rows, axis=1)
    trough = np.argmin(np.where(columns[None, :] <= peak[:, None], rows, np.inf), axis=1)
    level = rows[picked, trough] + ONSET_SHARE * (rows[picked, peak] - rows[picked, trough])
    first = np.argmax((rows >= level[:, None]) & (columns[None, :] >= trough[:, None]), axis=1)
    before, after = rows[picked, np.maximum(first - 1, 0)], rows[picked, first]
    share = np.clip((level - before) / np.maximum(after - before, 1e-12), 0.0, 1.0)
    return (starts + first - 1 + share) / rate


def prediction_errors_ms(made: synth.Synth, factor: float | np.ndarray, semitones: float, high_quality: bool) -> np.ndarray:
    beats = np.array([made.beat_time(beat) for beat in range(made.bars * 4)])
    measured = onsets(made.audio, beats)
    output, predict = stretch.stretch(made.audio, factor, semitones=semitones, high_quality=high_quality)
    expected = predict(measured * made.rate) / made.rate
    inside = expected < output.shape[-1] / made.rate - 0.06
    return (onsets(output, expected[inside]) - expected[inside]) * 1000


def staircase(made: synth.Synth, start: float, end: float) -> np.ndarray:
    beats = np.round(np.array([made.beat_time(beat) for beat in range(made.bars * 4)]) * made.rate).astype(np.int64)
    return stretch.beat_staircase(made.audio.shape[-1], beats, np.linspace(start, end, len(beats)))


def nudged(made: synth.Synth, factor: float, nudge: float) -> np.ndarray:
    beats = np.round(np.array([made.beat_time(beat) for beat in range(made.bars * 4)]) * made.rate).astype(np.int64)
    factors = np.where(np.arange(len(beats)) == len(beats) // 2, factor * nudge, factor)
    return stretch.beat_staircase(made.audio.shape[-1], beats, factors)


@pytest.mark.parametrize(
    ("case", "semitones", "high_quality", "tolerance_ms"),
    [
        ("constant", 0.0, True, 2.0),
        ("staircase", 0.0, True, 3.0),
        ("key shift", 1.0, True, 3.0),
        ("preview", 0.0, False, 3.0),
        ("one beat nudged", 0.0, True, 3.0),
        ("one beat nudged", 0.0, False, 3.0),
    ],
)
def test_predicts_where_every_kick_lands(case: str, semitones: float, high_quality: bool, tolerance_ms: float) -> None:
    made = kicks()
    factors = {
        "constant": 1.04,
        "staircase": staircase(made, 0.97, 1.03),
        "key shift": 1.02,
        "preview": 1.04,
        "one beat nudged": nudged(made, 1.02, 1.03),
    }
    errors = prediction_errors_ms(made, factors[case], semitones, high_quality)
    assert len(errors) >= made.bars * 4 - 2
    assert np.max(np.abs(errors)) <= tolerance_ms


@pytest.mark.parametrize("factor", [0.96, 0.98])
def test_a_key_shift_down_stays_on_the_predicted_timeline(factor: float) -> None:
    made = kicks(bars=48)
    errors = prediction_errors_ms(made, factor, -1.0, True)
    assert len(errors) >= made.bars * 4 - 2
    assert np.max(np.abs(errors)) <= 3.0


def test_r3_output_keeps_the_beat_spacing_of_the_target_tempo() -> None:
    made = kicks(bars=8)
    output, predict = stretch.stretch(made.audio, 1.04)
    landed = onsets(
        output, predict(onsets(made.audio, np.array([made.beat_time(beat) for beat in range(32)])) * made.rate) / made.rate
    )
    assert np.median(np.diff(landed)) == pytest.approx(made.period / 1.04, abs=0.0005)


@pytest.mark.parametrize(("case", "high_quality"), [("faster", True), ("faster", False), ("slower", False), ("staircase", False)])
def test_output_ends_where_the_last_input_sample_lands(case: str, high_quality: bool) -> None:
    made = kicks(bars=2)
    factors = {"faster": 1.04, "slower": 0.96, "staircase": staircase(made, 0.97, 1.03)}
    output, predict = stretch.stretch(made.audio, factors[case], high_quality=high_quality)
    assert output.shape == (2, math.ceil(predict(np.float64(made.audio.shape[-1]))))
    assert np.any(output[:, -2000:] != 0)


@pytest.mark.parametrize(
    ("beats", "factors", "before", "expected"),
    [
        ([2, 5], [1.1, 1.2], None, [1.1, 1.1, 1.1, 1.1, 1.1, 1.2, 1.2, 1.2]),
        ([2, 5], [1.1, 1.2], 1.0, [1.0, 1.0, 1.1, 1.1, 1.1, 1.2, 1.2, 1.2]),
        ([0, 4], [0.9, 1.05], 1.0, [0.9, 0.9, 0.9, 0.9, 1.05, 1.05, 1.05, 1.05]),
        ([-3, 20], [0.95, 1.0], 1.0, [0.95] * 8),
    ],
)
def test_holds_each_beat_factor_until_the_next_beat(
    beats: list[int], factors: list[float], before: float | None, expected: list[float]
) -> None:
    assert stretch.beat_staircase(8, np.array(beats), np.array(factors), before).tolist() == pytest.approx(expected)


def test_dither_alternates_between_two_values_with_the_same_pitch_scale() -> None:
    dither = stretch.pitch_dither(3 * stretch.BLOCK + 10)
    values = np.unique(dither)
    assert len(values) == 2
    assert dither[0] == 0.0 and dither[stretch.BLOCK] != 0.0 and dither[2 * stretch.BLOCK] == 0.0
    assert len({2.0 ** (value / 12.0) for value in values}) == 1


@pytest.mark.parametrize(
    ("n", "changes", "expected"),
    [
        (10000, [4096, 8192], [0, 4096, 8192]),
        (10000, [500, 4096], [0, 1024, 4096]),
        (10000, [4096, 4600, 9000], [0, 4096, 5120, 9000]),
        (10000, [], [0]),
        (1_200_000, [], [0, 524288, 1048576]),
        (3000, [2500], [0, 2500]),
    ],
)
def test_replicates_pedalboard_block_boundaries(n: int, changes: list[int], expected: list[int]) -> None:
    assert stretch.block_starts(n, np.array(changes, dtype=np.int64)).tolist() == expected


@pytest.mark.parametrize(("factor", "high_quality"), [(1.04, True), (0.97, False), (1.02, True)])
def test_constant_factor_prediction_is_a_straight_line(factor: float, high_quality: bool) -> None:
    pivot = stretch.PIVOT[high_quality]
    positions = np.array([0.0, 44100.0, 441000.0])
    expected = pivot + (positions - pivot) / factor
    assert stretch.predictor(500000, factor, high_quality)(positions) == pytest.approx(expected)


@pytest.mark.parametrize(("semitones", "scale"), [(-1.0, 89 / 84), (1.0, 84 / 89)])
def test_shifts_the_key_by_varispeed_within_a_cent(semitones: float, scale: float) -> None:
    tone = np.sin(2 * np.pi * 440.0 * np.arange(SAMPLE_RATE) / SAMPLE_RATE).astype(np.float32)
    shifted, found = stretch.varispeed(tone, semitones)
    assert found == scale
    assert shifted.shape[-1] == math.ceil(SAMPLE_RATE * scale)
    assert abs(1200 * math.log2(scale) + 100 * semitones) < 1.0


def test_refuses_key_shifts_beyond_a_semitone() -> None:
    with pytest.raises(ValueError, match="can only shift by -1, 0 or \\+1 semitone"):
        stretch.varispeed(np.zeros(16, dtype=np.float32), 2.0)


def test_tempo_changes_take_effect_lead_samples_early() -> None:
    n = 200000
    factor = np.where(np.arange(n) < 100000, 1.0, 1.05)
    predict = stretch.predictor(n, factor, high_quality=False)
    knee = 100000 - stretch.LEAD[False]
    assert np.diff(predict(np.array([knee - 1000.0, knee]))) == pytest.approx([1000.0])
    assert np.diff(predict(np.array([knee, knee + 1050.0]))) == pytest.approx([1000.0])


def test_keeps_mono_input_mono() -> None:
    made = kicks(bars=2)
    output, predict = stretch.stretch(made.audio[0], 1.02, high_quality=False)
    assert output.ndim == 1
    assert output.shape[0] == math.ceil(predict(np.float64(made.audio.shape[-1])))
