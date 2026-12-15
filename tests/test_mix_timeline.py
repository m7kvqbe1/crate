import numpy as np
import pytest

from crate_sort.mix import lanes, timeline
from crate_sort.mix.model import Analysis, Choice, Deck, Grid, Kind, Lane, Point, Structure, Transition

KINDS: list[tuple[Kind, int, int]] = [
    ("blend", 16, 0),
    ("long_blend", 32, 0),
    ("drop_swap", 24, 0),
    ("filter", 16, 0),
    ("drum_blend", 16, 0),
    ("echo_out", 0, 1),
    ("cut", 0, 0),
]
FADE_IN = Lane("fader", (Point(0.0, 0.0), Point(16.0, 1.0, "sine")))
FADE_OUT = Lane("fader", (Point(32.0, 1.0), Point(64.0, 0.0, "cosine")))
BASS_IN = Lane("low", (Point(0.0, -80.0), Point(31.9375, -80.0), Point(32.0, 0.0)))
BASS_OUT = Lane("low", (Point(31.9375, 0.0), Point(32.0, -80.0)))
CLOSING = (Lane("fader", (Point(-32.0, 1.0), Point(0.0, 0.0, "cosine"))),)


def deck(tempo: float, bars: int = 128) -> Deck:
    level = (0.0,) * bars
    shape = Structure(bars, 0, 0, bars, bars, 0, (), level, level, level, (-10.0,) * bars, level)
    grid = Grid(tempo, 0.1, True, 2.0, 0.9)
    choice = Choice(f"/{tempo}", None, None, "8A", tempo, "House", 0.5, 0.5, tempo, "build", "start", 200.0)
    return Deck(choice, Analysis(choice.path, bars * grid.bar_seconds, grid, shape, -10.0, -1.0), tempo, 0, 0.0)


def transition(
    kind: Kind,
    exit_bar: int,
    entry_bar: int,
    overlap: int,
    gap: int = 0,
    outgoing: tuple[Lane, ...] = (),
    incoming: tuple[Lane, ...] = (),
) -> Transition:
    return Transition(kind, exit_bar, entry_bar, overlap, gap, overlap // 2, outgoing, incoming, (), 0.0)


def ramp_seconds(count: int, before: float, after: float) -> float:
    return ((count + 1) * before + (count - 1) * after) / 2 if count else 0.0


@pytest.mark.parametrize(("kind", "overlap", "gap"), KINDS)
def test_places_two_decks_for_each_kind(kind: Kind, overlap: int, gap: int) -> None:
    made = timeline.build((deck(124.0), deck(125.0)), (transition(kind, 64, 8, overlap, gap),), 0, 96, ())
    first, second = made.placements
    origin = 4 * (64 - overlap)
    solo = second.end_beat - origin - 4 * (overlap + gap)
    expected = origin * 60 / 124 + ramp_seconds(4 * overlap, 60 / 124, 60 / 125) + 4 * gap * 60 / 124 + solo * 60 / 125
    start = origin + 4 * gap
    assert made.origins == (origin,)
    assert (first.first_bar, first.last_bar, first.start_beat, first.end_beat) == (0, 64, 0, 256)
    assert (second.first_bar, second.last_bar, second.start_beat, second.end_beat) == (8, 96, start, start + 352)
    assert (len(made.beat_seconds), len(made.clock)) == (second.end_beat, second.end_beat + 1)
    assert (made.seconds, made.clock[-1]) == pytest.approx((expected, expected), abs=1e-9)


@pytest.mark.parametrize(
    ("kinds", "first_bar"),
    [
        (("blend", "echo_out"), 0),
        (("drum_blend", "cut"), -2),
        (("long_blend", "drop_swap"), 4),
        (("echo_out", "filter"), 0),
        (("cut", "blend"), 0),
    ],
)
def test_chains_three_decks(kinds: tuple[Kind, Kind], first_bar: int) -> None:
    shapes = {kind: (overlap, gap) for kind, overlap, gap in KINDS}
    (one, gap_one), (two, gap_two) = shapes[kinds[0]], shapes[kinds[1]]
    second_origin = 8 + one + 40
    chain = (transition(kinds[0], 64, 8, one, gap_one), transition(kinds[1], second_origin + two, 4, two, gap_two))
    made = timeline.build((deck(122.0), deck(123.0), deck(124.0)), chain, first_bar, 100, CLOSING)
    _, b, c = made.placements
    origins = (4 * (64 - one - first_bar), 4 * (64 - one - first_bar) + 4 * gap_one + 4 * (second_origin - 8))
    assert made.origins == origins
    assert [(placement.start_beat, placement.end_beat) for placement in made.placements] == [
        (0, 4 * (64 - first_bar)),
        (origins[0] + 4 * gap_one, origins[1] + 4 * two),
        (origins[1] + 4 * gap_two, origins[1] + 4 * gap_two + 384),
    ]
    assert len(made.beat_seconds) == c.end_beat
    assert made.seconds == pytest.approx(float(np.sum(made.beat_seconds)))
    b_solo, c_solo = b.start_beat + 4 * one, c.start_beat + 4 * two
    assert made.beat_seconds[: origins[0]] == pytest.approx([60 / 122] * origins[0])
    assert made.beat_seconds[b_solo : origins[1]] == pytest.approx([60 / 123] * (origins[1] - b_solo))
    assert made.beat_seconds[c_solo:] == pytest.approx([60 / 124] * (c.end_beat - c_solo))


@pytest.mark.parametrize(("before", "after"), [(120.0, 126.0), (126.0, 120.0), (124.0, 124.0)])
def test_ramps_the_tempo_per_beat_through_the_overlap(before: float, after: float) -> None:
    made = timeline.build((deck(before), deck(after)), (transition("blend", 64, 8, 16),), 0, 96, ())
    origin = made.origins[0]
    window = np.array(made.beat_seconds[origin : origin + 64])
    start, end = 60 / before, 60 / after
    steps = np.arange(64)
    assert window == pytest.approx(((64 - steps) * start + steps * end) / 64)
    assert np.all(np.diff(window) * np.sign(end - start) >= 0)
    assert np.all((window >= min(start, end) - 1e-12) & (window <= max(start, end) + 1e-12))
    assert (made.beat_seconds[origin - 1], made.beat_seconds[origin + 64]) == pytest.approx((start, end))


def test_echo_gap_runs_at_the_outgoing_tempo() -> None:
    made = timeline.build((deck(122.0), deck(130.0)), (transition("echo_out", 64, 16, 0, 1),), 0, 96, ())
    origin = made.origins[0]
    assert made.placements[1].start_beat == origin + 4
    assert made.beat_seconds[origin - 1 : origin + 5] == pytest.approx([60 / 122] * 5 + [60 / 130])


def test_merges_each_decks_lanes_in_absolute_beats() -> None:
    first = transition("blend", 64, 8, 16, outgoing=(FADE_OUT, BASS_OUT), incoming=(FADE_IN, BASS_IN))
    second = transition("blend", 72, 0, 16, outgoing=(FADE_OUT, BASS_OUT), incoming=(FADE_IN, BASS_IN))
    made = timeline.build((deck(124.0), deck(124.0), deck(124.0)), (first, second), 0, 96, CLOSING)
    (one, two), (a, b, c) = made.origins, made.placements
    fader = lanes.find(b.lanes, "fader")
    assert made.origins == (192, 384)
    assert [lane.control for lane in b.lanes] == ["fader", "low"]
    assert [point.beat for point in lanes.find(a.lanes, "fader").points] == [one + 32, one + 64]
    assert [point.beat for point in fader.points] == [one, one + 16, two + 32, two + 64]
    assert [point.beat for point in lanes.find(b.lanes, "low").points] == [one, one + 31.9375, one + 32, two + 31.9375, two + 32]
    assert [point.beat for point in lanes.find(c.lanes, "fader").points] == [two, two + 16, c.end_beat - 32, c.end_beat]
    faded = lanes.evaluate(fader, "fader", np.array([one, one + 16, (one + two) / 2, two + 48, two + 64]))
    low = lanes.evaluate(lanes.find(b.lanes, "low"), "low", np.array([one + 16, one + 40, two + 40]))
    assert faded == pytest.approx([0.0, 1.0, 1.0, np.cos(np.pi / 4), 0.0])
    assert low == pytest.approx([-80.0, 0.0, -80.0])


@pytest.mark.parametrize(
    ("count", "chain", "first_bar", "last_bar", "message"),
    [
        (2, (), 0, 96, "one transition between each pair"),
        (3, (transition("blend", 64, 8, 16), transition("blend", 30, 8, 16)), 0, 96, "transition 2 starts before the previous"),
        (2, (transition("blend", 50, 8, 16),), 40, 96, "transition 1 starts before the first deck"),
        (2, (transition("blend", 64, 100, 16),), 0, 96, "deck 2 would end before it starts"),
        (2, (transition("blend", 64, 8, 16),), 0, 20, "deck 2 would end before the previous overlap has finished"),
        (2, (transition("blend", 64, 8, 16, 1),), 0, 96, "transition 1 needs an overlap or a gap"),
        (2, (transition("echo_out", 64, 8, 0, 1),), 70, 96, "deck 1 would end before it starts"),
    ],
)
def test_rejects_inconsistent_chains(
    count: int, chain: tuple[Transition, ...], first_bar: int, last_bar: int, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        timeline.build(tuple(deck(124.0) for _ in range(count)), chain, first_bar, last_bar, ())


def test_reads_seconds_at_fractional_beats() -> None:
    made = timeline.build((deck(120.0), deck(126.0)), (transition("blend", 64, 8, 16),), 0, 96, ())
    clock, total = made.clock, len(made.beat_seconds)
    beats = [0.0, 10.0, 200.5, total, total + 2.0, -1.0]
    expected = [0.0, clock[10], (clock[200] + clock[201]) / 2, clock[-1], clock[-1] + 2 * 60 / 126, -0.5]
    assert [timeline.seconds_at(made, beat) for beat in beats] == pytest.approx(expected)


@pytest.mark.parametrize(
    ("bpms", "targets", "linked", "expected"),
    [
        ([124.0, 124.5, 125.0], [124.0, 124.5, 125.0], [True, True], [124.0, 124.5, 125.0]),
        ([124.0, 126.0], [124.0, 126.0], [True], [124.25, 126.0]),
        ([126.0, 124.0], [126.0, 124.0], [True], [126.0, 124.25]),
        ([124.03], [124.03], [], [124.05]),
        ([124.025], [120.0], [], [124.0]),
        ([124.025], [128.0], [], [124.05]),
        ([124.0, 132.0], [124.0, 132.0], [False], [124.0, 132.0]),
        ([100.0, 125.0], [100.0, 125.0], [True], [106.0, 117.5]),
        ([], [], [], []),
    ],
)
def test_chooses_master_tempos(bpms: list[float], targets: list[float], linked: list[bool], expected: list[float]) -> None:
    assert timeline.tempos(bpms, targets, linked) == pytest.approx(expected)


@pytest.mark.parametrize(
    "bpms", [[120.0, 124.0, 128.0, 132.0], [128.0, 122.0, 126.5, 121.0, 125.0], [118.0, 118.0, 124.0, 124.0]]
)
def test_keeps_linked_steps_and_stretch_within_limits(bpms: list[float]) -> None:
    found = np.array(timeline.tempos(bpms, bpms, [True] * (len(bpms) - 1)))
    assert np.all(np.abs(found[1:] / found[:-1] - 1) <= timeline.MAX_STEP + 1e-9)
    assert np.all(np.abs(np.diff(found)) <= timeline.MAX_STEP_BPM + 1e-9)
    assert np.all(np.abs(found / np.array(bpms) - 1) <= timeline.MAX_STRETCH + 1e-9)
