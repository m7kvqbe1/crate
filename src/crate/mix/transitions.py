import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial, reduce

import numpy as np

from crate.mix import harmony, keys, lanes
from crate.mix.dsp import CROSSOVERS
from crate.mix.model import (
    BEATS_PER_BAR,
    KICK_DB,
    KILL_DB,
    OPEN_HIGHPASS,
    PHRASE_BARS,
    VOCAL_RISK,
    Control,
    Deck,
    Kind,
    Lane,
    Point,
    Section,
    Structure,
    Transition,
)

EPS = 1 / 16
MIN_SOLO_BARS = 32
DROP_SOLO_BARS = 16
KEEP_BARS = 32
MAX_TEMPO_GAP = 0.021
SNAP_BARS = 4
ENTRY_SHARE = 0.25
LATE_SHARE = 0.2
DROP_SHARE = 0.25
LEAD_IN_BARS = 16
TAIL_BARS = 8
SALIENCE_BARS = 16
THIN_DB = 4.5
LEAD_BARS = 4
THIN_COST = 0.5
DRUM_BARS = 8
MIN_INTRO_BARS = 8
DRUM_OVERLAP = 16
LONG_DRUM_OVERLAP = 32
TONAL_DB = -6.0
KEY_TARGET = 0.85
KEY_WEIGHT = 3.0
CLASH_WEIGHT = 20.0
CLASH_FLOOR = 0.025
CLASH_LIMIT = 0.1
MIN_HEARD = 2
TRIM_LIMIT = 3.0
HANDOVER_BARS = 4
MIN_TRIM = 0.5
TRIM_BEATS_PER_DB = 16.0
NOISE = 0.05
OPEN_LEAD_SECONDS = 0.5
CLOSING_BEATS = 32.0
HANDOVER_DB = -6.0
RIDE_BEATS = 16.0
STEM_CLASH_COST = 0.05
PLAY_OUT_BARS = 32
FADE_BEATS = 64.0
SWEEP_BEATS = 32.0
CLOSING_HIGHPASS = 250.0
REASON_FLOOR = 0.5
REASON_FLOORS: dict[str, float] = {"variety": 0.4}
HALF_OVERLAP_BARS = 8
MAX_REASONS = 3

Recipe = tuple[tuple[Lane, ...], tuple[Lane, ...]]
SWAPS: dict[Kind, tuple[int, int]] = {"blend": (16, 8), "long_blend": (32, 16), "filter": (16, 8)}
STOPS: dict[Kind, int] = {"echo_out": 1, "cut": 0}
GROOVE_KINDS = frozenset({"blend", "long_blend", "filter"})
LONG_FAMILIES = frozenset({"House", "Techno"})
BUSY_COST = 0.1
KEY_WEIGHTS: dict[str, float] = {"blend": 1.0, "long_blend": 1.0, "drop_swap": 1.0, "filter": 0.5}
REGISTERS: dict[Control, tuple[float, float]] = {
    "low": (harmony.CHROMA_BAND[0], CROSSOVERS[0]),
    "mid": (CROSSOVERS[0], harmony.CHROMA_BAND[1]),
}
GROUPS: dict[str, str] = {
    "blend": "rolling",
    "long_blend": "rolling",
    "drop_swap": "drop",
    "filter": "relaxed",
    "drum_blend": "relaxed",
}
VARIETY: dict[str, dict[str, float]] = {
    "relaxed": {"rolling": 0.0, "drop": 0.4, "relaxed": 0.8},
    "rolling": {"relaxed": 0.6, "drop": 0.6, "rolling": 0.0},
    "drop": {"relaxed": 0.6, "drop": 0.6, "rolling": 0.0},
}
FLOW_NOTES: dict[tuple[str, str], str] = {
    ("relaxed", "relaxed"): "two relaxed transitions in a row",
    ("relaxed", "drop"): "a drop straight after a relaxed transition",
    ("rolling", "relaxed"): "eases off after a rolling blend",
    ("rolling", "drop"): "a drop straight after a rolling blend",
    ("drop", "relaxed"): "eases off after a drop",
    ("drop", "drop"): "two drops in a row",
}
KIND_NOTES: dict[str, tuple[str, str]] = {
    "long_blend": ("long blend suits house and techno", "long blend outside house and techno"),
    "drop_swap": ("drops swapped at peak time", ""),
    "filter": ("filter smooths the key or style change", ""),
    "drum_blend": ("drums only for the warm-up", ""),
    "echo_out": ("echo out suits breaks", "no clean blend fits"),
    "cut": ("cut suits breaks", "no clean blend fits"),
}


@dataclass(frozen=True)
class Candidate:
    kind: Kind
    origin: int
    entry: int
    overlap: int
    swap: int
    gap: int = 0
    breakdown: int = 0

    @property
    def exit(self) -> int:
        return self.origin + self.overlap

    @property
    def landing(self) -> int:
        return self.entry + self.swap - self.gap


@dataclass(frozen=True)
class Pair:
    a: Deck
    b: Deck
    landed: int
    solo_from: int
    carry_bars: int
    previous: Kind | None
    stems: bool
    key: float

    @property
    def outgoing(self) -> Structure:
        return self.a.analysis.structure

    @property
    def incoming(self) -> Structure:
        return self.b.analysis.structure


def beats(bars: int) -> float:
    return float(BEATS_PER_BAR * bars)


def bass_in(beat: float) -> Lane:
    return Lane("low", (Point(0.0, KILL_DB), Point(beat - EPS, KILL_DB), Point(beat, 0.0)))


def bass_out(beat: float) -> Lane:
    return Lane("low", (Point(beat - EPS, 0.0), Point(beat, KILL_DB)))


def ramp(control: Control, start: float, end: float, before: float, after: float) -> Lane:
    return Lane(control, (Point(start, before), Point(end, after)))


def fade_in(end: float) -> Lane:
    return Lane("fader", (Point(0.0, 0.0), Point(end, 1.0, "sine")))


def fade_out(start: float, end: float) -> Lane:
    return Lane("fader", (Point(start, 1.0), Point(end, 0.0, "cosine")))


def dip(control: Control, start: float, swap: float, end: float) -> Lane:
    return Lane(control, (Point(start, 0.0), Point(swap, HANDOVER_DB), Point(end, 2 * HANDOVER_DB)))


def blend(overlap: int, swap: int, breakdown: int, bass: int | None) -> Recipe:
    s, l = beats(swap), beats(overlap)
    ride = min(s + RIDE_BEATS, l)
    return (
        (bass_out(s), dip("mid", s / 2, s, s + 16), ramp("high", s / 2, s, 0.0, HANDOVER_DB), fade_out(ride, l)),
        (fade_in(16.0), bass_in(s), ramp("mid", 0.0, s, -12.0, 0.0), ramp("high", 0.0, s, -12.0, 0.0)),
    )


def long_blend(overlap: int, swap: int, breakdown: int, bass: int | None) -> Recipe:
    s, l = beats(swap), beats(overlap)
    return (
        (
            ramp("high", 0.0, s, 0.0, HANDOVER_DB),
            bass_out(s),
            Lane("mid", (Point(0.0, 0.0), Point(s, HANDOVER_DB), Point(l - 32, HANDOVER_DB), Point(l, -27.0))),
            fade_out(l - 32, l),
        ),
        (
            fade_in(4.0),
            bass_in(s),
            ramp("mid", 0.0, s, -12.0, 0.0),
            ramp("high", 0.0, s, HANDOVER_DB, 0.0),
        ),
    )


def drop_swap(overlap: int, swap: int, breakdown: int, bass: int | None) -> Recipe:
    s, l, k = beats(swap), beats(overlap), beats(swap - breakdown)
    return (
        (bass_out(k), Lane("highpass", (Point(s - 16, OPEN_HIGHPASS), Point(s, 400.0, "log"))), fade_out(s, l)),
        (fade_in(16.0), bass_in(s), ramp("mid", 0.0, 32.0, -6.0, 0.0), ramp("high", 0.0, 32.0, -12.0, 0.0)),
    )


def filter_handover(overlap: int, swap: int, breakdown: int, bass: int | None) -> Recipe:
    s, l = beats(swap), beats(overlap)
    return (
        (
            Lane("highpass", (Point(s - EPS, OPEN_HIGHPASS), Point(s, 200.0), Point(l, 2000.0, "log"))),
            dip("mid", s / 2, s, s + 16),
            dip("high", s / 2, s, s + 16),
            fade_out(s, l),
        ),
        (
            Lane("highpass", (Point(0.0, 1000.0), Point(s - EPS, 200.0, "log"), Point(s, OPEN_HIGHPASS))),
            ramp("mid", 0.0, s, -12.0, 0.0),
            ramp("high", 0.0, s, -12.0, 0.0),
            fade_in(16.0),
        ),
    )


def drum_blend(overlap: int, swap: int, breakdown: int, bass: int | None) -> Recipe:
    l = beats(overlap)
    return (fade_out(0.0, l),), (fade_in(l), *((bass_in(beats(bass)),) if bass else ()))


def echo_out(overlap: int, swap: int, breakdown: int, bass: int | None) -> Recipe:
    return (Lane("echo", (Point(-1.0, 0.0), Point(-1.0 + EPS, 1.0), Point(-EPS, 1.0), Point(0.0, 0.0))),), ()


def cut(overlap: int, swap: int, breakdown: int, bass: int | None) -> Recipe:
    return (), ()


RECIPES: dict[str, Callable[[int, int, int, int | None], Recipe]] = {
    "blend": blend,
    "long_blend": long_blend,
    "drop_swap": drop_swap,
    "filter": filter_handover,
    "drum_blend": drum_blend,
    "echo_out": echo_out,
    "cut": cut,
}


def trim_lane(trim_db: float, overlap_bars: int) -> Lane:
    end = beats(overlap_bars)
    return Lane("trim", (Point(0.0, trim_db), Point(end, trim_db), Point(end + TRIM_BEATS_PER_DB * abs(trim_db), 0.0)))


def vocal_lane(swap_bar: int) -> Lane:
    return Lane("vocal", (Point(beats(swap_bar) - BEATS_PER_BAR, 1.0), Point(beats(swap_bar), 0.0)))


def hush_lane(swap_bar: int) -> Lane:
    start = max(beats(swap_bar) - BEATS_PER_BAR, 0.0)
    return Lane("vocal", (Point(0.0, 0.0), Point(start, 0.0), Point(beats(swap_bar), 1.0)))


def recipe(
    kind: Kind,
    overlap_bars: int,
    swap_bar: int,
    trim_db: float = 0.0,
    breakdown_bars: int = 0,
    bass_bar: int | None = None,
    vocal: bool = False,
    hush: bool = False,
) -> Recipe:
    outgoing, incoming = RECIPES[kind](overlap_bars, swap_bar, breakdown_bars, bass_bar)
    overlapping = overlap_bars > 0
    trims = (trim_lane(trim_db, overlap_bars),) if overlapping and abs(trim_db) >= MIN_TRIM else ()
    vocals = (vocal_lane(swap_bar),) if overlapping and vocal else ()
    held = (hush_lane(swap_bar),) if overlapping and hush and swap_bar > 0 else ()
    return (*outgoing, *vocals), (*incoming, *trims, *held)


def opening_bar(deck: Deck) -> int:
    grid = deck.analysis.grid
    return -math.ceil(grid.bar_zero / grid.bar_seconds) if grid.bar_zero > OPEN_LEAD_SECONDS else 0


def closing_bar(deck: Deck, first_bar: int, solo_from: int) -> int:
    structure = deck.analysis.structure
    planned = max(snap(first_bar + target_bars(deck), structure.phrase_offset, PHRASE_BARS), solo_from + MIN_SOLO_BARS)
    return structure.bars if structure.bars - planned <= PLAY_OUT_BARS else planned


def closing_lanes(deck: Deck, last_bar: int) -> tuple[Lane, ...]:
    if last_bar >= deck.analysis.structure.bars:
        return (Lane("fader", (Point(-CLOSING_BEATS, 1.0), Point(0.0, 0.0, "cosine"))),)
    return (
        Lane("fader", (Point(-FADE_BEATS, 1.0), Point(0.0, 0.0, "cosine"))),
        Lane("highpass", (Point(-SWEEP_BEATS, OPEN_HIGHPASS), Point(0.0, CLOSING_HIGHPASS, "log"))),
    )


def snap(bar: int, offset: int, step: int) -> int:
    return offset + step * math.floor((bar - offset) / step + 0.5)


def phrase_lines(structure: Structure, low: int, high: int) -> range:
    first = structure.phrase_offset + PHRASE_BARS * math.ceil((low - structure.phrase_offset) / PHRASE_BARS)
    return range(first, high + 1, PHRASE_BARS)


def inside(structure: Structure, bar: int) -> bool:
    return 0 <= bar < structure.bars


def kick_only(structure: Structure, bar: int) -> bool:
    return inside(structure, bar) and KICK_DB <= structure.low[bar] and not structure.bass(bar)


def bassless(structure: Structure, bar: int) -> bool:
    return inside(structure, bar) and not structure.bass(bar)


def tonal(structure: Structure, bar: int) -> bool:
    return inside(structure, bar) and structure.mid[bar] >= TONAL_DB


def vocal(structure: Structure, bar: int) -> bool:
    return inside(structure, bar) and structure.vocal[bar] >= VOCAL_RISK


def every(test: Callable[[int], bool], start: int, stop: int) -> bool:
    return all(test(bar) for bar in range(start, stop))


def count(test: Callable[[int], bool], start: int, stop: int) -> int:
    return sum(1 for bar in range(start, stop) if test(bar))


def run(test: Callable[[int], bool], start: int, limit: int) -> int:
    return next((length for length in range(limit) if not test(start + length)), limit)


def breakdowns(structure: Structure) -> list[Section]:
    return [section for section in structure.sections if section.kind == "breakdown" and section.end - section.start >= SNAP_BARS]


def drops(structure: Structure) -> list[int]:
    intro = [structure.intro_end] if structure.intro_end >= MIN_INTRO_BARS else []
    ends = [section.end for section in breakdowns(structure) if section.end <= DROP_SHARE * structure.bars]
    return sorted({*intro, *ends})


def lead_in(drop: int) -> int:
    return min(LEAD_IN_BARS, SNAP_BARS * (drop // SNAP_BARS))


def origins(structure: Structure, solo_from: int, overlap: int) -> list[int]:
    low, high = solo_from + MIN_SOLO_BARS, structure.bars - overlap
    edges = [edge for section in breakdowns(structure) for edge in (section.start, section.end)]
    anchors = (structure.outro_start, structure.arrangement_end, *edges, structure.outro_start - overlap)
    found = {*phrase_lines(structure, low, high), *(snap(bar, structure.phrase_offset, SNAP_BARS) for bar in anchors)}
    return sorted(bar for bar in found if low <= bar <= high)


def entries(structure: Structure, swap: int) -> list[int]:
    early = phrase_lines(structure, 0, int(ENTRY_SHARE * structure.bars))
    natural = structure.intro_end - swap
    found = {*early, natural, natural - 8, natural + 8, structure.arrangement_start - swap}
    return sorted(bar for bar in found if bar >= 0)


def swaps(a: Structure, b: Structure, solo_from: int) -> list[Candidate]:
    return [
        Candidate(kind, origin, entry, overlap, swap)
        for kind, (overlap, swap) in SWAPS.items()
        for origin in origins(a, solo_from, overlap)
        for entry in entries(b, swap)
    ]


def drop_swap_at(section: Section, drop: int) -> Candidate:
    lead = lead_in(drop)
    breakdown = min(section.end - section.start, lead)
    return Candidate("drop_swap", section.end - lead, drop - lead, lead + TAIL_BARS, lead, breakdown=breakdown)


def drop_swaps(a: Structure, b: Structure) -> list[Candidate]:
    return [drop_swap_at(section, drop) for section in breakdowns(a) for drop in drops(b)]


def drum_at(a: Structure, b: Structure, origin: int, entry: int) -> Candidate:
    outro = run(partial(bassless, a), origin, LONG_DRUM_OVERLAP)
    intro = run(partial(kick_only, b), entry, LONG_DRUM_OVERLAP)
    overlap = LONG_DRUM_OVERLAP if min(outro, intro) >= LONG_DRUM_OVERLAP else DRUM_OVERLAP
    return Candidate("drum_blend", origin, entry, overlap, overlap)


def drum_blends(a: Structure, b: Structure, solo_from: int) -> list[Candidate]:
    starts = {*origins(a, solo_from, DRUM_OVERLAP), snap(a.outro_start, a.phrase_offset, PHRASE_BARS)}
    ins = {entry for overlap in (DRUM_OVERLAP, LONG_DRUM_OVERLAP) for entry in entries(b, overlap)}
    return [drum_at(a, b, origin, entry) for origin in sorted(starts) for entry in sorted(ins)]


def stops(a: Structure, b: Structure, solo_from: int) -> list[Candidate]:
    starts = sorted({b.intro_end, *drops(b)})
    return [
        Candidate(kind, origin, entry, 0, gap, gap)
        for kind, gap in STOPS.items()
        for origin in origins(a, solo_from, 0)
        for entry in starts
    ]


def beatmatched(a: Deck, b: Deck) -> bool:
    return a.analysis.grid.steady and b.analysis.grid.steady and abs(b.tempo / a.tempo - 1) <= MAX_TEMPO_GAP


def fits(candidate: Candidate, pair: Pair) -> bool:
    least = pair.solo_from + (DROP_SOLO_BARS if candidate.kind == "drop_swap" else MIN_SOLO_BARS)
    return (
        least <= candidate.origin
        and candidate.exit <= pair.outgoing.bars
        and 0 <= candidate.entry
        and candidate.entry + candidate.overlap + KEEP_BARS <= pair.incoming.bars
    )


def bass_follows(candidate: Candidate, pair: Pair) -> bool:
    b, swap = pair.incoming, candidate.entry + candidate.swap
    return count(b.bass, candidate.entry, swap) == 0 and every(b.bass, swap, candidate.entry + candidate.overlap)


def drop_lines_up(candidate: Candidate, pair: Pair) -> bool:
    drop, landing = candidate.origin + candidate.swap, candidate.entry + candidate.swap
    return (
        candidate.swap >= SNAP_BARS
        and candidate.swap == lead_in(landing)
        and candidate.overlap == candidate.swap + TAIL_BARS
        and landing in drops(pair.incoming)
        and any(section.end == drop for section in breakdowns(pair.outgoing))
    )


def bassless_outro(structure: Structure) -> bool:
    return every(partial(bassless, structure), structure.outro_start, structure.outro_start + DRUM_BARS)


def kick_only_intro(structure: Structure, entry: int) -> bool:
    return entry + DRUM_BARS <= structure.intro_end and every(partial(kick_only, structure), entry, entry + DRUM_BARS)


def drums_only(candidate: Candidate, pair: Pair) -> bool:
    a = pair.outgoing
    outro = bassless_outro(a) and candidate.origin == snap(a.outro_start, a.phrase_offset, PHRASE_BARS)
    return candidate.swap == candidate.overlap and (outro or kick_only_intro(pair.incoming, candidate.entry))


def ungated(candidate: Candidate, pair: Pair) -> bool:
    return True


GATES: dict[str, Callable[[Candidate, Pair], bool]] = {
    "long_blend": bass_follows,
    "drop_swap": drop_lines_up,
    "drum_blend": drums_only,
}


def discordant(candidate: Candidate, pair: Pair) -> bool:
    predicted = predicted_clash(candidate, pair)
    return predicted is not None and predicted[0] > CLASH_LIMIT


def allowed(candidate: Candidate, pair: Pair) -> bool:
    return (
        fits(candidate, pair)
        and (candidate.overlap == 0 or beatmatched(pair.a, pair.b))
        and GATES.get(candidate.kind, ungated)(candidate, pair)
        and not discordant(candidate, pair)
    )


def candidates(pair: Pair) -> tuple[Candidate, ...]:
    a, b, solo = pair.outgoing, pair.incoming, pair.solo_from
    proposed = (*swaps(a, b, solo), *drop_swaps(a, b), *drum_blends(a, b, solo), *stops(a, b, solo))
    return tuple(dict.fromkeys(candidate for candidate in proposed if allowed(candidate, pair)))


def landing_bonus(structure: Structure, bar: int) -> float:
    if structure.intro_end < MIN_INTRO_BARS:
        return 0.0
    if structure.intro_end == bar:
        return -2.0
    return -1.0 if abs(structure.intro_end - bar) <= 1 else 0.0


def clashes(candidate: Candidate, pair: Pair) -> list[bool]:
    return [
        vocal(pair.outgoing, candidate.origin + bar) and vocal(pair.incoming, candidate.entry + bar - candidate.gap)
        for bar in range(candidate.overlap)
    ]


def vocal_cost(candidate: Candidate, pair: Pair) -> float:
    clash = clashes(candidate, pair)
    if pair.stems:
        return STEM_CLASH_COST * sum(clash)
    return 0.75 * sum(clash[: candidate.swap]) + 0.4 * sum(clash[candidate.swap :])


def hushed(candidate: Candidate, pair: Pair) -> bool:
    return pair.stems and any(clashes(candidate, pair)[: candidate.swap])


def vocal_overlap(candidate: Candidate, pair: Pair) -> bool:
    bars = range(max(candidate.swap - 1, 0), candidate.overlap)
    outgoing = any(vocal(pair.outgoing, candidate.origin + bar) for bar in bars)
    return outgoing and any(vocal(pair.incoming, candidate.entry + bar) for bar in bars)


def chroma_rows(deck: Deck, chroma: tuple[tuple[float, ...], ...], start: int, count: int) -> np.ndarray:
    rows = np.asarray(chroma, dtype=np.float64).reshape(-1, 12)
    if len(rows) == 0:
        return np.zeros((count, 12))
    bars = np.arange(start, start + count)
    inside = (bars >= 0) & (bars < len(rows))
    picked = np.where(inside[:, None], rows[np.clip(bars, 0, len(rows) - 1)], 0.0)
    return np.roll(picked, deck.shift, axis=1) * 10 ** (deck.gain_db / 20)


def passed(cutoff: np.ndarray, register: tuple[float, float]) -> np.ndarray:
    low, high = register
    return np.clip(np.log(high / np.maximum(cutoff, low)) / np.log(high / low), 0.0, 1.0)


def register_weights(found: tuple[Lane, ...], overlap: int) -> dict[Control, np.ndarray]:
    centres = (np.arange(overlap) + 0.5) * BEATS_PER_BAR
    fader = lanes.evaluate(lanes.find(found, "fader"), "fader", centres)
    cutoff = lanes.evaluate(lanes.find(found, "highpass"), "highpass", centres)
    return {
        control: fader * lanes.gain(lanes.evaluate(lanes.find(found, control), control, centres)) * passed(cutoff, register)
        for control, register in REGISTERS.items()
    }


def heard_chroma(deck: Deck, found: tuple[Lane, ...], start: int, overlap: int) -> np.ndarray:
    shape, weights = deck.analysis.structure, register_weights(found, overlap)
    full, bass = (chroma_rows(deck, rows, start, overlap) for rows in (shape.chroma, shape.bass_chroma))
    return bass * weights["low"][:, None] + (full - bass) * weights["mid"][:, None]


def heard(candidate: Candidate, pair: Pair) -> tuple[np.ndarray, np.ndarray]:
    outgoing, incoming = recipe(
        candidate.kind, candidate.overlap, candidate.swap, breakdown_bars=candidate.breakdown, bass_bar=bass_bar(candidate, pair)
    )
    return (
        heard_chroma(pair.a, outgoing, candidate.origin, candidate.overlap),
        heard_chroma(pair.b, incoming, candidate.entry, candidate.overlap),
    )


def notes_known(pair: Pair) -> bool:
    return bool(pair.outgoing.chroma and pair.incoming.chroma)


def predicted_clash(candidate: Candidate, pair: Pair) -> tuple[float, int] | None:
    if candidate.overlap <= 0 or not notes_known(pair):
        return None
    first, second = heard(candidate, pair)
    both = harmony.played_together(first, second)
    if int(both.sum()) < MIN_HEARD:
        return 0.0, 0
    return harmony.clash(first[both].sum(axis=0), second[both].sum(axis=0)), int(both.sum())


def key_cost(candidate: Candidate, pair: Pair) -> float:
    predicted = predicted_clash(candidate, pair)
    if predicted is not None:
        return CLASH_WEIGHT * max(0.0, predicted[0] - CLASH_FLOOR) * predicted[1] / DRUM_OVERLAP
    weight = KEY_WEIGHTS.get(candidate.kind, 0.0)
    harmonic = [
        tonal(pair.outgoing, candidate.origin + bar) and tonal(pair.incoming, candidate.entry + bar)
        for bar in range(candidate.overlap)
    ]
    share = float(np.mean(harmonic)) if harmonic else 0.0
    return weight * KEY_WEIGHT * max(0.0, KEY_TARGET - pair.key) * share * candidate.overlap / DRUM_OVERLAP


def family(pair: Pair) -> str | None:
    return pair.b.choice.family


def needs_smoothing(pair: Pair) -> bool:
    return pair.a.choice.family != pair.b.choice.family or (pair.key < KEY_TARGET and not notes_known(pair))


BASELINES: dict[str, Callable[[Pair], float]] = {
    "blend": lambda pair: 0.0,
    "long_blend": lambda pair: -0.5 if family(pair) in LONG_FAMILIES else 0.5,
    "drop_swap": lambda pair: {"peak": -1.0, "build": -0.3}.get(pair.b.choice.phase, 0.0),
    "filter": lambda pair: -1.0 if needs_smoothing(pair) else 0.5,
    "drum_blend": lambda pair: -0.5 if pair.b.choice.phase == "warm-up" else 0.0,
    "echo_out": lambda pair: -0.5 if family(pair) == "Electro & Breaks" else 2.0,
    "cut": lambda pair: -0.5 if family(pair) == "Electro & Breaks" else 3.0,
}


def variety(previous: Kind | None, kind: Kind) -> float:
    return VARIETY.get(GROUPS.get(previous or "", ""), {}).get(GROUPS.get(kind, ""), 0.0)


def groove(candidate: Candidate, pair: Pair) -> float:
    thin = count(partial(bassless, pair.outgoing), candidate.origin, candidate.origin + candidate.swap)
    return 0.5 * thin if candidate.kind in GROOVE_KINDS else 0.0


def full(structure: Structure, bar: int) -> bool:
    return structure.bass(bar) and tonal(structure, bar)


def busy(candidate: Candidate, pair: Pair) -> float:
    if candidate.kind not in GROOVE_KINDS:
        return 0.0
    early = partial(full, pair.incoming)
    return BUSY_COST * count(early, candidate.entry, candidate.entry + candidate.swap)


def outro_bonus(candidate: Candidate, pair: Pair) -> float:
    handover = candidate.origin + min(candidate.swap, candidate.overlap)
    ends = (pair.outgoing.outro_start, pair.outgoing.arrangement_end)
    return -2.0 if any(handover <= bar <= candidate.exit for bar in ends) else 0.0


def full_bassline(structure: Structure) -> float:
    levels = np.asarray(structure.bassline, dtype=np.float64)[structure.basses(np.arange(len(structure.bassline)))]
    return float(np.percentile(levels, 75)) if len(levels) else -np.inf


def thin(structure: Structure, floor: float, bar: int) -> bool:
    return 0 <= bar < len(structure.bassline) and structure.bass(bar) and structure.bassline[bar] < floor


def thin_bars(candidate: Candidate, pair: Pair) -> int:
    a, b = pair.outgoing, pair.incoming
    swap = candidate.origin + candidate.swap
    lead = [bar for bar in range(swap - LEAD_BARS, swap) if 0 <= bar < len(a.bassline) and a.bass(bar)]
    if not (lead and b.bassline):
        return 0
    carried = float(np.median([a.bassline[bar] for bar in lead])) - full_bassline(a)
    floor = full_bassline(b) + carried - THIN_DB
    return count(partial(thin, b, floor), candidate.landing, candidate.landing + SALIENCE_BARS)


def costs(candidate: Candidate, pair: Pair) -> dict[str, float]:
    b = pair.incoming
    mixable = pair.a.analysis.grid.mixable and pair.b.analysis.grid.mixable
    return {
        "length": abs(candidate.origin + candidate.swap - pair.landed - pair.carry_bars) / PHRASE_BARS,
        "groove": groove(candidate, pair),
        "busy": busy(candidate, pair),
        "outro": outro_bonus(candidate, pair),
        "salience": float(count(partial(bassless, b), candidate.landing, candidate.landing + SALIENCE_BARS)),
        "thin": THIN_COST * thin_bars(candidate, pair),
        "landing": landing_bonus(b, candidate.landing),
        "late": 0.5 * max(0.0, candidate.entry - LATE_SHARE * b.bars) / PHRASE_BARS,
        "vocals": vocal_cost(candidate, pair),
        "key": key_cost(candidate, pair),
        "grid": 1.0 if candidate.overlap > 0 and not mixable else 0.0,
        "kind": BASELINES[candidate.kind](pair),
        "variety": variety(pair.previous, candidate.kind),
    }


def kind_note(candidate: Candidate, value: float) -> str:
    bonus, penalty = KIND_NOTES.get(candidate.kind, ("", ""))
    return bonus if value < 0 else penalty


def length_note(candidate: Candidate, pair: Pair) -> str:
    return f"A carries the bass for {candidate.origin + candidate.swap - pair.landed} of {pair.carry_bars} bars"


def outro_note(candidate: Candidate) -> str:
    return "A's outro starts after the swap" if candidate.overlap else "A stops where its outro starts"


def flow_note(candidate: Candidate, pair: Pair) -> str:
    return FLOW_NOTES.get((GROUPS.get(pair.previous or "", ""), GROUPS.get(candidate.kind, "")), "")


NOTES: dict[str, Callable[[Candidate, Pair, float], str]] = {
    "length": lambda candidate, pair, value: length_note(candidate, pair),
    "groove": lambda candidate, pair, value: "A thins out before the swap",
    "busy": lambda candidate, pair, value: "B is already full under A",
    "outro": lambda candidate, pair, value: outro_note(candidate),
    "salience": lambda candidate, pair, value: "B has no bass after the swap",
    "thin": lambda candidate, pair, value: "B's bass is still building after the swap",
    "landing": lambda candidate, pair, value: "B's bass drops on the swap" if value <= -2 else "B's bass enters next to the swap",
    "late": lambda candidate, pair, value: f"B joins late, at bar {candidate.entry}",
    "vocals": lambda candidate, pair, value: "vocals handed over at the swap" if pair.stems else "vocals overlap",
    "key": lambda candidate, pair, value: "keys clash",
    "grid": lambda candidate, pair, value: "downbeat unclear",
    "kind": lambda candidate, pair, value: kind_note(candidate, value),
    "variety": lambda candidate, pair, value: flow_note(candidate, pair),
}


def blockers(pair: Pair) -> tuple[str, ...]:
    steady = pair.a.analysis.grid.steady and pair.b.analysis.grid.steady
    gap = abs(pair.b.tempo / pair.a.tempo - 1)
    return (*(() if steady else ("unsteady beat grid",)), *((f"tempos {gap:.1%} apart",) if gap > MAX_TEMPO_GAP else ()))


def reasons(candidate: Candidate, pair: Pair, terms: dict[str, float]) -> tuple[str, ...]:
    shown = (name for name, value in terms.items() if abs(value) >= REASON_FLOORS.get(name, REASON_FLOOR))
    drivers = sorted(shown, key=lambda name: -abs(terms[name]))
    blocked = blockers(pair) if candidate.overlap == 0 else ()
    notes = (*blocked, *(NOTES[name](candidate, pair, terms[name]) for name in drivers))
    return tuple(dict.fromkeys(note for note in notes if note))[:MAX_REASONS]


def power_mean(levels: tuple[float, ...]) -> float:
    return float(10 * np.log10(np.mean(np.power(10.0, np.asarray(levels, dtype=np.float64) / 10))))


def trim(candidate: Candidate, pair: Pair) -> float:
    swap, handover = candidate.origin + candidate.swap, candidate.entry + candidate.swap
    before = pair.outgoing.loudness[max(swap - HANDOVER_BARS, 0) : swap]
    after = pair.incoming.loudness[handover : handover + HANDOVER_BARS]
    if candidate.overlap == 0 or candidate.kind == "drop_swap" or not before or not after:
        return 0.0
    outgoing, incoming = power_mean(before) + pair.a.gain_db, power_mean(after) + pair.b.gain_db
    return round(float(np.clip(outgoing - incoming, -TRIM_LIMIT, TRIM_LIMIT)), 2)


def bass_bar(candidate: Candidate, pair: Pair) -> int | None:
    if candidate.kind != "drum_blend":
        return None
    carried = [pair.outgoing.bass(candidate.origin + bar) for bar in range(candidate.overlap)]
    if not any(here and pair.incoming.bass(candidate.entry + bar) for bar, here in enumerate(carried)):
        return None
    last = max(bar for bar, here in enumerate(carried) if here) + 1
    return min(SNAP_BARS * math.ceil(last / SNAP_BARS), candidate.overlap)


def fallback(pair: Pair) -> Candidate:
    entry = max(0, min(pair.incoming.intro_end, pair.incoming.bars - KEEP_BARS))
    return Candidate("cut", max(pair.outgoing.bars, pair.solo_from), entry, 0, 0)


def transition(candidate: Candidate, pair: Pair, terms: dict[str, float], cost: float) -> Transition:
    outgoing, incoming = recipe(
        candidate.kind,
        candidate.overlap,
        candidate.swap,
        trim(candidate, pair),
        candidate.breakdown,
        bass_bar(candidate, pair),
        pair.stems and vocal_overlap(candidate, pair),
        hushed(candidate, pair),
    )
    return Transition(
        candidate.kind,
        candidate.exit,
        candidate.entry,
        candidate.overlap,
        candidate.gap,
        candidate.swap,
        outgoing,
        incoming,
        reasons(candidate, pair, terms),
        round(cost, 3),
    )


def key_score(a: Deck, b: Deck) -> float:
    return keys.key_score(keys.shift_key(a.choice.key, a.shift), keys.shift_key(b.choice.key, b.shift))


def plan(
    a: Deck,
    b: Deck,
    landed: int,
    solo_from: int,
    carry: int,
    previous: Kind | None,
    stems: bool,
    rng: np.random.Generator,
) -> Transition:
    pair = Pair(a, b, landed, solo_from, carry, previous, stems, key_score(a, b))
    found = candidates(pair) or (fallback(pair),)
    terms = [costs(candidate, pair) for candidate in found]
    totals = np.array([sum(term.values()) for term in terms]) + rng.uniform(0.0, NOISE, len(found))
    best = int(np.argmin(totals))
    return transition(found[best], pair, terms[best], float(totals[best]))


def target_bars(deck: Deck) -> int:
    return PHRASE_BARS * round(deck.choice.seconds / deck.analysis.grid.bar_seconds * deck.stretch / PHRASE_BARS)


def carry_bars(deck: Deck, mixed_in: bool) -> int:
    return target_bars(deck) - HALF_OVERLAP_BARS * (2 if mixed_in else 1)


def landed_bar(previous: Transition | None, opening: int) -> int:
    return opening if previous is None else previous.entry_bar + previous.swap_bar - previous.gap_bars


def solo_start(previous: Transition | None, opening: int) -> tuple[int, int]:
    if previous is None:
        return opening, opening
    return previous.entry_bar, previous.entry_bar + max(previous.overlap_bars - previous.gap_bars, 0)


def plan_all(decks: tuple[Deck, ...], stems: bool, seed: int) -> tuple[tuple[Transition, ...], int, int]:
    rng = np.random.default_rng(seed)
    opening = opening_bar(decks[0])

    def extend(done: tuple[Transition, ...], pair: tuple[Deck, Deck]) -> tuple[Transition, ...]:
        previous = done[-1] if done else None
        _, solo_from = solo_start(previous, opening)
        a, b = pair
        carry = carry_bars(a, previous is not None)
        kind = previous.kind if previous else None
        return (*done, plan(a, b, landed_bar(previous, opening), solo_from, carry, kind, stems, rng))

    chain = reduce(extend, zip(decks, decks[1:]), ())
    _, solo_from = solo_start(chain[-1] if chain else None, opening)
    first_bar = landed_bar(chain[-1], opening) - HALF_OVERLAP_BARS if chain else opening
    return chain, opening, closing_bar(decks[-1], first_bar, solo_from)
