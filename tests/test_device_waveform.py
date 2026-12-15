import wave
from pathlib import Path

import numpy as np
import pytest

from crate_sort.device import waveform

RATE = 44100
SECONDS = 2.0


def silence(seconds: float = SECONDS, rate: int = RATE) -> np.ndarray:
    return np.zeros(int(seconds * rate))


def sine(hz: float, amplitude: float = 0.5, seconds: float = SECONDS, rate: int = RATE) -> np.ndarray:
    return amplitude * np.sin(2 * np.pi * hz * np.arange(int(seconds * rate)) / rate)


def clicks(times: list[float], seconds: float = SECONDS, rate: int = RATE) -> np.ndarray:
    signal = silence(seconds, rate)
    signal[np.round(np.array(times) * rate).astype(int)] = 0.8
    return signal


def blocks(signal: np.ndarray, size: int) -> list[np.ndarray]:
    return [signal[start : start + size] for start in range(0, len(signal), size)]


def measured(signal: np.ndarray, rate: int = RATE, lead: int = 0) -> waveform.Columns:
    return waveform.measure([np.zeros(lead), *blocks(signal, 10_000)], rate)


def heights(signal: np.ndarray, rate: int = RATE, lead: int = 0) -> np.ndarray:
    return waveform.detail_heights(measured(signal, rate, lead))


def whiteness(signal: np.ndarray, rate: int = RATE) -> np.ndarray:
    return waveform.detail_whiteness(measured(signal, rate))


def write_wav(path: Path, left: np.ndarray, right: np.ndarray, rate: int = RATE) -> Path:
    samples = np.round(np.stack([left, right], axis=1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(samples.tobytes())
    return path


@pytest.mark.parametrize(
    ("rate", "samples", "columns"),
    [(44100, 88200, 300), (48000, 72000, 225), (32000, 32000, 150), (44100, 44144, 151), (44100, 1, 1), (32000, 427, 3)],
)
def test_counts_150_columns_a_second_with_a_last_partial_column(rate: int, samples: int, columns: int) -> None:
    found = waveform.measure([np.full(samples, 0.1)], rate)
    assert len(found.peak) == columns == waveform.column_count(samples, rate)
    assert found.samples.sum() == samples


@pytest.mark.parametrize("rate", [44100, 48000, 32000])
def test_columns_follow_rounded_edges(rate: int) -> None:
    found = waveform.measure([np.ones(rate)], rate)
    assert list(found.samples) == list(np.diff(waveform.edges(0, 150, rate)))


def test_silence_is_flat_and_white() -> None:
    found = waveform.waveforms(measured(silence()))
    assert found.detail == bytes([0xE0]) * 300


def test_a_steady_tone_fills_every_column() -> None:
    assert heights(sine(5000))[:-1].min() >= 30
    assert heights(sine(5000)).max() == 31


def test_heights_follow_the_square_of_the_peak_against_the_loudest_column() -> None:
    signal = np.concatenate([sine(5000, 0.8, 1.0), sine(5000, 0.4, 1.0)])
    found = heights(signal)
    assert set(found[10:140]) == {31}
    assert set(found[160:290]) == {7}


@pytest.mark.parametrize(("hz", "allowed"), [(5000, {7}), (2000, {7}), (40, {0, 1})])
def test_whiteness_falls_with_frequency(hz: float, allowed: set[int]) -> None:
    assert set(whiteness(sine(hz, 0.5))[30:-1]) <= allowed


SIGNALS = {
    "silence": silence(),
    "sine": sine(1000),
    "clicks": clicks([0.25, 0.73, 1.21, 1.69]),
    "noise": np.random.default_rng(9).normal(0, 0.3, int(SECONDS * RATE)),
    "fade": sine(3000) * np.linspace(0, 1, int(SECONDS * RATE)),
    "bass and hats": sine(50, 0.6) + np.where(np.arange(int(SECONDS * RATE)) % 5512 < 400, sine(9000, 0.3), 0.0),
}


@pytest.mark.parametrize("name", SIGNALS)
def test_every_waveform_stays_in_the_deck_ranges(name: str) -> None:
    found = waveform.waveforms(measured(SIGNALS[name]))
    preview, tiny, detail = (np.frombuffer(data, dtype=np.uint8) for data in (found.preview, found.tiny, found.detail))
    assert (len(preview), len(tiny), len(detail)) == (400, 100, 300)
    assert 2 <= (preview & 0x1F).min() and (preview & 0x1F).max() <= 24 and (preview >> 5).max() <= 5
    assert 1 <= tiny.min() and tiny.max() <= 15
    assert (detail & 0x1F).max() <= 31


@pytest.mark.parametrize(("name", "preview", "tiny"), [("silence", {0xA2}, {1}), ("sine", {0xB8}, {15})])
def test_steady_signals_draw_flat_previews(name: str, preview: set[int], tiny: set[int]) -> None:
    found = waveform.waveforms(measured(SIGNALS[name]))
    assert set(found.preview[:-1]) == preview
    assert set(found.tiny[:-1]) == tiny


def test_previews_follow_the_rms_of_their_slice_of_the_track() -> None:
    found = waveform.waveforms(measured(np.concatenate([sine(5000, 0.8, 1.0), sine(5000, 0.4, 1.0)])))
    assert set(found.preview[5:195]) == {0xB8}
    assert set(found.preview[205:395]) == {0xAC}
    assert set(found.tiny[2:48]) == {15}
    assert set(found.tiny[52:98]) == {11}


def test_preview_whiteness_is_the_loudness_weighted_detail_whiteness_on_a_six_step_scale() -> None:
    found = waveform.waveforms(measured(np.concatenate([sine(40, 0.8, 1.0), sine(5000, 0.8, 1.0)])))
    shades = np.frombuffer(found.preview, dtype=np.uint8) >> 5
    assert set(shades[5:195]) <= {0, 1}
    assert set(shades[205:395]) == {5}


def test_quiet_slices_sit_on_the_floor_at_full_whiteness() -> None:
    found = waveform.waveforms(measured(np.concatenate([sine(40, 0.8, 1.0), sine(40, 0.02, 1.0)])))
    assert set(found.preview[205:395]) == {0xA2}


def test_a_click_lands_in_its_column_and_moves_with_the_lead() -> None:
    times = [0.25, 0.73, 1.21, 1.69]
    expected = [int(time * RATE) * 150 // RATE for time in times]
    assert list(np.flatnonzero(heights(clicks(times)))) == expected
    assert list(np.flatnonzero(heights(clicks(times), lead=2257))) == [(int(time * RATE) + 2257) * 150 // RATE for time in times]


@pytest.mark.parametrize("size", [1, 293, 294, 295, 10_000, 88_200])
def test_block_sizes_do_not_change_the_columns(size: int) -> None:
    signal = np.random.default_rng(5).normal(0, 0.2, 9000) if size == 1 else sine(97.0, 0.6) + sine(3100.0, 0.2)
    whole = waveform.measure([signal], RATE)
    split = waveform.measure(blocks(signal, size), RATE)
    for ours, theirs in zip(split.arrays(), whole.arrays()):
        np.testing.assert_allclose(ours, theirs, rtol=1e-12, atol=1e-15)


def test_fitting_pads_with_silent_columns_or_cuts() -> None:
    found = measured(sine(5000, seconds=1.0))
    assert len(waveform.fitted(found, 160).peak) == 160
    assert waveform.waveforms(waveform.fitted(found, 160)).detail[150:] == bytes([0xE0]) * 10
    assert len(waveform.fitted(found, 120).peak) == 120


def test_mixes_channels_after_clipping_each_to_full_scale() -> None:
    stereo = np.array([[1.5, -2.0, 0.5], [0.5, 0.5, -0.5]])
    assert list(next(waveform.mono([stereo]))) == [0.75, -0.25, 0.0]


def test_analyses_a_file_like_its_samples(tmp_path: Path) -> None:
    left, right = sine(3000, 0.6), sine(90, 0.3)
    path = write_wav(tmp_path / "tone.wav", left, right)
    expected = waveform.waveforms(waveform.measure([(np.round(left * 32767) + np.round(right * 32767)) / 65534], RATE))
    found = waveform.analyse(path, RATE)
    assert found.detail == expected.detail
    assert found.preview == expected.preview
    assert found.tiny == expected.tiny


def test_lead_and_length_place_the_file_on_the_deck_timeline(tmp_path: Path) -> None:
    path = write_wav(tmp_path / "clicks.wav", clicks([0.5, 1.0]), clicks([0.5, 1.0]))
    found = waveform.analyse(path, RATE, lead=2257, length=2 * RATE + 2257 + 1000)
    detail = np.frombuffer(found.detail, dtype=np.uint8)
    assert len(detail) == waveform.column_count(2 * RATE + 3257, RATE)
    assert list(np.flatnonzero(detail & 0x1F)) == [(int(time * RATE) + 2257) * 150 // RATE for time in (0.5, 1.0)]
