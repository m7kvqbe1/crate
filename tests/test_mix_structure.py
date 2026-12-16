from functools import cache

import numpy as np
import pyloudnorm
import pytest
import synth

from crate_sort.mix import structure
from crate_sort.mix.model import BASSLINE_DB, KICK_GAP_DB, SAMPLE_RATE, Grid, Section, Structure

BARS = 48


def grid_for(made: synth.Synth) -> Grid:
    return Grid(made.bpm, made.bar_zero, True, 0, 1)


@cache
def made(
    bars: int, intro: int, outro: int, breakdowns: tuple[tuple[int, int], ...], lead: float, bass_level: float = 1.0
) -> tuple[synth.Synth, Structure]:
    track = synth.track(bpm=124.0, bars=bars, intro=intro, outro=outro, breakdowns=breakdowns, lead=lead, bass_level=bass_level)
    return track, structure.measure(track.audio, track.rate, grid_for(track), np.zeros(bars))


def levels(
    low: list[float],
    mid: list[float] | None = None,
    high: list[float] | None = None,
    full: list[float] | None = None,
    bassline: list[float] | None = None,
) -> dict[str, np.ndarray]:
    flat = [0.0] * len(low)
    line = np.array(low if bassline is None else bassline) - 30.0
    return {
        "low": np.array(low) - 14.0,
        "mid": np.array(mid or flat) - 19.0,
        "high": np.array(high or flat) - 25.0,
        "full": np.array(full or [-10.0] * len(low)),
        "bassline": line,
        "typical_bassline": line,
        "on_beat": np.array(low) - 22.0,
    }


def described(
    low: list[float],
    mid: list[float] | None = None,
    high: list[float] | None = None,
    full: list[float] | None = None,
    bassline: list[float] | None = None,
) -> Structure:
    return structure.describe(levels(low, mid, high, full, bassline), np.zeros(len(low)), np.zeros(len(low)))


def spans(found: tuple[Section, ...]) -> list[tuple[int, int, str]]:
    return [(section.start, section.end, section.kind) for section in found]


def dips(*ranges: tuple[int, int, float], bars: int = BARS) -> list[float]:
    return [next((depth for start, end, depth in ranges if start <= bar < end), 0.0) for bar in range(bars)]


@pytest.mark.parametrize(
    ("duration", "bpm", "bar_zero", "expected"),
    [
        (60.0, 120.0, 0.0, 30),
        (62.0, 120.0, 0.0, 31),
        (61.999, 120.0, 0.0, 30),
        (60.0, 120.0, 0.5, 29),
        (60.0, 120.0, -0.05, 30),
        (1.0, 120.0, 0.0, 0),
        (0.2, 120.0, 0.5, 0),
    ],
)
def test_counts_whole_bars_from_bar_zero(duration: float, bpm: float, bar_zero: float, expected: int) -> None:
    assert structure.bar_count(duration, Grid(bpm, bar_zero, True, 0, 1)) == expected


@pytest.mark.parametrize(
    ("bars", "intro", "outro", "breakdowns", "lead", "expected_sections", "offset"),
    [
        (64, 16, 16, ((32, 40),), 0.5, [(32, 40, "breakdown")], 0),
        (64, 8, 8, (), 0.5, [], 0),
        (72, 32, 8, ((48, 56),), 0.5, [(48, 56, "breakdown")], 0),
        (48, 0, 0, ((16, 24),), 0.5, [(16, 24, "breakdown")], 0),
        (64, 16, 16, ((24, 32), (40, 42)), 2.75, [(24, 32, "breakdown"), (40, 42, "break")], 0),
        (66, 18, 8, ((42, 50),), 1.2, [(42, 50, "breakdown")], 2),
    ],
)
def test_finds_intro_outro_and_breakdowns_in_synthetic_tracks(
    bars: int,
    intro: int,
    outro: int,
    breakdowns: tuple[tuple[int, int], ...],
    lead: float,
    expected_sections: list[tuple[int, int, str]],
    offset: int,
) -> None:
    _, found = made(bars, intro, outro, breakdowns, lead)
    assert found.bars == bars
    assert abs(found.intro_end - intro) <= 1
    assert abs(found.outro_start - (bars - outro)) <= 1
    assert [kind for _, _, kind in spans(found.sections)] == [kind for _, _, kind in expected_sections]
    assert all(
        abs(start - want_start) <= 1 and abs(end - want_end) <= 1
        for (start, end, _), (want_start, want_end, _) in zip(spans(found.sections), expected_sections)
    )
    assert found.phrase_offset == offset


def test_keeps_every_per_bar_series_the_same_length_and_relative_to_the_main_level() -> None:
    _, found = made(64, 16, 16, ((32, 40),), 0.5)
    series = (found.low, found.mid, found.high, found.loudness, found.vocal, found.bassline, found.kick_gap)
    assert {len(values) for values in series} == {64}
    assert np.percentile(found.low, 75) == pytest.approx(0.0, abs=0.5)
    assert all(found.bass(bar) for bar in range(16, 32))
    assert not any(found.bass(bar) for bar in (*range(0, 16), *range(32, 40), *range(48, 64)))


@pytest.mark.parametrize("bass_level", [1.0, 0.35])
def test_finds_where_the_bassline_enters_however_loud_the_kick(bass_level: float) -> None:
    _, found = made(64, 16, 16, ((32, 40),), 0.5, bass_level)
    assert abs(found.intro_end - 16) <= 1
    assert abs(found.outro_start - 48) <= 1
    assert not any(found.bass(bar) for bar in (*range(0, 15), *range(32, 40), *range(49, 64)))
    assert all(found.bass(bar) for bar in (*range(17, 32), *range(41, 47)))


def groove(
    silent: tuple[int, ...] = (), fills: tuple[int, ...] = (), hits: tuple[float, ...] = (3.5,), resting_until: int = 0
) -> Structure:
    rate, bpm, bars, lead = SAMPLE_RATE, 124.0, 64, 0.5
    period = 60.0 / bpm
    total = int(round((lead + bars * 4 * period + 1.0) * rate))
    beats = np.arange(bars * 4)
    times = lead + beats * period
    extra = [lead + (4 * bar + hit) * period for bar in fills for hit in hits]
    kicks = np.concatenate([times[~np.isin(beats // 4, silent)], np.asarray(extra, dtype=np.float64)])
    bassline = (beats // 4 >= 16) & (beats // 4 < 48) & ((beats // 4 % 2 == 0) | (beats // 4 >= resting_until))
    signal = (
        0.9 * synth.hits(kicks, synth.kick(rate), total, rate)
        + 0.35 * synth.hits(times[bassline] + period / 2, synth.bass(rate), total, rate)
        + synth.hits(times + period / 2, synth.hat(rate, 0), total, rate)
    )
    scaled = signal * (0.8 / float(np.max(np.abs(signal))))
    return structure.measure(np.stack([scaled, scaled]).astype(np.float32), rate, Grid(bpm, lead, True, 0, 1), np.zeros(bars))


@pytest.mark.parametrize(
    ("silent", "fills", "hits"),
    [
        ((), (), (3.5,)),
        ((7,), (), (3.5,)),
        ((15,), (), (3.5,)),
        ((), (15,), (3.5,)),
        ((), (3, 7, 11, 15), (3.5,)),
        ((), (15,), (2.5, 3.5)),
        ((), (7,), (2.5, 3.5)),
    ],
    ids=[
        "steady kick",
        "a kickless bar mid-intro",
        "a kickless bar before the drop",
        "a fill before the drop",
        "a fill every four bars",
        "a two-hit fill before the drop",
        "a two-hit fill mid-intro",
    ],
)
def test_the_bassline_starts_on_the_drop_through_kick_drops_and_fills(
    silent: tuple[int, ...], fills: tuple[int, ...], hits: tuple[float, ...]
) -> None:
    found = groove(silent, fills, hits)
    assert found.intro_end == 16
    assert not any(found.bass(bar) for bar in range(16))


@pytest.mark.parametrize(
    ("levels", "typical", "expected"),
    [
        ([0, 0, 6, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0]),
        ([0, 6, 0, 6, 0, 6, 0], [0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0]),
        ([0, 4, 0, 4, 0, 4, 0], [0, 2, 0, 2, 0, 2, 0], [0, 0, 0, 0, 0, 0, 0]),
        ([0, 6, 0, 6, 0, 6, 0], [0, 9, 0, 9, 0, 9, 0], [0, 6, 0, 6, 0, 6, 0]),
    ],
    ids=["a lone kick fill", "a ghost kick every other bar", "an accent on a steady bassline", "a riff that rests every other bar"],
)
def test_flattens_loud_bars_unless_most_of_their_off_beats_rise_too(
    levels: list[float], typical: list[float], expected: list[float]
) -> None:
    assert structure.despiked(np.array(levels, dtype=np.float64), np.array(typical, dtype=np.float64)).tolist() == expected


def test_ghost_kicks_every_other_bar_do_not_hold_the_bassline_past_its_end() -> None:
    found = groove(fills=(49, 51, 53, 55, 57, 59, 61))
    assert found.outro_start == 48
    assert not any(found.bass(bar) for bar in range(48, 64))


def test_a_riff_that_rests_every_other_bar_is_one_bassline() -> None:
    found = groove(resting_until=32)
    assert found.intro_end == 16
    assert all(found.bass(bar) for bar in range(16, 47))


def test_a_loud_kick_alone_reads_as_full_low_end_but_not_as_a_bassline() -> None:
    _, found = made(64, 16, 16, ((32, 40),), 0.5, 0.35)
    assert min(found.low[2:14]) > -3.0
    assert max(found.bassline[2:14]) < BASSLINE_DB
    assert min(found.kick_gap[2:14]) > KICK_GAP_DB
    assert max(found.kick_gap[18:30]) < KICK_GAP_DB


def test_measures_absolute_band_levels_per_bar() -> None:
    track, _ = made(64, 16, 16, ((32, 40),), 0.5)
    measured = structure.band_levels(track.audio, track.rate, grid_for(track), 64)
    groove = np.mean(measured["low"][16:32])
    assert set(measured) == {"low", "mid", "high", "full", "bassline", "typical_bassline", "on_beat"}
    assert {len(values) for values in measured.values()} == {64}
    assert -7.0 < np.mean(measured["low"][:16]) - groove < -4.0
    assert np.max(measured["low"][32:40]) - groove < -20.0
    assert np.ptp(measured["high"][1:]) < 1.0


@pytest.mark.parametrize("late", [0.0, 0.013, 0.02])
def test_keeps_the_next_downbeat_out_of_a_quiet_bar_when_the_grid_runs_late(late: float) -> None:
    track, _ = made(64, 16, 16, ((32, 40),), 0.5)
    measured = structure.band_levels(track.audio, track.rate, Grid(track.bpm, track.bar_zero + late, True, 0, 1), 64)
    assert abs(measured["low"][39] - measured["low"][36]) < 1.0
    assert measured["low"][40] - measured["low"][36] > 20.0


@pytest.mark.parametrize("amplitude", [0.05, 0.2, 0.5])
def test_measures_k_weighted_loudness_per_bar(amplitude: float) -> None:
    grid = Grid(120.0, 0.0, True, 0, 1)
    tone = amplitude * np.sin(2 * np.pi * 997.0 * np.arange(16 * SAMPLE_RATE) / SAMPLE_RATE)
    stereo = np.stack([tone, tone]).astype(np.float32)
    per_bar = structure.loudness_per_bar(stereo, SAMPLE_RATE, grid, 8)
    reference = pyloudnorm.Meter(SAMPLE_RATE).integrated_loudness(stereo.T.astype(np.float64))
    assert per_bar[1:] == pytest.approx(np.full(7, reference), abs=0.05)
    assert structure.loudness_per_bar(stereo[:1], SAMPLE_RATE, grid, 8)[1:] == pytest.approx(per_bar[1:] - 3.01, abs=0.01)


@pytest.mark.parametrize(
    ("low", "expected"),
    [
        (dips((20, 26, -4.5)), [(20, 26, "bass_drop")]),
        (dips((20, 22, -10.0)), [(20, 22, "break")]),
        (dips((20, 30, -10.0)), [(20, 30, "breakdown")]),
        (dips((20, 24, -10.0), (16, 28, -4.5)), [(16, 20, "bass_drop"), (20, 24, "breakdown"), (24, 28, "bass_drop")]),
        (dips((20, 23, -10.0), (24, 27, -10.0)), [(20, 27, "breakdown")]),
        (dips((20, 21, -10.0)), []),
        (dips((20, 23, -4.5)), []),
        ([0.0 if bar % 2 == 0 else -15.0 for bar in range(BARS + 1)], []),
    ],
)
def test_reads_breakdowns_breaks_and_bass_drops(low: list[float], expected: list[tuple[int, int, str]]) -> None:
    found = described(low)
    assert (found.intro_end, found.outro_start) == (0, len(low))
    assert spans(found.sections) == expected


@pytest.mark.parametrize(
    ("low", "intro_end", "outro_start"),
    [
        (dips((0, 16, -5.0), (40, 48, -5.0)), 16, 40),
        (dips((0, 4, -5.0), (5, 16, -5.0), (40, 48, -5.0)), 16, 40),
        (dips((0, 16, -5.0), (17, 19, -5.0)), 16, BARS),
        (dips((0, 16, -5.0), (17, 20, -5.0)), 20, BARS),
        (dips((0, 16, -30.0), (36, 48, -12.0)), 16, 36),
        (dips(), 0, BARS),
    ],
)
def test_finds_intro_end_and_outro_start_with_six_of_eight_full_bars(low: list[float], intro_end: int, outro_start: int) -> None:
    found = described(low)
    assert (found.intro_end, found.outro_start) == (intro_end, outro_start)


def test_intro_waits_for_the_bassline_as_well_as_the_low_end() -> None:
    found = described(dips(), bassline=dips((0, 24, -20.0), (40, 48, -20.0)))
    assert (found.intro_end, found.outro_start) == (24, 40)
    assert [found.bass(bar) for bar in (0, 23, 24, 39, 40)] == [False, False, True, True, False]


def test_arrangement_also_waits_for_mids_and_highs() -> None:
    found = described(dips((0, 8, -5.0)), mid=dips((0, 24, -10.0)), high=dips((40, 48, -10.0)))
    assert (found.intro_end, found.arrangement_start, found.arrangement_end, found.outro_start) == (8, 24, 40, BARS)


def test_main_level_comes_from_audible_bars_only() -> None:
    quiet, thin, full = [-30.0] * 24, [-4.0] * 12, [0.0] * 12
    found = described(quiet + thin + full, full=[-40.0] * 24 + [-10.0] * 24)
    assert found.intro_end == 36
    assert found.low[24] == pytest.approx(-4.0)


@pytest.mark.parametrize("offset", [0, 2, 5])
def test_phrase_offset_follows_the_strongest_changes(offset: int) -> None:
    low = dips((0, 8 + offset, -8.0), (24 + offset, 32 + offset, -12.0), (48 + offset, 64, -8.0), bars=64)
    found = described(low, full=[-10.0] * 64)
    assert found.phrase_offset == offset
    assert found.intro_end == 8 + offset


def test_passes_loudness_and_vocal_through_per_bar() -> None:
    loudness, vocal = np.linspace(-20, -8, BARS), np.linspace(0, 1, BARS)
    found = structure.describe(levels(dips()), loudness, vocal)
    assert found.loudness == pytest.approx(tuple(loudness))
    assert found.vocal == pytest.approx(tuple(vocal))


@pytest.mark.parametrize(("loudness", "vocal"), [(BARS - 1, BARS), (BARS, BARS + 1)])
def test_rejects_per_bar_series_of_the_wrong_length(loudness: int, vocal: int) -> None:
    with pytest.raises(ValueError, match="expected 48 bars"):
        structure.describe(levels(dips()), np.zeros(loudness), np.zeros(vocal))


def test_keeps_the_harmonic_chroma_of_every_bar() -> None:
    _, found = made(BARS, 8, 8, (), 0.25)
    chroma = np.array(found.chroma)
    a_major = {0, 4, 7}
    assert chroma.shape == (BARS, 12)
    assert np.array(found.bass_chroma).shape == (BARS, 12)
    assert np.all(np.array(found.bass_chroma) <= chroma)
    assert all(set(np.argsort(row)[-3:].tolist()) == a_major for row in chroma[8:40])
    assert np.median(chroma[:8].sum(axis=1)) < 0.1 * chroma[8:40].sum(axis=1).min()


def test_returns_an_empty_structure_for_audio_shorter_than_a_bar() -> None:
    clip = np.zeros((2, SAMPLE_RATE), dtype=np.float32)
    empty = Structure(0, 0, 0, 0, 0, 0, (), (), (), (), (), ())
    assert structure.measure(clip, SAMPLE_RATE, Grid(120.0, 0.0, True, 0, 1), np.zeros(0)) == empty


def test_marks_bars_twelve_decibels_under_the_main_level_inaudible() -> None:
    full = np.array([-10.0, -10.0, -10.0, -21.0, -23.0, -60.0])
    assert structure.audible(full).tolist() == [True, True, True, True, False, False]
