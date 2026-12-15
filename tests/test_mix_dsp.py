from collections.abc import Callable

import numpy as np
import pytest
import synth
from scipy.signal import butter, sosfilt

from crate_sort.mix import audio, dsp, lanes
from crate_sort.mix.model import SAMPLE_RATE, Lane, Point

EPS = 1 / 16
BEAT = 0.5


def impulse(n: int = 1 << 16) -> np.ndarray:
    spike = (np.arange(n) == 100).astype(np.float32)
    return np.stack([spike, spike])


def response_db(signal: np.ndarray, frequencies: list[float]) -> np.ndarray:
    spectrum = np.abs(np.fft.rfft(np.atleast_2d(signal)[0].astype(np.float64)))
    return np.interp(frequencies, np.fft.rfftfreq(signal.shape[-1], 1 / SAMPLE_RATE), 20 * np.log10(np.maximum(spectrum, 1e-12)))


def tones(seconds: float = 4.0, *frequencies: float) -> np.ndarray:
    t = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    mono = sum(0.3 * np.sin(2 * np.pi * frequency * t) for frequency in frequencies or (60.0, 700.0))
    return np.stack([mono, mono]).astype(np.float32)


def level_db(signal: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(signal.astype(np.float64))) + 1e-30))


def energy_db(signal: np.ndarray) -> float:
    return float(10 * np.log10(np.sum(np.square(signal.astype(np.float64))) + 1e-30))


def burst(frequency: float, seconds: float, start: int = 1000, length: int = SAMPLE_RATE) -> np.ndarray:
    count = int(seconds * SAMPLE_RATE)
    tone = 0.5 * np.hanning(count) * np.sin(2 * np.pi * frequency * np.arange(count) / SAMPLE_RATE)
    padded = np.concatenate([np.zeros(start), tone, np.zeros(length - start - count)])
    return np.stack([padded, padded]).astype(np.float32)


def test_bands_sum_to_a_flat_all_pass() -> None:
    low, mid, high = dsp.split(impulse())
    total = low + mid + high
    magnitude = response_db(total, list(np.geomspace(20, 20000, 400)))
    assert np.max(np.abs(magnitude)) <= 0.1


@pytest.mark.parametrize(
    ("band", "frequency", "lowest", "highest"),
    [
        (0, 50.0, -0.5, 0.1),
        (0, 1000.0, -200.0, -30.0),
        (1, 1000.0, -0.5, 0.1),
        (1, 60.0, -200.0, -35.0),
        (2, 10000.0, -0.5, 0.1),
        (2, 500.0, -200.0, -40.0),
    ],
)
def test_each_band_keeps_its_own_range(band: int, frequency: float, lowest: float, highest: float) -> None:
    assert lowest <= float(response_db(dsp.split(impulse())[band], [frequency])[0]) <= highest


def test_carries_filter_state_across_chunks() -> None:
    signal = np.random.default_rng(0).standard_normal((2, 2 * dsp.CHUNK + 1234)).astype(np.float32)
    low, _, high = dsp.split(signal)
    network = dsp.crossover(SAMPLE_RATE)
    reference = sosfilt(network.phase, sosfilt(network.low, signal.astype(np.float64)))
    assert np.max(np.abs(low - reference)) < 1e-5
    assert np.max(np.abs(high - sosfilt(network.high, sosfilt(network.rest, signal.astype(np.float64))))) < 1e-5


@pytest.mark.parametrize("frequency", [30.0, 40.0, 50.0])
def test_killing_the_low_band_removes_bass_fundamentals(frequency: float) -> None:
    signal = tones(4.0, frequency)
    n = signal.shape[-1]
    killed = dsp.isolate(signal, np.zeros(n), np.ones(n), np.ones(n))
    settled = slice(SAMPLE_RATE, None)
    assert level_db(killed[..., settled]) - level_db(signal[..., settled]) <= -40.0


def test_isolate_weights_each_band_per_sample() -> None:
    signal = synth.track(bars=4, intro=1, outro=1, breakdowns=()).audio
    n = signal.shape[-1]
    low, mid, high = np.linspace(1, 0, n), np.full(n, 0.5), np.linspace(0, 2, n)
    bands = dsp.split(signal)
    expected = bands[0] * low + bands[1] * mid + bands[2] * high
    assert np.max(np.abs(dsp.isolate(signal, low, mid, high) - expected)) < 1e-5
    assert np.allclose(dsp.isolate(signal, 1.0, 1.0, 1.0), sum(bands), atol=1e-5)


def test_crossover_lag_matches_the_summed_phase() -> None:
    total = sum(dsp.split(impulse()))[0].astype(np.float64)
    spectrum = np.fft.rfft(total)
    frequencies = np.fft.rfftfreq(total.size, 1 / SAMPLE_RATE)
    delay = -np.gradient(np.unwrap(np.angle(spectrum)), 2 * np.pi * frequencies[1]) - 100 / SAMPLE_RATE
    assert dsp.lag(80.0) == pytest.approx(float(np.interp(80.0, frequencies, delay)), abs=5e-5)
    assert 0.0025 < dsp.lag(80.0) < 0.0035


@pytest.mark.parametrize(("kind", "cutoff"), [("highpass", 20.0), ("highpass", 5.0), ("lowpass", 20000.0), ("lowpass", 21000.0)])
def test_open_cutoffs_leave_the_signal_untouched(kind: dsp.FilterKind, cutoff: float) -> None:
    signal = tones(1.0)
    assert dsp.swept(signal, np.full(signal.shape[-1], cutoff), kind) is signal


@pytest.mark.parametrize(
    ("kind", "points"),
    [
        ("highpass", (Point(2 - EPS, 20.0), Point(2, 200.0), Point(6, 2000.0, "log"))),
        ("highpass", (Point(0, 1000.0), Point(4 - EPS, 200.0, "log"), Point(4, 20.0))),
        ("highpass", (Point(1, 20.0), Point(5, 400.0, "log"))),
        ("lowpass", (Point(1, 20000.0), Point(1 + EPS, 300.0), Point(4, 300.0), Point(4 + EPS, 20000.0))),
        ("lowpass", (Point(1, 20000.0), Point(3, 300.0, "log"), Point(5, 300.0), Point(7, 20000.0, "log"))),
        ("lowpass", (Point(1, 20000.0), Point(3, 300.0, "log"), Point(5, 300.0), Point(5 + EPS, 20000.0))),
    ],
)
def test_sweeps_and_bypass_switches_do_not_click(kind: dsp.FilterKind, points: tuple[Point, ...]) -> None:
    signal = tones(4.0)
    beats = np.arange(signal.shape[-1]) / SAMPLE_RATE / BEAT
    filtered = dsp.swept(signal, dsp.envelope(Lane(kind, points), kind, beats), kind)
    input_jump = np.max(np.abs(np.diff(signal[0].astype(np.float64))))
    assert filtered.shape == signal.shape and filtered.dtype == np.float32
    assert np.max(np.abs(np.diff(filtered[0].astype(np.float64)))) <= 1.35 * input_jump
    assert np.max(np.abs(filtered)) <= 1.05 * np.max(np.abs(signal))


@pytest.mark.parametrize(
    ("cutoff", "most_blocks"),
    [
        (np.full(1500, 300.0), 3),
        (np.geomspace(300.0, 600.0, 3000), 24),
        (np.linspace(300.0, 20000.0, 1378), 1378),
        (np.where(np.arange(1500) < 700, 300.0, 20000.0), 514),
    ],
)
def test_sweep_blocks_shrink_only_where_the_cutoff_moves_fast(cutoff: np.ndarray, most_blocks: int) -> None:
    starts = dsp.sweep_blocks(cutoff, 512)
    spans = np.log2(np.maximum.reduceat(cutoff, starts) / np.minimum.reduceat(cutoff, starts))
    assert starts[0] == 0 and np.all(np.diff(np.append(starts, cutoff.size)) > 0)
    assert np.all(np.diff(starts) <= 512) and len(starts) <= most_blocks
    assert np.max(spans) <= dsp.SWEEP_OCTAVES


@pytest.mark.parametrize(("kind", "cutoff"), [("highpass", 400.0), ("highpass", 2000.0), ("lowpass", 300.0), ("lowpass", 8000.0)])
def test_a_held_cutoff_is_a_fourth_order_butterworth(kind: dsp.FilterKind, cutoff: float) -> None:
    signal = np.random.default_rng(1).standard_normal((2, SAMPLE_RATE)).astype(np.float32)
    filtered = dsp.swept(signal, np.full(signal.shape[-1], cutoff), kind)
    reference = sosfilt(butter(4, cutoff, btype=kind, fs=SAMPLE_RATE, output="sos"), signal.astype(np.float64))
    assert np.max(np.abs(filtered[..., 4410:] - reference[..., 4410:])) < 1e-4


@pytest.mark.parametrize(
    ("kind", "cutoff", "frequency", "most_db"), [("highpass", 1000.0, 100.0, -70.0), ("lowpass", 500.0, 5000.0, -70.0)]
)
def test_closed_filters_attenuate_by_24_db_per_octave(
    kind: dsp.FilterKind, cutoff: float, frequency: float, most_db: float
) -> None:
    signal = tones(2.0, frequency)
    filtered = dsp.swept(signal, np.full(signal.shape[-1], cutoff), kind)
    assert level_db(filtered[..., SAMPLE_RATE:]) - level_db(signal[..., SAMPLE_RATE:]) <= most_db


def test_filters_separate_regions_independently() -> None:
    signal = tones(6.0, 60.0)
    seconds = np.arange(signal.shape[-1]) // SAMPLE_RATE
    filtered = dsp.swept(signal, np.where(np.isin(seconds, [1, 4]), 2000.0, 20.0), "highpass")
    assert np.array_equal(
        filtered[..., 2 * SAMPLE_RATE + 1000 : 4 * SAMPLE_RATE - 1000],
        signal[..., 2 * SAMPLE_RATE + 1000 : 4 * SAMPLE_RATE - 1000],
    )
    assert level_db(filtered[..., int(1.2 * SAMPLE_RATE) : 2 * SAMPLE_RATE - 1000]) < level_db(signal) - 50
    assert level_db(filtered[..., int(4.2 * SAMPLE_RATE) : 5 * SAMPLE_RATE - 1000]) < level_db(signal) - 50


def test_echo_tail_decays_by_the_feedback_per_repeat() -> None:
    send = burst(1000.0, 0.04)
    delay = 11025
    echoed = dsp.echo(send, delay, feedback=0.5, wet=0.6, repeats=12)
    peaks = np.array([np.max(np.abs(echoed[0, 1000 + k * delay : 1000 + k * delay + 3000])) for k in range(1, 13)])
    assert echoed.shape == (2, SAMPLE_RATE + 12 * delay)
    assert np.max(np.abs(echoed[:, : 1000 + delay])) == 0.0
    assert peaks[0] == pytest.approx(0.6 * np.max(send), rel=0.01)
    assert peaks[1:] / peaks[:-1] == pytest.approx(np.full(11, 0.5), rel=0.01)


@pytest.mark.parametrize(("frequency", "lowest", "highest"), [(50.0, -200.0, -45.0), (1000.0, -3.5, -2.5)])
def test_echo_keeps_bass_out_of_the_tail(frequency: float, lowest: float, highest: float) -> None:
    send = burst(frequency, 0.2)
    assert lowest <= energy_db(dsp.echo(send, 11025)) - energy_db(send) <= highest


@pytest.mark.parametrize(("shape", "delay", "repeats"), [((2, 1000), 100, 12), ((500,), 50, 3), ((2, 0), 10, 2)])
def test_silent_sends_give_silent_tails_of_the_full_length(shape: tuple[int, ...], delay: int, repeats: int) -> None:
    echoed = dsp.echo(np.zeros(shape, dtype=np.float32), delay, repeats=repeats)
    assert echoed.shape == (*shape[:-1], shape[-1] + repeats * delay)
    assert not echoed.any()


@pytest.mark.parametrize(("length", "samples"), [(1000, 96), (50, 96), (1, 96), (1000, 1), (1001, 441), (0, 96)])
def test_smoothing_keeps_the_length(length: int, samples: int) -> None:
    steps = np.repeat([0.0, 1.0], [length // 2, length - length // 2])
    smoothed = dsp.smooth(steps, samples)
    assert smoothed.shape == steps.shape
    assert length < 2 * samples or (smoothed[0], smoothed[-1]) == (0.0, 1.0)


def test_smoothing_turns_a_switch_into_a_short_ramp() -> None:
    smoothed = dsp.smooth(np.repeat([1.0, 0.0], 1000), 96)
    ramp = np.flatnonzero((smoothed > 0) & (smoothed < 1))
    assert len(ramp) == 95
    assert np.all(np.diff(smoothed) <= 0)


def test_envelope_evaluates_lanes_at_every_sample_position() -> None:
    positions = np.linspace(-10, 300, dsp.CHUNK * 2 + 77)
    lane = Lane("fader", (Point(0, 0.0), Point(16, 1.0, "sine"), Point(200, 1.0), Point(232, 0.0, "cosine")))
    assert np.allclose(dsp.envelope(lane, "fader", positions), lanes.evaluate(lane, "fader", positions), atol=1e-6)
    assert np.all(dsp.envelope(None, "highpass", positions[:10]) == 20.0)


def hot_synth(boost_db: float) -> np.ndarray:
    return synth.track(bars=16, intro=2, outro=2, breakdowns=()).audio * np.float32(10 ** (boost_db / 20))


def quarter_rate_sine(boost_db: float) -> np.ndarray:
    wave = np.sin(np.pi / 2 * np.arange(10 * SAMPLE_RATE) + np.pi / 4) * 10 ** (boost_db / 20)
    return np.stack([wave, wave]).astype(np.float32)


@pytest.mark.parametrize(
    ("source", "boost_db"), [(hot_synth, 6.0), (hot_synth, 12.0), (hot_synth, 18.0), (quarter_rate_sine, 6.0)]
)
def test_limiter_holds_the_true_peak_ceiling(source: Callable[[float], np.ndarray], boost_db: float) -> None:
    hot = source(boost_db)
    limiter = dsp.Limiter(-1.0)
    limited = np.concatenate(
        [*(limiter(hot[:, start : start + 100000]) for start in range(0, hot.shape[-1], 100000)), limiter.flush()], axis=1
    )
    assert limited.shape == hot.shape
    assert audio.true_peak_db(limited) <= -0.95


def test_limiter_streams_like_one_long_call() -> None:
    hot = synth.track(bars=8, intro=2, outro=2, breakdowns=()).audio * np.float32(4.0)
    whole = dsp.Limiter(-1.0)
    reference = np.concatenate([whole(hot), whole.flush()], axis=1)
    streamed = dsp.Limiter(-1.0)
    edges = [0, 1, 3, 300, 9000, 200000, 200001, hot.shape[-1]]
    pieces = [streamed(hot[:, start:end]) for start, end in zip(edges[:-1], edges[1:])]
    assert np.array_equal(np.concatenate([*pieces, streamed.flush()], axis=1), reference)
    assert streamed.latency == whole.latency > 0


def test_limiter_leaves_quiet_audio_alone_and_in_time() -> None:
    quiet = synth.track(bars=4, intro=1, outro=1, breakdowns=()).audio * np.float32(0.1)
    limiter = dsp.Limiter(-1.0)
    limited = np.concatenate([limiter(quiet[:, :50000]), limiter(quiet[:, 50000:]), limiter.flush()], axis=1)
    assert np.allclose(limited, quiet, atol=1e-7)
