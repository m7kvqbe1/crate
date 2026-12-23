import json
import re
from dataclasses import fields, replace
from pathlib import Path

import numpy as np
import pytest
import synth
from scipy.io import wavfile

from crate.mix import audio
from crate.mix.model import Analysis, Grid, Lane, MixOptions, Point, Section, Structure, Transition, TransitionCheck, decode, encode

UI_TYPES = Path(__file__).resolve().parent.parent / "ui" / "src" / "lib" / "types.ts"


def analysis() -> Analysis:
    structure = Structure(
        bars=4,
        intro_end=1,
        arrangement_start=1,
        arrangement_end=3,
        outro_start=3,
        phrase_offset=0,
        sections=(Section(2, 3, "break"),),
        low=(-8.0, 0.0, -9.0, -1.0),
        mid=(0.0, 0.0, 0.0, 0.0),
        high=(0.0, 0.0, 0.0, 0.0),
        loudness=(-14.0, -12.0, -13.0, -12.5),
        vocal=(0.0, 0.1, 0.9, 0.2),
    )
    return Analysis("/music/a.flac", 30.0, Grid(124.0, 0.25, True, 6.5, 0.8), structure, -11.2, 0.3)


TRANSITION = Transition(
    kind="blend",
    exit_bar=96,
    entry_bar=8,
    overlap_bars=16,
    gap_bars=0,
    swap_bar=8,
    outgoing=(Lane("fader", (Point(32, 1.0), Point(64, 0.0, "cosine"))),),
    incoming=(Lane("low", (Point(0, -80.0), Point(31.9, -80.0), Point(32, 0.0))),),
    reasons=("B's bass enters on the swap",),
    cost=1.5,
)


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        (Analysis, analysis()),
        (Analysis, replace(analysis(), grid=Grid(124.0, 0.25, True, 6.5, 0.8, ((10.0, 0.004), (70.0, -0.006)), (0, 1, 3)))),
        (Analysis, replace(analysis(), structure=replace(analysis().structure, chroma=tuple((0.5, *[0.0] * 11) for _ in range(4))))),
        (Transition, TRANSITION),
        (MixOptions, MixOptions(family="Techno", minutes=30)),
    ],
)
def test_round_trips_through_json(kind: type[Analysis | Transition | MixOptions], value: Analysis | Transition | MixOptions) -> None:
    assert decode(kind, json.loads(json.dumps(encode(value)))) == value


@pytest.mark.parametrize("field", ["warp", "kicks"])
def test_reads_grids_cached_without_timing_detail(field: str) -> None:
    data = encode(analysis())
    del data["grid"][field]
    assert getattr(decode(Analysis, data).grid, field) == ()


@pytest.mark.parametrize(
    ("steady", "residual_ms", "kicked_blocks", "settled"),
    [
        (True, 12.0, 0, True),
        (False, 18.0, 4, True),
        (False, 20.0, 4, True),
        (False, 18.0, 3, False),
        (False, 21.0, 10, False),
    ],
)
def test_a_near_steady_grid_counts_as_steady_when_the_kick_lines_up(
    steady: bool, residual_ms: float, kicked_blocks: int, settled: bool
) -> None:
    grid = Grid(120.0, 0.0, steady, residual_ms, 0.9, kicks=tuple(range(kicked_blocks)))
    assert grid.settled(80.0).steady is settled


def test_a_grid_with_no_length_never_settles() -> None:
    assert not Grid(120.0, 0.0, False, 18.0, 0.9).settled(0.0).steady


def test_kick_blocks_cover_whole_phrases() -> None:
    grid = Grid(120.0, 0.0, True, 5.0, 0.9, (), (1, 3))
    beats = np.array([-1, 0, 15, 16, 31, 32, 47, 48, 63, 64])
    assert grid.kicked(beats).tolist() == [False, False, False, True, True, False, False, True, True, False]


WARP = ((10.0, 0.004), (70.0, -0.006))


@pytest.mark.parametrize(
    ("seconds", "shift"), [(0.0, 0.004), (10.0, 0.004), (40.0, -0.001), (70.0, -0.006), (100.0, -0.006)]
)
def test_a_warp_bends_beat_times_by_the_interpolated_offset(seconds: float, shift: float) -> None:
    grid = Grid(120.0, 0.0, True, 5.0, 0.9, WARP)
    assert grid.time(seconds * 2) == pytest.approx(seconds + shift)
    assert grid.beat(seconds + shift) == pytest.approx(seconds * 2, abs=1e-4)


@pytest.mark.parametrize("warp", [(), WARP])
def test_beats_and_times_invert_each_other(warp: tuple[tuple[float, float], ...]) -> None:
    grid = Grid(124.0, 0.31, True, 5.0, 0.9, warp)
    beats = np.arange(-4.0, 400.0, 0.25)
    assert np.max(np.abs(grid.beats(grid.times(beats)) - beats)) < 1e-4


def test_an_unwarped_grid_is_a_straight_line() -> None:
    grid = Grid(124.0, 0.31, True, 5.0, 0.9)
    beats = np.arange(0.0, 500.0)
    assert np.array_equal(grid.times(beats), grid.bar_zero + beats * grid.period)


ANCHORS = ((0.0, 1.0), (16.0, 8.5), (32.0, 15.9))


@pytest.mark.parametrize("beat", [-8.0, 0.0, 5.0, 16.0, 24.0, 40.0])
def test_an_anchored_grid_follows_its_anchors_and_inverts(beat: float) -> None:
    grid = Grid(124.0, 0.0, False, 30.0, 0.9, anchors=ANCHORS)
    assert grid.beat(grid.time(beat)) == pytest.approx(beat)


def test_an_anchored_grid_carries_on_at_its_end_tempos() -> None:
    grid = Grid(124.0, 0.0, False, 30.0, 0.9, anchors=ANCHORS)
    assert (grid.time(8.0), grid.time(-16.0), grid.time(48.0)) == pytest.approx((4.75, -6.5, 23.3))


@pytest.mark.parametrize(("steady", "anchors", "gridded"), [(True, (), True), (False, ANCHORS, True), (False, (), False)])
def test_a_grid_goes_on_the_deck_when_steady_or_followed(steady: bool, anchors: tuple[tuple[float, float], ...], gridded: bool) -> None:
    assert Grid(124.0, 0.0, steady, 30.0, 0.9, anchors=anchors).gridded is gridded


def test_a_followed_grid_never_settles_into_a_steady_one() -> None:
    grid = Grid(120.0, 0.0, False, 18.0, 0.9, kicks=tuple(range(10)), anchors=ANCHORS)
    assert not grid.settled(80.0).steady


def test_grid_maps_bars_and_beats() -> None:
    grid = Grid(120.0, 0.5, True, 5.0, 0.9)
    assert (grid.period, grid.bar_seconds, grid.bar_time(2), grid.beat(1.5)) == (0.5, 2.0, 4.5, 2.0)
    assert grid.mixable
    assert not Grid(120.0, 0.5, True, 5.0, 0.2).mixable


def test_structure_reads_phrases_and_bass() -> None:
    structure = analysis().structure
    assert [structure.phrase_line(bar) for bar in (0, 4, 8, 16)] == [True, False, True, True]
    assert [structure.bass(bar) for bar in (-1, 0, 1, 2, 3, 4)] == [False, False, True, False, True, False]
    assert structure.basses(np.arange(-1, 5)).tolist() == [False, False, True, False, True, False]


def test_a_bar_needs_a_bassline_as_well_as_low_end_to_count_as_bass() -> None:
    plain = analysis().structure
    levels = tuple(-20.0 if bar in (1, 3) else 0.0 for bar in range(plain.bars))
    gaps = tuple(20.0 if bar == 1 else 5.0 for bar in range(plain.bars))
    kicked = replace(plain, bassline=levels, kick_gap=gaps)
    assert [kicked.bass(bar) for bar in (0, 1, 2, 3, 4)] == [False, False, False, True, False]
    assert kicked.basses(np.arange(5)).tolist() == [False, False, False, True, False]


def test_synthetic_track_puts_kicks_on_the_grid() -> None:
    made = synth.track(bpm=120.0, bars=8, intro=2, outro=2, breakdowns=((4, 5),))
    envelope = np.abs(made.audio[0])
    assert made.audio.shape[0] == 2
    assert envelope[int(made.beat_time(0) * made.rate) : int(made.beat_time(0) * made.rate) + 200].max() > 0.3
    assert envelope[int(made.bar_time(4) * made.rate) : int((made.bar_time(4) + 0.1) * made.rate)].max() < 0.3


def test_decodes_stereo_and_measures_loudness(tmp_path: Path) -> None:
    made = synth.track(bars=8, intro=2, outro=2, breakdowns=())
    path = tmp_path / "synth.wav"
    wavfile.write(path, made.rate, made.audio.T)
    decoded = audio.decode(str(path))
    assert decoded.shape == made.audio.shape
    assert np.allclose(decoded, made.audio, atol=1e-4)
    assert -20 < audio.integrated_lufs(decoded) < -5
    assert audio.true_peak_db(decoded) == pytest.approx(20 * np.log10(0.8), abs=1.0)


def ui_type(name: str) -> set[str]:
    body = re.search(rf"^export type {name} = \{{\n(.*?)^\}};", UI_TYPES.read_text(), re.M | re.S)
    assert body
    return set(re.findall(r"^  (\w+)\??:", body.group(1), re.M))


def test_the_interface_types_every_field_of_a_transition_check() -> None:
    assert ui_type("Check") == {item.name for item in fields(TransitionCheck) if item.repr}
