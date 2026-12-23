import hashlib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import synth

from crate import downloads
from crate.config import Config
from crate.mix import audio, grid
from crate.mix.keys import fold_bpm
from crate.mix.model import BEATS_PER_BAR, Grid

BPM = 124.0
PERIOD = 60.0 / BPM
LEAD = 2.0
BEATS = 256
FLOOR = -6.0
DOWNBEATS = (3.0, FLOOR, FLOOR, FLOOR)
MODELS = Config().models_dir

Perturb = Callable[[np.ndarray, np.random.Generator], np.ndarray]


def duration(bpm: float = BPM) -> float:
    return LEAD + BEATS * 60.0 / bpm + 1.0


DURATION = duration()


def beats(lead: float = LEAD, bpm: float = BPM) -> np.ndarray:
    return lead + np.arange(BEATS) * 60.0 / bpm


def logits(heights: tuple[float, float, float, float] = DOWNBEATS, lead: float = LEAD, bpm: float = BPM) -> np.ndarray:
    frames = np.arange(int(duration(bpm) * grid.FPS))
    nearest = np.rint((frames / grid.FPS - lead) * bpm / 60.0).astype(int)
    on_beat = np.rint((lead + nearest * 60.0 / bpm) * grid.FPS).astype(int) == frames
    return np.where(on_beat, np.asarray(heights)[nearest % BEATS_PER_BAR], FLOOR)


def jittered(times: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return times + rng.normal(0.0, 0.005, len(times))


def dropped(times: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return times[np.concatenate([np.ones(BEATS_PER_BAR, dtype=bool), rng.random(len(times) - BEATS_PER_BAR) > 0.2])]


def spurious(times: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return np.sort(np.concatenate([times, rng.uniform(times[0], times[-1], len(times) // 10)]))


def doubled(times: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return np.sort(np.concatenate([times, times + PERIOD / 2]))


def halved(times: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return times[::2]


def jumped(times: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return np.where(np.arange(len(times)) < 144, times, times + PERIOD / 2)


def picked_up(times: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return np.concatenate([times[0] - np.arange(3, 0, -1) * PERIOD, times])


@pytest.mark.parametrize(
    ("perturb", "steady"),
    [
        pytest.param(jittered, True, id="jitter"),
        pytest.param(dropped, True, id="dropouts"),
        pytest.param(spurious, True, id="spurious"),
        pytest.param(doubled, True, id="double-tempo"),
        pytest.param(halved, True, id="half-tempo"),
        pytest.param(jumped, False, id="off-beat-jump"),
        pytest.param(picked_up, True, id="pickup"),
    ],
)
def test_fit_recovers_the_grid(perturb: Perturb, steady: bool) -> None:
    fitted = grid.fit(perturb(beats(), np.random.default_rng(7)), logits(), DURATION)

    assert fitted is not None
    assert fitted.bpm == pytest.approx(BPM, abs=0.05)
    assert fitted.bar_zero == pytest.approx(LEAD, abs=0.005)
    assert fitted.steady is steady
    assert fitted.downbeat_confidence >= 0.5


@pytest.mark.parametrize("bpm", [71.0, 98.5, 174.0, 179.9])
def test_fit_keeps_tempos_inside_the_range(bpm: float) -> None:
    fitted = grid.fit(beats(bpm=bpm), logits(bpm=bpm), duration(bpm))

    assert fitted is not None
    assert fitted.bpm == pytest.approx(bpm, abs=0.05)
    assert fitted.residual_ms == pytest.approx(0.0, abs=0.01)


@pytest.mark.parametrize(
    "times",
    [
        pytest.param(np.array([]), id="empty"),
        pytest.param(beats()[:15], id="15-beats"),
        pytest.param(np.sort(np.random.default_rng(3).uniform(0.0, 120.0, 250)), id="random"),
    ],
)
def test_fit_needs_a_consistent_tempo(times: np.ndarray) -> None:
    assert grid.fit(times, logits(), DURATION) is None


def drifting(start: float, end: float) -> np.ndarray:
    periods = 60.0 / np.linspace(start, end, BEATS)
    return LEAD + np.concatenate([[0.0], np.cumsum(periods[:-1])])


@pytest.mark.parametrize(
    "times",
    [
        pytest.param(drifting(123.5, 124.5), id="drift"),
        pytest.param(np.concatenate([beats()[:128], beats()[127] + np.arange(1, 129) * 60.0 / 128.0]), id="tempo-change"),
        pytest.param(beats() + np.random.default_rng(5).normal(0.0, 0.025, BEATS), id="loose"),
    ],
)
def test_unsteady_tracks_still_get_a_grid(times: np.ndarray) -> None:
    fitted = grid.fit(times, logits(), DURATION)

    assert fitted is not None
    assert not fitted.steady
    assert not fitted.mixable


@pytest.mark.parametrize(
    ("heights", "phase", "clear"),
    [
        pytest.param((3.0, FLOOR, 3.0, FLOOR), 0, False, id="even-half-bar-tie"),
        pytest.param((2.0, FLOOR, 3.0, FLOOR), 0, False, id="close-half-bar-tie"),
        pytest.param((-2.0, FLOOR, 3.0, FLOOR), 2, True, id="clear-third-beat"),
        pytest.param((2.0, 3.0, FLOOR, FLOOR), 1, False, id="neighbour-is-not-a-half-bar-tie"),
    ],
)
def test_downbeat_vote(heights: tuple[float, float, float, float], phase: int, clear: bool) -> None:
    fitted = grid.fit(beats(), logits(heights), DURATION)

    assert fitted is not None
    assert fitted.bar_zero == pytest.approx(LEAD + phase * PERIOD, abs=0.005)
    assert fitted.mixable is clear


def entries(phase: int) -> np.ndarray:
    position = (np.arange(int(DURATION * grid.FPS)) / grid.FPS - LEAD) / PERIOD - phase
    return np.where(((position >= 32) & (position < 96)) | (position >= 128), 1e-1, 1e-4)


@pytest.mark.parametrize(
    ("bass", "phase"),
    [
        pytest.param(None, 1, id="logits-alone"),
        pytest.param(entries(3), 3, id="bass-enters-on-beat-4"),
        pytest.param(entries(1), 1, id="bass-enters-on-beat-2"),
    ],
)
def test_bass_entries_settle_a_weak_downbeat(bass: np.ndarray | None, phase: int) -> None:
    fitted = grid.fit(beats(), logits((FLOOR, 3.0, FLOOR, 2.8)), DURATION, bass)

    assert fitted is not None
    assert fitted.bar_zero == pytest.approx(LEAD + phase * PERIOD, abs=0.005)


def test_bar_zero_is_never_before_the_audio() -> None:
    stray = np.array([0.1])
    on_beat = 0.1 + PERIOD / 2

    fitted = grid.fit(np.concatenate([stray, beats(on_beat)]), logits((FLOOR, FLOOR, FLOOR, 3.0), on_beat), DURATION)

    assert fitted is not None
    assert fitted.bar_zero == pytest.approx(on_beat + 3 * PERIOD, abs=0.005)


@pytest.fixture(scope="module")
def track() -> synth.Synth:
    return synth.track(bpm=BPM, bars=48)


def test_analyse_hears_the_downbeat_in_the_bass(track: synth.Synth) -> None:
    late = track.beat_time(np.arange(1, track.bars * BEATS_PER_BAR))

    def missed_first_beat(mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
        return late, np.zeros(int(len(mono) / rate * grid.FPS))

    fitted = grid.analyse(audio.mono(track.audio), track.rate, missed_first_beat)

    assert fitted is not None
    assert fitted.bpm == pytest.approx(BPM, abs=0.05)
    assert fitted.bar_zero == pytest.approx(track.bar_time(1), abs=0.005)


def test_low_band_follows_the_bass(track: synth.Synth) -> None:
    power = grid.low_band(audio.mono(track.audio), track.rate)
    level = 10 * np.log10(power + 1e-12)
    groove = int(track.bar_time(20) * grid.FPS), int(track.bar_time(28) * grid.FPS)
    breakdown = int(track.bar_time(33) * grid.FPS), int(track.bar_time(39) * grid.FPS)

    assert len(power) == int(track.audio.shape[1] / track.rate * grid.FPS)
    assert np.mean(level[slice(*groove)]) - np.mean(level[slice(*breakdown)]) > 20


def test_ensure_checkpoint_keeps_an_existing_file(tmp_path: Path) -> None:
    existing = tmp_path / grid.CHECKPOINT
    existing.write_bytes(b"weights")

    assert grid.ensure_checkpoint(tmp_path, (tmp_path / "missing").as_uri()) == existing
    assert existing.read_bytes() == b"weights"


def test_ensure_checkpoint_downloads_a_missing_file(tmp_path: Path) -> None:
    source = tmp_path / "published.ckpt"
    source.write_bytes(b"weights")

    downloaded = grid.ensure_checkpoint(tmp_path / "models", source.as_uri(), hashlib.sha256(b"weights").hexdigest())

    assert downloaded == tmp_path / "models" / grid.CHECKPOINT
    assert downloaded.read_bytes() == b"weights"
    assert sorted(path.name for path in downloaded.parent.iterdir()) == [grid.CHECKPOINT]


def test_ensure_checkpoint_reports_how_much_has_arrived(tmp_path: Path) -> None:
    source = tmp_path / "published.ckpt"
    source.write_bytes(b"weights")
    reports: list[tuple[int, int | None]] = []

    grid.ensure_checkpoint(tmp_path / "models", source.as_uri(), hashlib.sha256(b"weights").hexdigest(), lambda *report: reports.append(report))

    assert reports == [(0, 7), (7, 7)]


def test_ensure_checkpoint_throws_away_a_file_that_does_not_match_its_checksum(tmp_path: Path) -> None:
    source = tmp_path / "published.ckpt"
    source.write_bytes(b"tampered")

    with pytest.raises(downloads.DownloadError, match=f"{grid.CHECKPOINT} didn't match its checksum"):
        grid.ensure_checkpoint(tmp_path / "models", source.as_uri(), hashlib.sha256(b"weights").hexdigest())

    assert list((tmp_path / "models").iterdir()) == []


@pytest.fixture(scope="module")
def tracker() -> grid.Tracker:
    if not (MODELS / grid.CHECKPOINT).exists():
        pytest.skip("Beat This! checkpoint is not downloaded")
    return grid.Tracker(MODELS)


def test_tracker_finds_the_synth_grid(tracker: grid.Tracker) -> None:
    groove = synth.track(bpm=BPM, bars=48, intro=0, outro=0, breakdowns=())

    fitted = grid.analyse(audio.mono(groove.audio), groove.rate, tracker)

    assert fitted is not None
    assert fitted.bpm == pytest.approx(BPM, abs=0.1)
    assert fitted.bar_zero == pytest.approx(groove.bar_zero, abs=0.025)
    assert fitted.steady


def test_tracker_needs_mono(tracker: grid.Tracker, track: synth.Synth) -> None:
    with pytest.raises(ValueError, match="mono"):
        tracker(track.audio, track.rate)


def beat_times(made: synth.Synth, found: Grid) -> np.ndarray:
    return found.bar_zero + np.arange(made.bars * BEATS_PER_BAR) * found.period


@pytest.fixture(scope="module")
def groove() -> synth.Synth:
    return synth.track(bpm=124.0, bars=96, intro=96, outro=0, breakdowns=(), rate=22050)


@pytest.mark.parametrize(("shift", "scale"), [(0.0, 1.0), (0.015, 1.0), (-0.012, 1.0), (0.01, 1.0002), (-0.008, 0.9998)])
def test_refines_a_late_or_drifting_grid_onto_the_kicks(groove: synth.Synth, shift: float, scale: float) -> None:
    exact = grid.refine(Grid(124.0, groove.bar_zero, True, 5.0, 0.9), audio.mono(groove.audio), groove.rate)
    better = grid.refine(Grid(124.0 * scale, groove.bar_zero + shift, True, 5.0, 0.9), audio.mono(groove.audio), groove.rate)
    kicks = groove.bar_zero + np.arange(groove.bars * BEATS_PER_BAR) * groove.period
    assert float(np.max(np.abs(beat_times(groove, better) - beat_times(groove, exact)))) < 0.001
    assert float(np.max(np.abs(beat_times(groove, better) - kicks))) < 0.006
    assert (better.steady, better.residual_ms, better.downbeat_confidence) == (True, 5.0, 0.9)


@pytest.mark.parametrize(("played", "fitted"), [(180.02, 179.98), (69.98, 70.02)])
def test_refining_keeps_the_tempo_inside_the_folded_range(played: float, fitted: float) -> None:
    made = synth.track(bpm=played, bars=96, intro=0, outro=0, breakdowns=(), rate=22050)
    found = grid.refine(Grid(fitted, made.bar_zero, True, 5.0, 0.9), audio.mono(made.audio), made.rate)
    assert fold_bpm(found.bpm) == found.bpm


UNEVEN = {
    "slow wander": {"wander": 0.006, "wander_seconds": 150.0},
    "edited intro": {"steps": ((0, 8, -0.012),)},
    "edited blocks": {"steps": ((16, 32, 0.01), (48, 64, 0.01))},
    "late block over a breakdown": {"steps": ((40, 56, -0.009),), "breakdowns": ((44, 48),)},
}


def uneven(name: str) -> synth.Synth:
    settings = {"intro": 0, "outro": 0, "breakdowns": ()} | UNEVEN[name]
    return synth.track(bpm=124.0, bars=96, rate=22050, **settings)


def kicked(made: synth.Synth) -> np.ndarray:
    beats = np.arange(made.bars * BEATS_PER_BAR)
    quiet = [bar for start, end in made.breakdowns for bar in range(start, end)]
    return beats[~np.isin(beats // BEATS_PER_BAR, quiet)]


def worst_error(made: synth.Synth, found: Grid) -> float:
    beats = kicked(made)
    errors = found.times(beats) - made.beat_time(beats)
    return float(np.max(np.abs(errors - np.median(errors))))


@pytest.mark.parametrize("name", list(UNEVEN))
def test_warps_the_grid_onto_every_kick_of_a_track_whose_timing_is_uneven(name: str) -> None:
    made = uneven(name)
    found = grid.refine(Grid(124.0, made.bar_zero, True, 5.0, 0.9), audio.mono(made.audio), made.rate)
    assert worst_error(made, replace(found, warp=())) > 0.005
    assert worst_error(made, found) < 0.0015


def test_a_steady_track_gets_no_warp(groove: synth.Synth) -> None:
    assert grid.refine(Grid(124.0, groove.bar_zero, True, 5.0, 0.9), audio.mono(groove.audio), groove.rate).warp == ()


@pytest.mark.parametrize(("breakdowns", "missing"), [((), ()), (((44, 48),), (11,)), (((0, 8),), (0, 1))])
def test_records_the_phrases_where_the_kick_plays(breakdowns: tuple[tuple[int, int], ...], missing: tuple[int, ...]) -> None:
    made = synth.track(bpm=124.0, bars=96, intro=0, outro=0, breakdowns=breakdowns, rate=22050)
    found = grid.refine(Grid(124.0, made.bar_zero, True, 5.0, 0.9), audio.mono(made.audio), made.rate)
    assert found.kicks == tuple(block for block in range(24) if block not in missing)


def test_ignores_a_groove_that_pushes_every_other_bar() -> None:
    pushed = tuple((bar, bar + 1, 0.0015) for bar in range(1, 96, 2))
    made = synth.track(bpm=124.0, bars=96, intro=0, outro=0, breakdowns=(), rate=22050, steps=pushed)
    assert grid.refine(Grid(124.0, made.bar_zero, True, 5.0, 0.9), audio.mono(made.audio), made.rate).warp == ()


@pytest.mark.parametrize(("seconds", "segments"), [(64.0, 4), (64.0 + 14 * 0.5, 4), (64.0 + 15 * 0.5, 5)])
def test_measures_only_segments_at_least_half_full_of_beats(seconds: float, segments: int) -> None:
    times = np.arange(0.0, seconds, 0.01)
    strength = np.where(np.abs(((times + 0.25) % 0.5) - 0.25) < 0.006, 1.0, 0.0)
    assert len(grid.segment_offsets(times, strength, Grid(120.0, 0.0, True, 5.0, 0.9), seconds).centres) == segments


@pytest.mark.parametrize("shift", [0.0, 0.03])
def test_leaves_the_grid_alone_without_onsets_to_measure(shift: float) -> None:
    rough = Grid(124.0, 0.5 + shift, True, 5.0, 0.9)
    assert grid.refine(rough, np.zeros(60 * 22050, dtype=np.float32), 22050) == rough


def ramp(start: float, end: float, count: int = BEATS) -> np.ndarray:
    periods = 60.0 / np.linspace(start, end, count)
    return LEAD + np.concatenate([[0.0], np.cumsum(periods[:-1])])


def logits_at(times: np.ndarray, duration: float, heights: tuple[float, float, float, float] = DOWNBEATS) -> np.ndarray:
    frames = np.full(int(duration * grid.FPS) + 1, FLOOR)
    frames[np.rint(times * grid.FPS).astype(int)] = np.asarray(heights)[np.arange(len(times)) % BEATS_PER_BAR]
    return frames


def test_numbers_beats_through_a_drift_of_several_beats_despite_stray_and_missing_ones() -> None:
    true = ramp(118.0, 130.0)
    rng = np.random.default_rng(3)
    kept = np.arange(BEATS)[rng.random(BEATS) > 0.1]
    stray = true[rng.choice(BEATS - 1, 20, replace=False)] + 0.5 * np.diff(true).mean()
    times = np.sort(np.concatenate([true[kept], stray]))
    index, chosen = grid.numbered(times, grid.tracked(times))
    assert np.array_equal(chosen, true[kept])
    assert np.array_equal(index - index[0], kept - kept[0])


def test_follows_a_tempo_that_drifts_too_far_for_a_straight_grid() -> None:
    true = ramp(118.0, 130.0)
    duration = float(true[-1]) + 2.0
    followed = grid.followed(true + np.random.default_rng(5).normal(0.0, 0.004, BEATS), logits_at(true, duration))
    assert followed is not None
    anchored = Grid(124.0, LEAD, False, 30.0, 0.0, anchors=followed.anchors)
    assert float(np.max(np.abs(anchored.times(np.arange(BEATS)) - true))) < 0.008
    assert followed.residual_ms < 6.0
    assert followed.inliers == 1.0


def test_counts_a_followed_grid_from_the_first_downbeat() -> None:
    true = ramp(120.0, 126.0)
    duration = float(true[-1]) + 2.0
    followed = grid.followed(true, logits_at(true, duration, (FLOOR, FLOOR, 3.0, FLOOR)))
    assert followed is not None
    anchored = Grid(124.0, LEAD, False, 30.0, 0.0, anchors=followed.anchors)
    assert anchored.time(0.0) == pytest.approx(true[2], abs=0.005)


def wandering() -> synth.Synth:
    return synth.track(bpm=124.0, bars=96, intro=0, outro=0, breakdowns=(), rate=22050, wander=0.25, wander_seconds=120.0)


def handing(times: np.ndarray, duration: float) -> grid.Detector:
    return lambda mono, rate: (times, logits_at(times, duration))


def test_gives_a_wandering_track_a_grid_that_follows_its_kick() -> None:
    made = wandering()
    mono = audio.mono(made.audio)
    beats = np.asarray(made.beat_time(np.arange(made.bars * BEATS_PER_BAR)), dtype=np.float64)
    found = grid.found(mono, made.rate, handing(beats, len(mono) / made.rate))
    assert found is not None
    assert (found.steady, found.gridded) == (False, True)
    assert worst_error(made, found) < 0.005


def test_keeps_a_steady_track_on_its_straight_grid(groove: synth.Synth) -> None:
    mono = audio.mono(groove.audio)
    beats = groove.bar_zero + np.arange(groove.bars * BEATS_PER_BAR) * groove.period
    found = grid.found(mono, groove.rate, handing(beats, len(mono) / groove.rate))
    assert found is not None
    assert (found.steady, found.anchors) == (True, ())


@pytest.mark.parametrize(("residual_ms", "inliers", "gridded"), [(12.0, 0.97, True), (24.0, 0.97, False), (12.0, 0.8, False)])
def test_trusts_a_followed_grid_it_cannot_check_against_a_kick_only_when_it_fits_the_beats(
    residual_ms: float, inliers: float, gridded: bool
) -> None:
    straight = Grid(124.0, LEAD, False, 30.0, 0.9)
    follow = grid.Followed(((0.0, LEAD), (16.0, LEAD + 16 * PERIOD)), residual_ms, inliers)
    picked = grid.chosen(straight, follow, np.zeros(22050 * 60, dtype=np.float32))
    assert picked.gridded is gridded
