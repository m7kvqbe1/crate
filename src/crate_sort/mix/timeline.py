import math
from functools import reduce
from itertools import accumulate, zip_longest

import numpy as np

from crate_sort.mix import lanes
from crate_sort.mix.model import BEATS_PER_BAR, Deck, Lane, Placement, Timeline, Transition

MAX_STEP = 0.02
MAX_STEP_BPM = 1.75
MAX_STRETCH = 0.06
TEMPO_GRID = 0.05
SPEED_UP_COST = 0.765
TARGET_WEIGHT = 0.3
RELAX_WEIGHT = 100.0
TOLERANCE = 1e-9

Viterbi = tuple[np.ndarray, tuple[np.ndarray, ...]]


def choices(bpm: float) -> np.ndarray:
    low = math.ceil(bpm * (1 - MAX_STRETCH) / TEMPO_GRID - TOLERANCE)
    high = math.floor(bpm * (1 + MAX_STRETCH) / TEMPO_GRID + TOLERANCE)
    return np.round(np.arange(low, high + 1) * TEMPO_GRID, 2)


def discomfort(tempo: np.ndarray, bpm: float) -> np.ndarray:
    factor = tempo / bpm
    return np.where(factor > 1, SPEED_UP_COST * (factor - 1), 1 / factor - 1)


def track_cost(tempo: np.ndarray, bpm: float, target: float) -> np.ndarray:
    pull = TARGET_WEIGHT * np.abs(tempo - target) / target if target > 0 else np.zeros_like(tempo)
    return discomfort(tempo, bpm) + pull


def excess(previous: np.ndarray, current: np.ndarray) -> np.ndarray:
    before, after = previous[:, None], current[None, :]
    ratio = np.maximum(np.abs(after / before - 1) - MAX_STEP, 0.0)
    return ratio + np.maximum(np.abs(after - before) - MAX_STEP_BPM, 0.0) / before


def step_cost(previous: np.ndarray, current: np.ndarray, reachable: np.ndarray, linked: bool) -> np.ndarray:
    if not linked:
        return np.zeros((len(previous), len(current)))
    over = excess(previous, current)
    within = over <= TOLERANCE
    return np.where(within, 0.0, np.inf) if (within & reachable[:, None]).any() else RELAX_WEIGHT * over


def forward(state: Viterbi, step: tuple[np.ndarray, np.ndarray, np.ndarray, bool]) -> Viterbi:
    totals, pointers = state
    previous, current, cost, linked = step
    options = totals[:, None] + step_cost(previous, current, np.isfinite(totals), linked)
    best = np.argmin(options, axis=0)
    return options[best, np.arange(len(current))] + cost, (*pointers, best)


def tempos(bpms: list[float], targets: list[float], linked: list[bool]) -> list[float]:
    if not bpms:
        return []
    grids = [choices(bpm) for bpm in bpms]
    costs = [track_cost(grid, bpm, target) for grid, bpm, target in zip(grids, bpms, targets)]
    links = [index < len(linked) and bool(linked[index]) for index in range(len(bpms) - 1)]
    totals, pointers = reduce(forward, zip(grids, grids[1:], costs[1:], links), (costs[0], ()))
    path = reduce(lambda path, pointer: (int(pointer[path[0]]), *path), reversed(pointers), (int(np.argmin(totals)),))
    return [float(grid[index]) for grid, index in zip(grids, path)]


def next_start(start: int, step: tuple[int, Transition]) -> int:
    first, transition = step
    return start + BEATS_PER_BAR * (transition.origin_bar - first + transition.gap_bars)


def early(index: int) -> str:
    if index == 0:
        return "transition 1 starts before the first deck does"
    return f"transition {index + 1} starts before the previous overlap has finished"


def problems(
    firsts: tuple[int, ...],
    lasts: tuple[int, ...],
    transitions: tuple[Transition, ...],
    origins: tuple[int, ...],
    readies: tuple[int, ...],
    end: int,
) -> list[str]:
    return [
        *(
            f"deck {index + 1} would end before it starts"
            for index, (first, last) in enumerate(zip(firsts, lasts))
            if last <= first
        ),
        *(
            f"transition {index + 1} needs an overlap or a gap, not both"
            for index, transition in enumerate(transitions)
            if min(transition.overlap_bars, transition.gap_bars) != 0
        ),
        *(early(index) for index, (origin, ready) in enumerate(zip(origins, readies)) if origin < ready),
        *([f"deck {len(firsts)} would end before the previous overlap has finished"] if end < readies[-1] else []),
    ]


def ramp(count: int, before: float, after: float) -> np.ndarray:
    steps = np.arange(count)
    return ((count - steps) * before + steps * after) / max(count, 1)


def moved(found: tuple[Lane, ...], offset: int) -> tuple[Lane, ...]:
    return tuple(lanes.shifted(lane, offset) for lane in found)


def build(
    decks: tuple[Deck, ...],
    transitions: tuple[Transition, ...],
    first_bar: int,
    last_bar: int,
    closing: tuple[Lane, ...],
) -> Timeline:
    if not decks or len(transitions) != len(decks) - 1:
        raise ValueError("need one transition between each pair of decks")
    firsts = (first_bar, *(transition.entry_bar for transition in transitions))
    lasts = (*(transition.exit_bar for transition in transitions), last_bar)
    starts = tuple(accumulate(zip(firsts, transitions), next_start, initial=0))
    origins = tuple(start + BEATS_PER_BAR * (t.origin_bar - first) for start, first, t in zip(starts, firsts, transitions))
    ends = tuple(start + BEATS_PER_BAR * (last - first) for start, first, last in zip(starts, firsts, lasts))
    readies = (0, *(max(start, end) for start, end in zip(starts[1:], ends)))
    found = problems(firsts, lasts, transitions, origins, readies, ends[-1])
    if found:
        raise ValueError(found[0])
    periods = [60.0 / deck.tempo for deck in decks]
    solos = [np.full(stop - ready, period) for stop, ready, period in zip((*origins, ends[-1]), readies, periods)]
    windows = [
        np.concatenate([ramp(BEATS_PER_BAR * t.overlap_bars, before, after), np.full(BEATS_PER_BAR * t.gap_bars, before)])
        for t, before, after in zip(transitions, periods, periods[1:])
    ]
    durations = np.concatenate([part for pair in zip_longest(solos, windows, fillvalue=np.empty(0)) for part in pair])
    incoming = ((), *(moved(t.incoming, origin) for t, origin in zip(transitions, origins)))
    outgoing = (*(moved(t.outgoing, origin) for t, origin in zip(transitions, origins)), moved(closing, ends[-1]))
    placements = tuple(
        Placement(deck, first, last, start, lanes.merged((*inward, *outward)))
        for deck, first, last, start, inward, outward in zip(decks, firsts, lasts, starts, incoming, outgoing)
    )
    return Timeline(placements, tuple(transitions), origins, tuple(durations.tolist()))


def seconds_at(timeline: Timeline, beat: float) -> float:
    if not timeline.beat_seconds:
        return 0.0
    index = min(max(math.floor(beat), 0), len(timeline.beat_seconds) - 1)
    return float(timeline.clock[index] + (beat - index) * timeline.beat_seconds[index])
