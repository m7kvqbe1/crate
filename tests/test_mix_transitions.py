from dataclasses import replace

import numpy as np
import pytest

from crate.mix import lanes, qa, timeline, transitions
from crate.mix.lanes import NEUTRAL
from crate.mix.model import (
    OPEN_HIGHPASS,
    Analysis,
    Choice,
    Deck,
    Grid,
    Kind,
    Lane,
    Phase,
    Point,
    Section,
    Structure,
    Transition,
)
from crate.mix.transitions import EPS, Candidate, Pair

GROOVE_DB = 0.0
KICK_ONLY_DB = -5.0
EMPTY_DB = -20.0
OVERLAP_KINDS = ("blend", "long_blend", "drop_swap", "filter", "drum_blend")
SHAPES: dict[str, tuple[int, int]] = {
    "blend": (16, 8),
    "long_blend": (32, 16),
    "drop_swap": (24, 16),
    "filter": (16, 8),
    "drum_blend": (16, 16),
    "echo_out": (0, 1),
    "cut": (0, 0),
}
Ranges = tuple[tuple[int, int], ...]


def within(ranges: Ranges, bar: int) -> bool:
    return any(start <= bar < end for start, end in ranges)


def low_level(bar: int, bars: int, intro: int, outro: int, breaks: Ranges) -> float:
    if within(breaks, bar):
        return EMPTY_DB
    return KICK_ONLY_DB if bar < intro or bar >= bars - outro else GROOVE_DB


def structure(
    bars: int = 128,
    intro: int = 16,
    outro: int = 16,
    breaks: Ranges = (),
    vocals: Ranges = (),
    offset: int = 0,
    loudness: float = -10.0,
    mid: float = 0.0,
) -> Structure:
    return Structure(
        bars=bars,
        intro_end=intro,
        arrangement_start=intro,
        arrangement_end=bars - outro,
        outro_start=bars - outro,
        phrase_offset=offset,
        sections=tuple(Section(start, end, "breakdown") for start, end in breaks),
        low=tuple(low_level(bar, bars, intro, outro, breaks) for bar in range(bars)),
        mid=(mid,) * bars,
        high=(0.0,) * bars,
        loudness=(loudness,) * bars,
        vocal=tuple(0.9 if within(vocals, bar) else 0.1 for bar in range(bars)),
    )


def deck(
    shape: Structure,
    bpm: float = 124.0,
    tempo: float | None = None,
    steady: bool = True,
    confidence: float = 0.9,
    key: str | None = "8A",
    phase: Phase = "build",
    family: str = "House",
    gain: float = 0.0,
    slot: int = 72,
    bar_zero: float = 0.1,
) -> Deck:
    grid = Grid(bpm, bar_zero, steady, 3.0, confidence)
    path = f"/{family}/{bpm}/{shape.bars}"
    choice = Choice(path, "Artist", "Title", key, bpm, family, 0.5, 0.5, bpm, phase, "start", slot * grid.bar_seconds)
    return Deck(choice, Analysis(path, bar_zero + shape.bars * grid.bar_seconds, grid, shape, -10.0, -1.0), tempo or bpm, 0, gain)


def planned(a: Deck, b: Deck, carry: int = 64, stems: bool = True, seed: int = 0, previous: Kind | None = None) -> Transition:
    return transitions.plan(a, b, 0, 0, carry, previous, stems, np.random.default_rng(seed))


def pair(a: Deck, b: Deck, solo_from: int = 0, stems: bool = True) -> Pair:
    return Pair(a, b, 0, solo_from, 64, None, stems, transitions.key_score(a, b))


def by_control(found: tuple[Lane, ...]) -> dict[str, tuple[Point, ...]]:
    return {lane.control: lane.points for lane in found}


def lane_points(*points: tuple[float, float] | tuple[float, float, str]) -> tuple[Point, ...]:
    return tuple(Point(*point) for point in points)


EXACT = [
    (
        "blend",
        {},
        {
            "low": lane_points((32 - EPS, 0.0), (32, -80.0)),
            "mid": lane_points((16, 0.0), (32, -6.0), (48, -12.0)),
            "high": lane_points((16, 0.0), (32, -6.0)),
            "fader": lane_points((48, 1.0), (64, 0.0, "cosine")),
        },
        {
            "fader": lane_points((0, 0.0), (16, 1.0, "sine")),
            "low": lane_points((0, -80.0), (32 - EPS, -80.0), (32, 0.0)),
            "mid": lane_points((0, -12.0), (32, 0.0)),
            "high": lane_points((0, -12.0), (32, 0.0)),
        },
    ),
    (
        "long_blend",
        {},
        {
            "high": lane_points((0, 0.0), (64, -6.0)),
            "low": lane_points((64 - EPS, 0.0), (64, -80.0)),
            "mid": lane_points((0, 0.0), (64, -6.0), (96, -6.0), (128, -27.0)),
            "fader": lane_points((96, 1.0), (128, 0.0, "cosine")),
        },
        {
            "fader": lane_points((0, 0.0), (4, 1.0, "sine")),
            "low": lane_points((0, -80.0), (64 - EPS, -80.0), (64, 0.0)),
            "mid": lane_points((0, -12.0), (64, 0.0)),
            "high": lane_points((0, -6.0), (64, 0.0)),
        },
    ),
    (
        "drop_swap",
        {"breakdown_bars": 8},
        {
            "low": lane_points((32 - EPS, 0.0), (32, -80.0)),
            "highpass": lane_points((48, 20.0), (64, 400.0, "log")),
            "fader": lane_points((64, 1.0), (96, 0.0, "cosine")),
        },
        {
            "fader": lane_points((0, 0.0), (16, 1.0, "sine")),
            "low": lane_points((0, -80.0), (64 - EPS, -80.0), (64, 0.0)),
            "mid": lane_points((0, -6.0), (32, 0.0)),
            "high": lane_points((0, -12.0), (32, 0.0)),
        },
    ),
    (
        "filter",
        {},
        {
            "highpass": lane_points((32 - EPS, 20.0), (32, 200.0), (64, 2000.0, "log")),
            "mid": lane_points((16, 0.0), (32, -6.0), (48, -12.0)),
            "high": lane_points((16, 0.0), (32, -6.0), (48, -12.0)),
            "fader": lane_points((32, 1.0), (64, 0.0, "cosine")),
        },
        {
            "highpass": lane_points((0, 1000.0), (32 - EPS, 200.0, "log"), (32, 20.0)),
            "mid": lane_points((0, -12.0), (32, 0.0)),
            "high": lane_points((0, -12.0), (32, 0.0)),
            "fader": lane_points((0, 0.0), (16, 1.0, "sine")),
        },
    ),
    (
        "drum_blend",
        {},
        {"fader": lane_points((0, 1.0), (64, 0.0, "cosine"))},
        {"fader": lane_points((0, 0.0), (64, 1.0, "sine"))},
    ),
    (
        "drum_blend",
        {"bass_bar": 8},
        {"fader": lane_points((0, 1.0), (64, 0.0, "cosine"))},
        {"fader": lane_points((0, 0.0), (64, 1.0, "sine")), "low": lane_points((0, -80.0), (32 - EPS, -80.0), (32, 0.0))},
    ),
    ("echo_out", {}, {"echo": lane_points((-1, 0.0), (-1 + EPS, 1.0), (-EPS, 1.0), (0, 0.0))}, {}),
    ("cut", {}, {}, {}),
]


@pytest.mark.parametrize(("kind", "options", "outgoing", "incoming"), EXACT)
def test_recipes_write_the_exact_lanes(
    kind: Kind, options: dict[str, int], outgoing: dict[str, tuple[Point, ...]], incoming: dict[str, tuple[Point, ...]]
) -> None:
    found = transitions.recipe(kind, *SHAPES[kind], **options)
    assert (by_control(found[0]), by_control(found[1])) == (outgoing, incoming)


@pytest.mark.parametrize("kind", ["blend", "long_blend"])
def test_never_plays_two_basslines(kind: Kind) -> None:
    overlap, swap = SHAPES[kind]
    outgoing, incoming = transitions.recipe(kind, overlap, swap)
    beats = np.arange(-8.0, 4 * overlap + 8.0, 1 / 256)
    a_low = lanes.evaluate(lanes.find(outgoing, "low"), "low", beats)
    b_low = lanes.evaluate(lanes.find(incoming, "low"), "low", beats)
    per_beat = np.floor(beats)
    doubled = {beat for beat, a, b in zip(per_beat, a_low > -6, b_low > -6) if a and b}
    assert doubled == set()
    assert np.mean((a_low <= -6) & (b_low <= -6)) * len(beats) / 256 <= EPS
    assert (a_low[0], b_low[0], a_low[-1], b_low[-1]) == (0.0, -80.0, -80.0, 0.0)


def fade_errors(lane: Lane) -> list[float]:
    x = np.linspace(0.0, 1.0, 17)
    return [
        float(
            np.max(
                np.abs(
                    lanes.evaluate(lane, "fader", start.beat + x * (end.beat - start.beat))
                    - (np.sin(np.pi / 2 * x) if end.value > start.value else np.cos(np.pi / 2 * x))
                )
            )
        )
        for start, end in zip(lane.points, lane.points[1:])
        if start.value != end.value
    ]


@pytest.mark.parametrize("kind", OVERLAP_KINDS)
def test_fades_are_equal_power(kind: Kind) -> None:
    outgoing, incoming = transitions.recipe(kind, *SHAPES[kind], breakdown_bars=8)
    faders = [lanes.find(outgoing, "fader"), lanes.find(incoming, "fader"), *transitions.closing_lanes(deck(structure()), 128)]
    errors = [error for lane in faders for error in fade_errors(lane)]
    assert len(errors) == 3
    assert max(errors) < 1e-9


def test_drum_blend_keeps_constant_power() -> None:
    outgoing, incoming = transitions.recipe("drum_blend", 16, 16)
    beats = np.linspace(-4.0, 68.0, 289)
    power = lanes.evaluate(outgoing[0], "fader", beats) ** 2 + lanes.evaluate(incoming[0], "fader", beats) ** 2
    assert power == pytest.approx(np.ones_like(beats))


@pytest.mark.parametrize("kind", list(SHAPES))
@pytest.mark.parametrize("trim_db", [0.0, -2.5, 3.0])
def test_incoming_lanes_end_neutral_and_outgoing_lanes_start_neutral(kind: Kind, trim_db: float) -> None:
    outgoing, incoming = transitions.recipe(kind, *SHAPES[kind], trim_db=trim_db, breakdown_bars=8, bass_bar=12, vocal=True)
    ends = {lane.control: float(lanes.evaluate(lane, lane.control, np.array([1e4]))[0]) for lane in incoming}
    starts = {lane.control: float(lanes.evaluate(lane, lane.control, np.array([-1e4]))[0]) for lane in outgoing}
    assert ends == {control: NEUTRAL[control] for control in ends}
    assert starts == {control: NEUTRAL[control] for control in starts}
    assert all(np.all(np.diff([point.beat for point in lane.points]) >= EPS) for lane in (*outgoing, *incoming))


@pytest.mark.parametrize(
    ("kind", "trim_db", "points"),
    [
        ("blend", 3.0, lane_points((0, 3.0), (64, 3.0), (112, 0.0))),
        ("long_blend", -2.0, lane_points((0, -2.0), (128, -2.0), (160, 0.0))),
        ("blend", 0.5, lane_points((0, 0.5), (64, 0.5), (72, 0.0))),
        ("blend", 0.4, None),
        ("cut", 2.0, None),
    ],
)
def test_trim_glides_back_at_a_quarter_db_per_bar(kind: Kind, trim_db: float, points: tuple[Point, ...] | None) -> None:
    trim = lanes.find(transitions.recipe(kind, *SHAPES[kind], trim_db=trim_db)[1], "trim")
    assert (trim.points if trim else None) == points


@pytest.mark.parametrize(
    ("a_loudness", "b_loudness", "a_gain", "b_gain", "expected"),
    [
        (-8.0, -16.0, 0.0, 0.0, 3.0),
        (-16.0, -8.0, 0.0, 0.0, -3.0),
        (-10.0, -11.0, 0.0, 0.0, 1.0),
        (-10.0, -10.3, 0.0, 0.0, 0.3),
        (-12.0, -10.0, 4.0, 0.0, 2.0),
    ],
)
def test_trim_matches_section_loudness_within_three_db(
    a_loudness: float, b_loudness: float, a_gain: float, b_gain: float, expected: float
) -> None:
    a = deck(structure(loudness=a_loudness), gain=a_gain)
    b = deck(structure(loudness=b_loudness), gain=b_gain)
    found = planned(a, b)
    trim = lanes.find(found.incoming, "trim")
    assert transitions.trim(Candidate("blend", 56, 8, 16, 8), pair(a, b)) == pytest.approx(expected)
    assert (trim.points[0].value if trim else 0.0, trim.points[-1].beat if trim else None) == (
        pytest.approx(expected if abs(expected) >= 0.5 else 0.0),
        4 * found.overlap_bars + 16 * abs(expected) if abs(expected) >= 0.5 else None,
    )


def shaped(spans: dict[range, float]) -> Structure:
    levels = tuple(next((level for bars, level in spans.items() if bar in bars), -20.0) for bar in range(128))
    return replace(structure(loudness=-20.0), loudness=levels)


@pytest.mark.parametrize(
    ("outgoing", "incoming", "candidate", "expected"),
    [
        ({}, {range(0, 8): -26.0}, Candidate("blend", 56, 0, 16, 8), 0.0),
        ({range(56, 60): -12.0}, {}, Candidate("blend", 56, 0, 16, 8), 0.0),
        ({}, {range(8, 12): -18.0}, Candidate("blend", 56, 0, 16, 8), -2.0),
        ({range(60, 64): -23.0}, {}, Candidate("blend", 56, 0, 16, 8), -3.0),
        ({range(52, 56): -21.0}, {range(0, 4): -20.5}, Candidate("echo_out", 56, 0, 8, 0), -0.5),
        ({range(68, 72): -19.0}, {range(16, 20): -20.0}, Candidate("drum_blend", 56, 0, 16, 16), 1.0),
        ({range(60, 64): -26.0}, {}, Candidate("drop_swap", 56, 0, 16, 8), 0.0),
    ],
)
def test_trim_levels_the_outgoing_before_the_swap_with_the_incoming_after_it(
    outgoing: dict[range, float], incoming: dict[range, float], candidate: Candidate, expected: float
) -> None:
    assert transitions.trim(candidate, pair(deck(shaped(outgoing)), deck(shaped(incoming)))) == pytest.approx(expected)


ALL_KINDS = {"blend", "long_blend", "drop_swap", "filter", "drum_blend", "echo_out", "cut"}
STOP_KINDS = {"echo_out", "cut"}
BROKEN = ((40, 44), (64, 68), (88, 92), (112, 116), (136, 140), (160, 164))
BASS_OUTRO = replace(structure(192), low=(GROOVE_DB,) * 192)


@pytest.mark.parametrize(
    ("outgoing", "incoming", "a_options", "b_options", "solo_from", "kinds"),
    [
        (structure(192, breaks=((120, 128),)), structure(), {}, {}, 0, ALL_KINDS),
        (structure(192, breaks=((120, 128),)), structure(), {"steady": False}, {}, 0, STOP_KINDS),
        (structure(192, breaks=((120, 128),)), structure(), {}, {"steady": False}, 0, STOP_KINDS),
        (structure(192, breaks=((120, 128),)), structure(), {}, {"tempo": 124.0 * 1.03}, 0, STOP_KINDS),
        (structure(192, breaks=((120, 128),)), structure(), {}, {"tempo": 124.0 * 1.02}, 0, ALL_KINDS),
        (structure(192), structure(), {}, {}, 0, ALL_KINDS - {"drop_swap"}),
        (structure(192, outro=0), structure(intro=0), {}, {}, 0, ALL_KINDS - {"drop_swap", "drum_blend", "long_blend"}),
        (BASS_OUTRO, structure(intro=0), {}, {}, 0, ALL_KINDS - {"drop_swap", "drum_blend", "long_blend"}),
        (structure(192, breaks=BROKEN), structure(), {}, {}, 0, ALL_KINDS),
        (structure(192, breaks=((120, 128),)), structure(), {}, {}, 100, ALL_KINDS - {"drop_swap"}),
        (structure(192, breaks=((120, 128),)), structure(44, intro=8, outro=4), {}, {}, 0, STOP_KINDS),
    ],
)
def test_gates_candidate_kinds(
    outgoing: Structure,
    incoming: Structure,
    a_options: dict[str, object],
    b_options: dict[str, object],
    solo_from: int,
    kinds: set[str],
) -> None:
    a, b = deck(outgoing, **a_options), deck(incoming, **b_options)
    found = transitions.candidates(pair(a, b, solo_from))
    assert {candidate.kind for candidate in found} == kinds
    assert all(candidate.entry + candidate.overlap + transitions.KEEP_BARS <= incoming.bars for candidate in found)
    assert all(candidate.exit <= outgoing.bars and candidate.origin >= solo_from + 16 for candidate in found)


@pytest.mark.parametrize(
    ("incoming", "drop", "lead"),
    [(structure(), 16, 16), (structure(160, intro=4, breaks=((24, 32),)), 32, 16), (structure(intro=12), 12, 12)],
)
def test_drop_swap_lines_up_both_drops(incoming: Structure, drop: int, lead: int) -> None:
    a = deck(structure(192, breaks=((120, 128),)))
    found = planned(a, deck(incoming, phase="peak"), carry=128)
    origin = found.exit_bar - found.overlap_bars
    assert (found.kind, found.swap_bar, found.overlap_bars) == ("drop_swap", lead, lead + 8)
    assert (origin + found.swap_bar, found.entry_bar + found.swap_bar) == (128, drop)
    assert lanes.find(found.outgoing, "low").points == lane_points((4 * (lead - 8) - EPS, 0.0), (4 * (lead - 8), -80.0))
    assert lanes.find(found.incoming, "low").points[-1] == Point(4.0 * lead, 0.0)
    assert "drops swapped at peak time" in found.reasons


@pytest.mark.parametrize("intro", [8, 16, 24])
def test_lands_bs_bass_on_the_swap(intro: int) -> None:
    found = planned(deck(structure()), deck(structure(intro=intro)))
    assert found.entry_bar + found.swap_bar == intro
    assert found.exit_bar - found.overlap_bars + found.swap_bar == 64
    assert "B's bass drops on the swap" in found.reasons


@pytest.mark.parametrize("seed", range(8))
def test_blends_into_a_track_that_opens_with_bass(seed: int) -> None:
    found = planned(deck(structure()), deck(structure(intro=0)), seed=seed)
    assert (found.kind, found.exit_bar) == ("blend", 72)


@pytest.mark.parametrize("seed", range(4))
def test_keeps_the_blend_short_into_a_full_track_when_as_outro_falls_in_a_long_tail(seed: int) -> None:
    found = planned(deck(structure(outro=52)), deck(structure(intro=0)), seed=seed)
    assert found.kind == "blend"


@pytest.mark.parametrize("seed", range(8))
def test_blends_long_over_bs_intro(seed: int) -> None:
    found = planned(deck(structure()), deck(structure(intro=16)), seed=seed)
    assert (found.kind, found.entry_bar + found.swap_bar) == ("long_blend", 16)


@pytest.mark.parametrize(
    ("kind", "entry", "intro", "busy"), [("blend", 8, 16, 0.0), ("long_blend", 0, 16, 0.0), ("blend", 0, 0, 0.8), ("long_blend", 0, 0, 1.6)]
)
def test_busy_counts_bars_before_the_swap_where_b_is_already_full(kind: Kind, entry: int, intro: int, busy: float) -> None:
    overlap, swap = SHAPES[kind]
    candidate = Candidate(kind, 64 - swap, entry, overlap, swap)
    assert transitions.costs(candidate, pair(deck(structure()), deck(structure(intro=intro))))["busy"] == pytest.approx(busy)


@pytest.mark.parametrize(
    ("kind", "entry", "gap", "intro", "bonus"),
    [
        ("echo_out", 0, 1, 0, 0.0),
        ("cut", 0, 0, 0, 0.0),
        ("cut", 4, 0, 4, 0.0),
        ("echo_out", 16, 1, 16, -2.0),
        ("cut", 16, 0, 16, -2.0),
        ("blend", 8, 0, 16, -2.0),
        ("blend", 9, 0, 16, -1.0),
        ("blend", 0, 0, 0, 0.0),
    ],
)
def test_only_bs_drop_earns_the_landing_bonus(kind: Kind, entry: int, gap: int, intro: int, bonus: float) -> None:
    overlap, swap = SHAPES[kind]
    candidate = Candidate(kind, 64, entry, overlap, swap, gap)
    assert transitions.costs(candidate, pair(deck(structure()), deck(structure(intro=intro))))["landing"] == bonus


@pytest.mark.parametrize("intro", [0, 16])
def test_breaks_cut_or_echo_out_into_b(intro: int) -> None:
    a = deck(structure(), family="Electro & Breaks")
    found = planned(a, deck(structure(intro=intro), family="Electro & Breaks"))
    assert (found.kind in STOP_KINDS, found.entry_bar, found.exit_bar) == (True, intro, 64)


@pytest.mark.parametrize(("stems", "lane"), [(True, Lane("vocal", lane_points((28, 1.0), (32, 0.0)))), (False, None)])
def test_vocal_clash_adds_the_vocal_lane_only_with_stems(stems: bool, lane: Lane | None) -> None:
    a = deck(structure(vocals=((0, 128),)))
    b = deck(structure(intro=8, vocals=((8, 128),)))
    found = planned(a, b, stems=stems)
    assert lanes.find(found.outgoing, "vocal") == lane
    assert (found.kind, found.swap_bar) == ("blend", 8) or not stems


@pytest.mark.parametrize(
    ("stems", "lane"), [(True, Lane("vocal", lane_points((0, 0.0), (28, 0.0), (32, 1.0)))), (False, None)]
)
def test_holds_back_the_incoming_vocal_until_the_swap_only_with_stems(stems: bool, lane: Lane | None) -> None:
    a = deck(structure(vocals=((0, 128),)))
    b = deck(structure(intro=8, vocals=((0, 128),)))
    found = planned(a, b, stems=stems)
    assert lanes.find(found.incoming, "vocal") == (lane if found.overlap_bars else None)
    assert found.kind != "echo_out" or not stems


@pytest.mark.parametrize(("stems", "cost"), [(True, 0.05 * 16), (False, 0.75 * 8 + 0.4 * 8)])
def test_vocal_clashes_cost_little_once_stems_can_hand_them_over(stems: bool, cost: float) -> None:
    a = deck(structure(vocals=((0, 128),)))
    b = deck(structure(intro=8, vocals=((0, 128),)))
    pair = transitions.Pair(a, b, 0, 0, 64, None, stems, 1.0)
    assert transitions.vocal_cost(Candidate("blend", 56, 0, 16, 8), pair) == pytest.approx(cost)


@pytest.mark.parametrize(
    ("a_options", "b_options", "reason"),
    [
        ({"steady": False}, {}, "unsteady beat grid"),
        ({}, {"steady": False}, "unsteady beat grid"),
        ({}, {"tempo": 128.0}, "tempos 3.2% apart"),
    ],
)
def test_unsteady_or_distant_tempos_force_echo_out_or_cut(
    a_options: dict[str, object], b_options: dict[str, object], reason: str
) -> None:
    found = planned(deck(structure(), **a_options), deck(structure(), **b_options))
    assert (found.kind in STOP_KINDS, found.overlap_bars, found.incoming) == (True, 0, ())
    assert found.reasons[0] == reason
    assert found.gap_bars == (1 if found.kind == "echo_out" else 0)


@pytest.mark.parametrize(
    ("outgoing", "incoming", "candidate", "bar"),
    [
        (structure(outro=13), structure(intro=0), Candidate("drum_blend", 112, 0, 16, 16), 4),
        (structure(), structure(intro=8), Candidate("drum_blend", 56, 0, 16, 16), 16),
        (structure(), structure(intro=16), Candidate("drum_blend", 56, 0, 16, 16), None),
        (structure(), structure(intro=8), Candidate("blend", 56, 0, 16, 8), None),
    ],
)
def test_drum_blend_holds_bs_bass_until_as_bass_ends(
    outgoing: Structure, incoming: Structure, candidate: Candidate, bar: int | None
) -> None:
    assert transitions.bass_bar(candidate, pair(deck(outgoing), deck(incoming))) == bar


@pytest.mark.parametrize(("kind", "origin", "cost"), [("blend", 56, 0.0), ("long_blend", 48, 0.0), ("blend", 64, 1.0), ("cut", 64, 0.0)])
def test_length_counts_the_bars_a_carries_the_bass_up_to_the_swap(kind: Kind, origin: int, cost: float) -> None:
    overlap, swap = SHAPES[kind]
    candidate = Candidate(kind, origin, 16, overlap, swap)
    assert transitions.costs(candidate, pair(deck(structure()), deck(structure(intro=32))))["length"] == cost


@pytest.mark.parametrize(("previous", "carry"), [(None, 64), ("blend", 56)])
def test_a_deck_carries_the_bass_for_its_slot_less_half_of_each_planned_overlap(previous: Kind | None, carry: int) -> None:
    assert transitions.carry_bars(deck(structure(), slot=72), previous is not None) == carry


@pytest.mark.parametrize(
    ("a_breaks", "b_breaks", "allowed"), [((), (), True), (((60, 64),), (), True), (((68, 72),), (), True), ((), ((20, 24),), False)]
)
def test_a_long_blend_needs_bs_bass_from_the_swap_but_not_as_after_it(a_breaks: Ranges, b_breaks: Ranges, allowed: bool) -> None:
    a, b = deck(structure(192, breaks=a_breaks)), deck(structure(intro=16, breaks=b_breaks))
    assert transitions.allowed(Candidate("long_blend", 48, 0, 32, 16), pair(a, b)) == allowed


@pytest.mark.parametrize(("family", "cost"), [("House", -0.5), ("Techno", -0.5), ("Electro & Breaks", 0.5)])
def test_long_blends_are_preferred_for_house_and_techno(family: str, cost: float) -> None:
    a, b = deck(structure(192), family=family), deck(structure(intro=16), family=family)
    assert transitions.costs(Candidate("long_blend", 48, 0, 32, 16), pair(a, b))["kind"] == cost


@pytest.mark.parametrize(
    ("family", "note"), [("House", "long blend suits house and techno"), ("Electro & Breaks", "long blend outside house and techno")]
)
def test_explains_a_long_blend_by_family(family: str, note: str) -> None:
    candidate = Candidate("long_blend", 48, 0, 32, 16)
    assert transitions.kind_note(candidate, -0.5 if family == "House" else 0.5) == note


@pytest.mark.parametrize(("entry", "missing"), [(0, 16), (8, 8), (16, 0)])
def test_salience_counts_bs_bassless_bars_over_sixteen_bars_after_the_swap(entry: int, missing: int) -> None:
    candidate = Candidate("blend", 56, entry, 16, 8)
    assert transitions.costs(candidate, pair(deck(structure()), deck(structure(intro=24))))["salience"] == missing


def with_bassline(shape: Structure, levels: np.ndarray) -> Structure:
    return replace(shape, bassline=tuple(levels.tolist()), kick_gap=(20.0,) * shape.bars)


def building(bars: int = 128) -> Structure:
    return with_bassline(structure(bars), np.select([np.arange(bars) < 16, np.arange(bars) < 28], [-30.0, -5.0], 0.0))


@pytest.mark.parametrize(("lead_db", "entry", "thin"), [(0.0, 8, 6.0), (0.0, 20, 0.0), (-5.0, 8, 0.0)])
def test_charges_bars_where_bs_bass_is_still_building_after_the_swap(lead_db: float, entry: int, thin: float) -> None:
    outgoing = with_bassline(structure(192), np.where((np.arange(192) >= 60) & (np.arange(192) < 64), lead_db, 0.0))
    candidate = Candidate("blend", 56, entry, 16, 8)
    assert transitions.costs(candidate, pair(deck(outgoing), deck(building())))["thin"] == thin


def test_key_clashes_cost_more_the_longer_both_decks_play() -> None:
    a, b = deck(structure(192), key="8A"), deck(structure(), key="3A")
    short = transitions.costs(Candidate("blend", 56, 0, 16, 8), pair(a, b))["key"]
    long = transitions.costs(Candidate("long_blend", 48, 0, 32, 16), pair(a, b))["key"]
    assert long == pytest.approx(2 * short)


def triad(root: int, third: int = 4) -> np.ndarray:
    return np.isin(np.arange(12), [root % 12, (root + third) % 12, (root + 7) % 12]).astype(np.float64)


PROGRESSION = 2.0 * triad(0) + triad(5) + triad(7) + triad(9, third=3)


def voiced(shape: Structure, tonic: int, drums: float = 0.0) -> Structure:
    return replace(shape, chroma=(tuple((np.roll(PROGRESSION, tonic) + drums).tolist()),) * shape.bars)


@pytest.mark.parametrize(
    ("b_tonic", "drums", "a_key", "b_key", "clashes"),
    [(0, 0.0, "8A", "3A", False), (7, 0.0, "8A", "3A", False), (1, 0.0, "8A", "8A", True), (1, 2.0, "8A", "8A", True)],
    ids=[
        "tags clash but the notes agree",
        "a fifth apart",
        "tags agree but the notes are a semitone apart",
        "a semitone apart under heavy drums",
    ],
)
def test_key_cost_follows_the_notes_of_the_bars_both_decks_play(b_tonic: int, drums: float, a_key: str, b_key: str, clashes: bool) -> None:
    a, b = deck(voiced(structure(192), 0), key=a_key), deck(voiced(structure(), b_tonic, drums), key=b_key)
    assert (transitions.costs(Candidate("blend", 56, 0, 16, 8), pair(a, b))["key"] > 0.0) == clashes


@pytest.mark.parametrize("kind", OVERLAP_KINDS)
def test_every_overlapping_kind_pays_the_full_clash_its_notes_predict(kind: Kind) -> None:
    a, b = deck(voiced(structure(192), 0)), deck(voiced(structure(), 1))
    overlap, swap = SHAPES[kind]
    candidate, found = Candidate(kind, 56, 0, overlap, swap), pair(a, b)
    clash, heard = transitions.predicted_clash(candidate, found)
    expected = transitions.CLASH_WEIGHT * max(0.0, clash - transitions.CLASH_FLOOR) * heard / transitions.DRUM_OVERLAP
    assert expected > 0.0
    assert transitions.costs(candidate, found)["key"] == pytest.approx(expected)


@pytest.mark.parametrize("seed", range(4))
def test_does_not_reach_for_a_filter_when_only_the_key_tags_clash(seed: int) -> None:
    a, b = deck(voiced(structure(192), 0), key="8A"), deck(voiced(structure(), 0), key="3A")
    assert planned(a, b, seed=seed).kind != "filter"


def bass_only(shape: Structure) -> Structure:
    rows = (tuple(PROGRESSION.tolist()),) * shape.bars
    return replace(shape, chroma=rows, bass_chroma=rows)


@pytest.mark.parametrize(
    ("outgoing", "incoming", "candidate", "side", "killed"),
    [
        (structure(192), structure(), Candidate("blend", 56, 0, 16, 8), 0, range(8, 16)),
        (structure(192), structure(), Candidate("blend", 56, 0, 16, 8), 1, range(0, 8)),
        (structure(192), structure(), Candidate("long_blend", 48, 0, 32, 16), 1, range(0, 16)),
        (structure(outro=13), structure(intro=0), Candidate("drum_blend", 112, 0, 16, 16), 1, range(0, 4)),
    ],
    ids=["A after the swap", "B before the swap", "B before a long blend's swap", "B under A's bass in a drum blend"],
)
def test_predicts_each_deck_without_the_bass_notes_its_low_kill_removes(
    outgoing: Structure, incoming: Structure, candidate: Candidate, side: int, killed: range
) -> None:
    found = transitions.heard(candidate, pair(deck(bass_only(outgoing)), deck(bass_only(incoming))))[side]
    kept = [bar for bar in range(candidate.overlap) if bar not in killed]
    assert not found[list(killed)].any()
    assert found[kept].sum(axis=1).min() > 0.0


@pytest.mark.parametrize("seed", range(4))
def test_never_plans_an_overlap_whose_notes_are_predicted_to_clash_as_badly_as_qa_calls_poor(seed: int) -> None:
    a, b = deck(voiced(structure(192), 0)), deck(voiced(structure(), 1))
    found = planned(a, b, seed=seed)
    chosen = Candidate(found.kind, found.exit_bar - found.overlap_bars, found.entry_bar, found.overlap_bars, found.swap_bar, found.gap_bars)
    predicted = transitions.predicted_clash(chosen, pair(a, b))
    assert predicted is None or predicted[0] <= qa.LIMITS["fair"].key_clash


def test_reads_a_shifted_deck_in_its_new_key() -> None:
    a = deck(voiced(structure(192), 0))
    b = replace(deck(voiced(structure(), 1)), shift=-1)
    assert transitions.costs(Candidate("blend", 56, 0, 16, 8), pair(a, b))["key"] == 0.0


def test_note_clashes_cost_more_the_longer_both_decks_are_heard() -> None:
    a, b = deck(voiced(structure(192), 0)), deck(voiced(structure(), 1))
    short = transitions.costs(Candidate("blend", 56, 0, 16, 8), pair(a, b))["key"]
    long = transitions.costs(Candidate("long_blend", 48, 0, 32, 16), pair(a, b))["key"]
    assert 0 < short < long


def test_unclear_downbeat_costs_one() -> None:
    clear = transitions.costs(Candidate("blend", 56, 8, 16, 8), pair(deck(structure()), deck(structure())))
    unclear = transitions.costs(Candidate("blend", 56, 8, 16, 8), pair(deck(structure()), deck(structure(), confidence=0.3)))
    assert unclear["grid"] - clear["grid"] == 1.0


@pytest.mark.parametrize(
    ("a_key", "b_key", "mid", "kind", "cost"),
    [
        ("8A", "3A", 0.0, "blend", 1.65),
        ("8A", "3A", 0.0, "filter", 0.825),
        ("8A", "3A", -8.0, "blend", 0.0),
        ("8A", "9A", 0.0, "blend", 0.0),
        ("8A", "3A", 0.0, "drum_blend", 0.0),
    ],
)
def test_key_clashes_cost_only_over_tonal_mids(a_key: str, b_key: str, mid: float, kind: Kind, cost: float) -> None:
    a, b = deck(structure(mid=mid), key=a_key), deck(structure(mid=mid), key=b_key)
    overlap, swap = SHAPES[kind]
    assert transitions.costs(Candidate(kind, 56, 0, overlap, swap), pair(a, b))["key"] == pytest.approx(cost)


def test_key_clashes_cost_in_proportion_to_the_tonal_overlap() -> None:
    plain = structure()
    incoming = replace(plain, mid=tuple(-8.0 if bar < 4 else 0.0 for bar in range(plain.bars)))
    a, b = deck(plain, key="8A"), deck(incoming, key="3A")
    overlap, swap = SHAPES["blend"]
    found = transitions.costs(Candidate("blend", 56, 0, overlap, swap), pair(a, b))["key"]
    assert found == pytest.approx(1.65 * (overlap - 4) / overlap)


@pytest.mark.parametrize(
    ("previous", "kind", "cost"),
    [
        (None, "blend", 0.0),
        ("filter", "blend", 0.0),
        ("filter", "drop_swap", 0.4),
        ("drum_blend", "filter", 0.8),
        ("blend", "filter", 0.6),
        ("drop_swap", "drop_swap", 0.6),
        ("long_blend", "blend", 0.0),
        ("cut", "drum_blend", 0.0),
    ],
)
def test_variety_follows_the_previous_kind(previous: Kind | None, kind: Kind, cost: float) -> None:
    assert transitions.variety(previous, kind) == cost


@pytest.mark.parametrize(
    ("previous", "kind", "note"),
    [
        ("filter", "drum_blend", "two relaxed transitions in a row"),
        ("drum_blend", "drop_swap", "a drop straight after a relaxed transition"),
        ("blend", "filter", "eases off after a rolling blend"),
        ("long_blend", "drop_swap", "a drop straight after a rolling blend"),
        ("drop_swap", "filter", "eases off after a drop"),
        ("drop_swap", "drop_swap", "two drops in a row"),
    ],
)
def test_explains_every_flow_that_costs_variety(previous: Kind, kind: Kind, note: str) -> None:
    overlap, swap = SHAPES[kind]
    candidate = Candidate(kind, 56, 0, overlap, swap)
    flowing = replace(pair(deck(structure()), deck(structure())), previous=previous)
    assert transitions.reasons(candidate, flowing, {"variety": transitions.variety(previous, kind)}) == (note,)


@pytest.mark.parametrize(
    ("bar_zero", "bpm", "opening"), [(0.1, 124.0, 0), (0.5, 120.0, 0), (0.6, 120.0, -1), (2.5, 120.0, -2), (4.1, 120.0, -3)]
)
def test_opens_from_the_start_of_the_file(bar_zero: float, bpm: float, opening: int) -> None:
    assert transitions.opening_bar(deck(structure(), bpm=bpm, bar_zero=bar_zero)) == opening


@pytest.mark.parametrize(
    ("bars", "slot", "first_bar", "solo_from", "last_bar"),
    [
        (150, 120, 0, 16, 150),
        (300, 72, 0, 16, 72),
        (300, 72, 6, 22, 80),
        (300, 16, 0, 16, 48),
        (100, 160, 0, 16, 100),
    ],
)
def test_closes_at_the_end_of_the_slot_or_plays_out_a_near_ending(
    bars: int, slot: int, first_bar: int, solo_from: int, last_bar: int
) -> None:
    assert transitions.closing_bar(deck(structure(bars), slot=slot), first_bar, solo_from) == last_bar


def test_plays_out_with_an_eight_bar_fade_or_fades_early_with_a_sweep() -> None:
    last = deck(structure(150))
    assert transitions.closing_lanes(last, 150) == (Lane("fader", lane_points((-32, 1.0), (0, 0.0, "cosine"))),)
    assert transitions.closing_lanes(last, 96) == (
        Lane("fader", lane_points((-64, 1.0), (0, 0.0, "cosine"))),
        Lane("highpass", lane_points((-32, OPEN_HIGHPASS), (0, transitions.CLOSING_HIGHPASS, "log"))),
    )


@pytest.mark.parametrize(
    ("bpm", "tempo", "slot", "bars"), [(124.0, 124.0, 72, 72), (120.0, 126.0, 100, 104), (128.0, 125.0, 64, 64)]
)
def test_targets_the_slot_in_master_bars(bpm: float, tempo: float, slot: int, bars: int) -> None:
    assert transitions.target_bars(deck(structure(), bpm=bpm, tempo=tempo, slot=slot)) == bars


def realistic(bar_zero: float = 0.1) -> tuple[Deck, ...]:
    bpms = [124.0, 128.0, 125.0]
    speeds = timeline.tempos(bpms, bpms, [True, True])
    return (
        deck(structure(128, 16, 16), 124.0, speeds[0], key="8A", slot=72, bar_zero=bar_zero),
        deck(structure(192, 8, 16, breaks=((96, 112),)), 128.0, speeds[1], key="9A", slot=120),
        deck(structure(160, 32, 16, vocals=((40, 120),), loudness=-12.0), 125.0, speeds[2], key="9A", phase="peak", slot=88),
    )


def neutral_between(placement_lanes: tuple[Lane, ...], start: float, stop: float) -> bool:
    beats = np.linspace(start, stop, 64)
    return all(np.allclose(lanes.evaluate(lane, lane.control, beats), NEUTRAL[lane.control]) for lane in placement_lanes)


@pytest.mark.parametrize(
    ("intro", "steady", "kinds"),
    [(16, True, {"long_blend"}), (8, True, {"blend"}), (16, False, STOP_KINDS)],
    ids=["long blend", "blend", "stop"],
)
def test_plays_the_last_track_for_its_slot_after_it_lands_whatever_mixed_it_in(intro: int, steady: bool, kinds: set[str]) -> None:
    decks = (deck(structure(192), slot=72), deck(structure(320, intro=intro), steady=steady, slot=120))
    chain, opening, last_bar = transitions.plan_all(decks, True, 0)
    assert chain[-1].kind in kinds
    landed = transitions.landed_bar(chain[-1], opening)
    assert last_bar - landed == transitions.target_bars(decks[-1]) - transitions.HALF_OVERLAP_BARS


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("stems", [True, False])
@pytest.mark.parametrize("bar_zero", [0.1, 2.3])
def test_plan_all_builds_a_chain_the_timeline_accepts(seed: int, stems: bool, bar_zero: float) -> None:
    decks = realistic(bar_zero)
    chain, first_bar, last_bar = transitions.plan_all(decks, stems, seed)
    made = timeline.build(decks, chain, first_bar, last_bar, transitions.closing_lanes(decks[-1], last_bar))
    placements = made.placements
    played = last_bar - transitions.landed_bar(chain[-1], first_bar) + transitions.HALF_OVERLAP_BARS
    assert (first_bar, len(chain)) == (-2 if bar_zero > 1 else 0, 2)
    assert abs(played - transitions.target_bars(decks[-1])) <= 4 and (last_bar - decks[-1].analysis.structure.phrase_offset) % 8 == 0
    assert all(step.kind in OVERLAP_KINDS for step in chain)
    assert all(
        0 <= step.entry_bar
        and step.entry_bar + step.overlap_bars + 32 <= b.analysis.structure.bars
        and step.exit_bar <= a.analysis.structure.bars
        for step, a, b in zip(chain, decks, decks[1:])
    )
    assert made.origins == tuple(placement.end_beat - 4 * step.overlap_bars for placement, step in zip(placements, chain))
    assert all(after.start_beat == origin + 4 * step.gap_bars for after, origin, step in zip(placements[1:], made.origins, chain))
    assert len(made.beat_seconds) == placements[-1].end_beat
    assert made.seconds == pytest.approx(float(np.sum(made.beat_seconds)))
    readies = [0, *(placement.end_beat + 48 for placement in placements[:-1])]
    stops = [*made.origins, placements[-1].end_beat - 64]
    assert all(neutral_between(placement.lanes, ready, stop - 1) for placement, ready, stop in zip(placements, readies, stops))
    ending = lanes.find(placements[-1].lanes, "fader")
    assert lanes.evaluate(ending, "fader", np.array([placements[-1].end_beat]))[0] == pytest.approx(0.0)


def test_plan_all_is_deterministic_per_seed() -> None:
    decks = realistic()
    assert transitions.plan_all(decks, True, 3) == transitions.plan_all(decks, True, 3)
    assert transitions.plan_all(decks[:1], True, 3) == ((), 0, 72)


@pytest.mark.parametrize("seed", range(4))
def test_plans_a_bass_swap_then_a_drop_swap_into_the_techno_breakdown(seed: int) -> None:
    first, second = transitions.plan_all(realistic(), True, seed)[0]
    assert (first.kind, first.exit_bar, first.entry_bar + first.swap_bar) == ("blend", 72, 8)
    drop = second.exit_bar - second.overlap_bars + second.swap_bar
    assert (second.kind, drop, second.entry_bar + second.swap_bar) == ("drop_swap", 112, 32)
    assert first.reasons == ("B's bass drops on the swap",)
    assert second.reasons == ("B's bass drops on the swap", "drops swapped at peak time", "a drop straight after a rolling blend")


def band_power(found: tuple[Lane, ...], control: str, fader: np.ndarray, beats: np.ndarray) -> np.ndarray:
    return (fader * lanes.gain(lanes.evaluate(lanes.find(found, control), control, beats))) ** 2


@pytest.mark.parametrize("kind", ["blend", "long_blend", "filter"])
@pytest.mark.parametrize("control", ["mid", "high"])
def test_blends_hold_the_mid_and_high_level_within_a_decibel(kind: Kind, control: str) -> None:
    outgoing, incoming = transitions.recipe(kind, *SHAPES[kind])
    beats = np.linspace(0.0, 4.0 * SHAPES[kind][0], 513)
    faders = [lanes.evaluate(lanes.find(side, "fader"), "fader", beats) for side in (outgoing, incoming)]
    total = band_power(outgoing, control, faders[0], beats) + band_power(incoming, control, faders[1], beats)
    assert 10 * np.log10(total.max()) <= 1.0
