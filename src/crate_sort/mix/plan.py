import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field, replace
from functools import partial, reduce
from typing import get_args

import numpy as np
from scipy.sparse import csr_matrix

from crate_sort import cluster, roles, suggest
from crate_sort.cluster import Track
from crate_sort.mix.keys import fold_bpm, key_score, shift_key
from crate_sort.mix.model import Choice, MixOptions, Phase

ARCS: dict[str, tuple[tuple[float, float], ...]] = {
    "journey": ((0.0, 0.3), (0.2, 0.45), (0.7, 0.8), (0.88, 0.95), (1.0, 0.65)),
    "rise": ((0.0, 0.2), (1.0, 0.9)),
    "peak": ((0.0, 0.7), (0.3, 0.9), (1.0, 0.95)),
    "warm-up": ((0.0, 0.15), (1.0, 0.5)),
    "closing": ((0.0, 0.75), (1.0, 0.4)),
    "flat": ((0.0, 0.5), (1.0, 0.5)),
}
PHASES: dict[str, tuple[tuple[float, Phase], ...]] = {
    "journey": ((0.2, "warm-up"), (0.7, "build"), (0.88, "peak"), (1.0, "release")),
    "rise": ((0.25, "warm-up"), (0.85, "build"), (1.0, "peak")),
    "peak": ((0.3, "build"), (1.0, "peak")),
    "warm-up": ((1.0, "warm-up"),),
    "closing": ((1.0, "release"),),
    "flat": ((1.0, "build"),),
}
PLAY_SCALE: dict[str, float] = {"warm-up": 1.25, "peak": 0.8}
PLAY_SHARE = 0.55
SLOT_BARS = (64, 160)
OVERLAP_BARS = 16
CLOSING_BARS = 48
DURATION_RANGE = (4 * 60.0, 15 * 60.0)
DEFAULT_FAMILY = "House"
TEMPO_PERCENTILES = (20, 80)
BEAM_WIDTH = 24
EXPANSIONS = 40
START_POOL = 8
WEIGHTS = {"sound": 0.45, "key": 0.2, "tempo": 0.15, "arc": 0.2}
THEME_WEIGHT = 0.4
CURRENT_WEIGHT = 0.66
PREVIOUS_WEIGHT = -0.06
LONG_TRACK = 5 * 60.0
LONG_BONUS = 0.03
NOISE = 0.02
BOOST_SCORE = 0.55
BOOST_GAP = 25 * 60.0
BOOST = "energy boost +1 semitone"
CLASH = "key clash"
SHIFTS = (0, 1, -1)
SHIFT_COST = 0.12
SHIFT_GAIN = 0.3
KEPT_BOOST = 1.0
BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
VERSION_WORDS = frozenset(
    {
        *("mix", "remix", "rmx", "dub", "edit", "version", "extended", "original", "vocal", "instrumental"),
        *("reprise", "rework", "vip", "club", "radio", "remaster", "remastered", "main"),
    }
)
VERSION_TOKEN = re.compile(r"v\d+|(?:19|20)\d\d")
BONUS_TRACK = ("bonus", "track")
DASHES = re.compile(r"\s+[-–—]\s+")
GENERIC = re.compile(r"(?:(?:untitled|intro|outro|interlude|track|song|side|[a-h])\s*)?\d*")
FEATURING = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s.*$", re.IGNORECASE)
CREDITS = re.compile(r"\s*[&,/+;]\s*|\s+(?:and|feat\.?|ft\.?|featuring|vs\.?|x|with|presents|pres\.)\s+", re.IGNORECASE)

Carry = tuple[np.ndarray, tuple[np.ndarray, ...]]
KeyStep = tuple[str | None, str | None, bool]


@dataclass(frozen=True)
class Crate:
    tracks: tuple[Track, ...]
    sound: np.ndarray = field(repr=False)
    drive: np.ndarray = field(repr=False)
    family: str
    families: tuple[str | None, ...]


@dataclass(frozen=True)
class Rules:
    key_run: float
    tempo: float
    artists: int


RULES = (
    Rules(6, suggest.PITCH_RANGE, 5),
    Rules(math.inf, suggest.PITCH_RANGE, 5),
    Rules(math.inf, 0.08, 5),
    Rules(math.inf, 0.08, 2),
)


@dataclass(frozen=True)
class Slot:
    start: float
    phase: Phase
    seconds: float
    reason: str
    overlap: float = 0.0
    boost: bool = False


@dataclass(frozen=True)
class State:
    order: tuple[int, ...]
    slots: tuple[Slot, ...]
    score: float
    theme: np.ndarray = field(repr=False)
    boosted_at: float = -math.inf
    done: bool = False
    stuck: bool = False

    @property
    def elapsed(self) -> float:
        return self.slots[-1].start + self.slots[-1].seconds - self.slots[-1].overlap

    @property
    def length(self) -> float:
        return self.slots[-1].start + self.slots[-1].seconds

    @property
    def mean(self) -> float:
        return self.score / max(len(self.order) - 1, 1)


@dataclass(frozen=True)
class Context:
    crate: Crate
    arc: tuple[tuple[float, float], ...]
    phases: tuple[tuple[float, Phase], ...]
    total: float
    tempo: tuple[float, float]
    bpm: np.ndarray = field(repr=False)
    durations: np.ndarray = field(repr=False)
    seconds: dict[str, np.ndarray] = field(repr=False)
    overlaps: np.ndarray = field(repr=False)
    closings: np.ndarray = field(repr=False)
    keys: np.ndarray = field(repr=False)
    names: tuple[str | None, ...] = field(repr=False)
    moves: np.ndarray = field(repr=False)
    scores: np.ndarray = field(repr=False)
    boosts: np.ndarray = field(repr=False)
    tunes: np.ndarray = field(repr=False)
    credits: np.ndarray = field(repr=False)
    blocked: np.ndarray = field(repr=False)
    rng: np.random.Generator = field(repr=False)


def plain(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9\s]+", "", folded).split())


def artists(credit: str | None) -> frozenset[str]:
    return frozenset(filter(None, (plain(name) for name in CREDITS.split(credit or ""))))


def title_words(title: str) -> tuple[str, ...]:
    segments = [tuple(plain(FEATURING.sub("", segment)).split()) for segment in DASHES.split(BRACKETS.sub(" ", title))]
    kept = [segments[0], *(segment for segment in segments[1:] if unversioned(segment) == segment)]
    return tuple(word for segment in kept for word in segment) or tuple(plain(title).split())


def versioned(word: str) -> bool:
    return word in VERSION_WORDS or VERSION_TOKEN.fullmatch(word) is not None


def unversioned(words: tuple[str, ...]) -> tuple[str, ...]:
    if words[-2:] == BONUS_TRACK:
        return unversioned(words[:-2])
    if len(words) >= 2 and words[-1].isdigit() and versioned(words[-2]):
        return unversioned(words[:-2])
    if words and versioned(words[-1]):
        return unversioned(words[:-1])
    return words


def tune(track: Track) -> str:
    words = title_words(track.title or "")
    if not words:
        return track.path
    base = " ".join(unversioned(words))
    if GENERIC.fullmatch(base):
        return "|".join((base or " ".join(words), *sorted(artists(track.artist))))
    return base


def credit_matrix(tracks: tuple[Track, ...]) -> np.ndarray:
    named = [sorted(artists(track.artist)) for track in tracks]
    vocabulary = {name: index for index, name in enumerate(dict.fromkeys(name for names in named for name in names))}
    rows = [row for row, names in enumerate(named) for _ in names]
    columns = [vocabulary[name] for names in named for name in names]
    shape = (len(tracks), max(len(vocabulary), 1))
    return csr_matrix((np.ones(len(rows), dtype=bool), (rows, columns)), shape=shape).toarray()


def slot_seconds(duration: float, bpm: float, phase: str) -> float:
    folded = fold_bpm(bpm)
    bars = duration * folded / 240
    slot = min(max(8 * math.floor(PLAY_SHARE * bars / 8 + 0.5), SLOT_BARS[0]), SLOT_BARS[1])
    return slot * PLAY_SCALE.get(phase, 1.0) * 240 / folded


def kept_family(tracks: list[Track], families: list[str | None], keep: frozenset[str]) -> str | None:
    counts = Counter(found for track, found in zip(tracks, families) if track.path in keep and found)
    return counts.most_common(1)[0][0] if counts else None


def crate(
    tracks: list[Track],
    sound: np.ndarray,
    classes: list[str],
    moods: dict[str, np.ndarray],
    family: str | None,
    keep: frozenset[str] = frozenset(),
) -> Crate:
    if family is not None and family not in roles.FAMILIES:
        raise ValueError(f"Unknown family {family!r}: choose from {', '.join(roles.FAMILIES)}")
    families = [roles.family(track, classes) for track in tracks]
    chosen = family or kept_family(tracks, families, keep) or DEFAULT_FAMILY
    danceable = moods["danceability"]
    members = [
        index
        for index, track in enumerate(tracks)
        if track.path in keep
        or (
            families[index] == chosen
            and track.bpm > 0
            and DURATION_RANGE[0] <= track.duration <= DURATION_RANGE[1]
            and danceable[index] >= roles.MIN_DANCEABLE
        )
    ]
    kept = [tracks[index] for index in members]
    drive = roles.drive(kept, {head: np.asarray(values)[members] for head, values in moods.items()})
    rows = cluster.normalise_rows(np.asarray(sound, dtype=np.float64)[members])
    return Crate(tuple(kept), rows, drive, chosen, tuple(families[index] for index in members))


def energy_target(arc: tuple[tuple[float, float], ...], t: float) -> float:
    return float(np.interp(t, [point[0] for point in arc], [point[1] for point in arc]))


def phase_at(phases: tuple[tuple[float, Phase], ...], t: float) -> Phase:
    return next((phase for bound, phase in phases if t < bound), phases[-1][1])


def target_bpm(context: Context, energy: float) -> float:
    low, high = context.tempo
    return low + (high - low) * energy


def tempo_gap(bpm: np.ndarray, target: float) -> np.ndarray:
    return np.abs(np.log(bpm / target)) / math.log1p(suggest.PITCH_RANGE)


def energy_gap(drive: np.ndarray, target: float) -> np.ndarray:
    return 2 * np.abs(drive - target)


def arc_for(arc: str, crate: Crate, start: int | None) -> tuple[tuple[float, float], ...]:
    if arc != "flat" or start is None:
        return ARCS[arc]
    level = float(crate.drive[start])
    return ((0.0, level), (1.0, level))


def codes(values: list[str]) -> np.ndarray:
    known = {value: code for code, value in enumerate(dict.fromkeys(value for value in values if value))}
    return np.array([known[value] if value else -1 for value in values], dtype=np.int64)


def key_tables(names: tuple[str | None, ...]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    moves = np.array([[suggest.key_move(a, b) is not None for b in names] for a in names], dtype=bool)
    scores = np.array([[key_score(a, b) for b in names] for a in names], dtype=np.float64)
    boosts = np.array([[a is not None and b is not None and shift_key(a, 1) == b for b in names] for a in names], dtype=bool)
    return moves, scores, boosts


def context_for(crate: Crate, options: MixOptions, excluded: frozenset[str], start: int | None, total: float) -> Context:
    tracks = crate.tracks
    names = (*sorted({track.key for track in tracks if track.key}), None)
    moves, scores, boosts = key_tables(names)
    bpm = np.array([fold_bpm(track.bpm) for track in tracks], dtype=np.float64)
    low, high = (float(value) for value in np.percentile(bpm, TEMPO_PERCENTILES)) if len(bpm) else (0.0, 0.0)
    return Context(
        crate=crate,
        arc=arc_for(options.arc, crate, start),
        phases=PHASES[options.arc],
        total=total,
        tempo=(low, high),
        bpm=bpm,
        durations=np.array([track.duration for track in tracks], dtype=np.float64),
        seconds={
            phase: np.array([slot_seconds(track.duration, track.bpm, phase) for track in tracks], dtype=np.float64)
            for phase in get_args(Phase)
        },
        overlaps=overlap_seconds(bpm),
        closings=CLOSING_BARS * 240 / bpm,
        keys=np.array([names.index(track.key) for track in tracks], dtype=np.int64),
        names=names,
        moves=moves,
        scores=scores,
        boosts=boosts,
        tunes=codes([tune(track) for track in tracks]),
        credits=credit_matrix(tracks),
        blocked=np.array([track.path in excluded for track in tracks], dtype=bool),
        rng=np.random.default_rng(options.seed),
    )


def theme_target(context: Context, state: State) -> np.ndarray:
    current = context.crate.sound[state.order[-1]]
    previous = context.crate.sound[state.order[-2]] if len(state.order) > 1 else current
    mixed = THEME_WEIGHT * state.theme / len(state.order) + CURRENT_WEIGHT * current + PREVIOUS_WEIGHT * previous
    return cluster.normalise_rows(mixed[np.newaxis])[0]


def key_run(context: Context, order: tuple[int, ...]) -> int:
    keys = context.keys[list(order)]
    if context.names[keys[-1]] is None:
        return 0
    changes = np.flatnonzero(keys != keys[-1])
    return len(keys) - (int(changes[-1]) + 1 if len(changes) else 0)


def recent_artists(context: Context, order: tuple[int, ...], window: int) -> np.ndarray:
    return np.flatnonzero(context.credits[np.array(order[max(len(order) - window, 0) :], dtype=np.int64)].any(axis=0))


def allowed(context: Context, state: State, rules: Rules) -> np.ndarray:
    current = state.order[-1]
    drive = context.crate.drive
    here = context.keys[current]
    boost_ready = state.elapsed - state.boosted_at >= BOOST_GAP
    keyed = context.moves[here, context.keys] | (context.boosts[here, context.keys] & boost_ready & (drive > drive[current]))
    paced = np.abs(np.log(context.bpm / context.bpm[current])) <= math.log1p(rules.tempo)
    fresh = ~np.isin(context.tunes, context.tunes[list(state.order)]) & ~context.blocked
    apart = ~context.credits[:, recent_artists(context, state.order, rules.artists)].any(axis=1)
    varied = (context.keys != here) | (key_run(context, state.order) < rules.key_run)
    return fresh & apart & paced & keyed & varied


def broken(context: Context, state: State, candidate: int) -> list[str]:
    strict = RULES[0]
    current = state.order[-1]
    ratio = float(context.bpm[candidate] / context.bpm[current])
    same_key = bool(context.keys[candidate] == context.keys[current])
    checks = {
        "long key run": same_key and key_run(context, state.order) >= strict.key_run,
        f"tempo jump {(ratio - 1) * 100:+.1f}%": abs(math.log(ratio)) > math.log1p(strict.tempo),
        "artist repeat": bool(context.credits[candidate, recent_artists(context, state.order, strict.artists)].any()),
    }
    return [note for note, found in checks.items() if found]


def key_label(current: str | None, candidate: str | None, boost: bool) -> str:
    if boost:
        return BOOST
    move = suggest.key_move(current, candidate)
    return move[0] if move else CLASH


def reason(context: Context, state: State, candidate: int, sound: float, boost: bool) -> str:
    tracks = context.crate.tracks
    current = state.order[-1]
    key = key_label(tracks[current].key, tracks[candidate].key, boost)
    energy = suggest.energy_note(float(context.crate.drive[candidate] - context.crate.drive[current]))
    return ", ".join([key, f"sound {sound:.2f}", energy, *broken(context, state, candidate)])


def overlap_seconds(bpm: float | np.ndarray) -> float | np.ndarray:
    return OVERLAP_BARS * 240 / bpm


def fitted(context: Context, candidates: np.ndarray, phase: Phase, start: float, fit: bool) -> tuple[np.ndarray, np.ndarray]:
    lengths = context.seconds[phase][candidates]
    remaining = context.total - start
    closing = (lengths >= remaining) & fit
    return np.where(closing, np.minimum(np.maximum(remaining, context.closings[candidates]), lengths), lengths), closing


def children(
    context: Context, state: State, candidates: np.ndarray, sound: np.ndarray, fit: bool = True
) -> tuple[State, ...]:
    here = context.keys[state.order[-1]]
    start = state.elapsed
    energy = energy_target(context.arc, start / context.total)
    phase = phase_at(context.phases, start / context.total)
    boost = context.boosts[here, context.keys[candidates]]
    scores = (
        WEIGHTS["sound"] * sound
        + WEIGHTS["key"] * np.where(boost, BOOST_SCORE, context.scores[here, context.keys[candidates]])
        + WEIGHTS["tempo"] * np.clip(1 - tempo_gap(context.bpm[candidates], target_bpm(context, energy)), 0, None)
        + WEIGHTS["arc"] * np.clip(1 - energy_gap(context.crate.drive[candidates], energy), 0, None)
        + np.where(context.durations[candidates] >= LONG_TRACK, LONG_BONUS, 0.0)
        + context.rng.gumbel(0.0, NOISE, len(candidates))
    )
    notes = list(map(partial(reason, context, state), candidates.tolist(), sound.tolist(), boost.tolist()))
    lengths, closing = fitted(context, candidates, phase, start, fit)
    overlaps = np.where(closing, 0.0, context.overlaps[candidates])
    return tuple(
        State(
            order=(*state.order, int(candidate)),
            slots=(*state.slots, Slot(start, phase, float(length), note, float(overlap), bool(lift))),
            score=state.score + float(score),
            theme=state.theme + context.crate.sound[candidate],
            boosted_at=start if lift else state.boosted_at,
            done=bool(last),
        )
        for candidate, lift, score, length, overlap, last, note in zip(candidates, boost, scores, lengths, overlaps, closing, notes)
    )


def expand(context: Context, state: State) -> tuple[State, ...]:
    if state.done:
        return (state,)
    mask = next((mask for rules in RULES for mask in [allowed(context, state, rules)] if mask.any()), None)
    if mask is None:
        return (replace(state, done=True, stuck=True),)
    similarity = context.crate.sound @ theme_target(context, state)
    indices = np.flatnonzero(mask)
    candidates = indices[np.argsort(-similarity[indices], kind="stable")[:EXPANSIONS]]
    return children(context, state, candidates, similarity[candidates])


def grow(context: Context, beam: tuple[State, ...]) -> tuple[State, ...]:
    if all(state.done for state in beam):
        return beam
    pool = [child for state in beam for child in expand(context, state)]
    return grow(context, tuple(sorted(pool, key=lambda state: (not state.stuck, state.mean), reverse=True)[:BEAM_WIDTH]))


def opening(context: Context, index: int, reason: str) -> State:
    phase = phase_at(context.phases, 0.0)
    lengths, closing = fitted(context, np.array([index]), phase, 0.0, True)
    overlap = 0.0 if closing[0] else float(context.overlaps[index])
    slot = Slot(0.0, phase, float(lengths[0]), reason, overlap)
    return State((index,), (slot,), 0.0, context.crate.sound[index], done=bool(closing[0]))


def first_track(context: Context, start: int | None) -> int | None:
    if start is not None:
        return start
    eligible = np.flatnonzero(~context.blocked)
    if not len(eligible):
        return None
    energy = energy_target(context.arc, 0.0)
    distance = energy_gap(context.crate.drive, energy) + tempo_gap(context.bpm, target_bpm(context, energy))
    return int(context.rng.choice(eligible[np.argsort(distance[eligible], kind="stable")[:START_POOL]]))


def choices(context: Context, state: State) -> tuple[Choice, ...]:
    def choice(index: int, slot: Slot) -> Choice:
        track = context.crate.tracks[index]
        energy = energy_target(context.arc, slot.start / context.total)
        return Choice(
            path=track.path,
            artist=track.artist,
            title=track.title,
            key=track.key,
            bpm=float(context.bpm[index]),
            family=context.crate.families[index] or context.crate.family,
            energy=float(context.crate.drive[index]),
            target=energy,
            target_bpm=target_bpm(context, energy),
            phase=slot.phase,
            reason=slot.reason,
            seconds=slot.seconds,
            boost=slot.boost,
        )

    return tuple(choice(index, slot) for index, slot in zip(state.order, state.slots))


def played_seconds(context: Context, order: list[int]) -> float:
    def step(elapsed: float, index: int) -> float:
        return elapsed + float(context.seconds[phase_at(context.phases, elapsed / context.total)][index] - context.overlaps[index])

    return reduce(step, order, 0.0) + float(context.overlaps[order[-1]])


def replay(context: Context, order: list[int]) -> State:
    def step(state: State, index: int) -> State:
        sound = np.array([float(context.crate.sound[index] @ theme_target(context, state))])
        return children(context, state, np.array([index]), sound, fit=False)[0]

    return reduce(step, order[1:], opening(context, order[0], "start"))


def replayed(crate: Crate, options: MixOptions, order: list[int]) -> tuple[Choice, ...]:
    if not order:
        return ()
    nominal = sum(slot_seconds(crate.tracks[index].duration, crate.tracks[index].bpm, "build") for index in order)
    draft = context_for(crate, options, frozenset(), order[0], max(nominal, 1.0))
    context = replace(draft, total=max(played_seconds(draft, order), 1.0))
    return choices(context, replay(context, order))


def sequence(
    crate: Crate,
    options: MixOptions,
    start: str | None = None,
    excluded: frozenset[str] = frozenset(),
    fixed: tuple[str, ...] = (),
    kept: tuple[str, ...] = (),
) -> tuple[Choice, ...]:
    positions = {track.path: index for index, track in enumerate(crate.tracks)}
    if fixed:
        order = [positions[path] for path in dict.fromkeys(fixed) if path in positions and path not in excluded]
        return replayed(crate, options, order)
    given = positions.get(start) if start is not None and start not in excluded else None
    context = context_for(crate, options, excluded, given, max(options.minutes * 60, 1.0))
    prefix = [positions[path] for path in dict.fromkeys(kept) if path in positions and path not in excluded]
    first = prefix[0] if prefix else first_track(context, given)
    if first is None:
        return ()
    final = grow(context, (replay(context, prefix) if prefix else opening(context, first, "start"),))
    return choices(context, max(final, key=lambda state: (min(state.length, context.total), state.mean)))


def key_shifts(keys: list[str | None], boosts: tuple[bool, ...] = ()) -> list[int]:
    if not keys:
        return []
    penalty = np.array([SHIFT_COST * (shift != 0) for shift in SHIFTS])
    planned = boosts or (False,) * (len(keys) - 1)
    kept = np.equal.outer(SHIFTS, SHIFTS)

    def pair(a: str | None, b: str | None, boosted: bool) -> np.ndarray:
        scores = np.array([[key_score(shift_key(a, s), shift_key(b, r)) for r in SHIFTS] for s in SHIFTS])
        return np.where(kept & boosted, KEPT_BOOST, scores)

    def forward(carry: Carry, keyed: KeyStep) -> Carry:
        scores, pointers = carry
        total = scores[:, np.newaxis] + pair(*keyed)
        return total.max(axis=0) - penalty, (*pointers, total.argmax(axis=0))

    steps = list(zip(keys, keys[1:], planned))
    scores, pointers = reduce(forward, steps, (-penalty, ()))
    last = int(np.argmax(scores))
    path = reduce(lambda found, back: (int(back[found[0]]), *found), reversed(pointers), (last,))
    shifts = [SHIFTS[index] for index in path]
    gain = float(scores[last]) - sum(float(pair(*step)[0, 0]) for step in steps)
    count = sum(1 for shift in shifts if shift)
    return shifts if count and gain >= SHIFT_GAIN * count else [0] * len(keys)
