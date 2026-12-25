import re
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import reduce
from itertools import combinations
from typing import TYPE_CHECKING, NamedTuple

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from crate.vocabulary import (
    ADJECTIVES,
    ALIASES,
    COMPOUNDS,
    CROSSOVER,
    CROSSOVER_OK,
    DEEP_TECH,
    ELECTRONIC_FAMILY,
    ERA_DISPLAY,
    FAMILY_DISPLAY,
    FAMILY_HEAD,
    FLAVOUR,
    FOLDER_SYNONYMS,
    GENRE_DISPLAY,
    GENRE_FAMILY,
    NOUN_MODIFIERS,
    STEMS,
    SYNONYMS,
    TOKEN_FORMS,
    UNNAMED,
)

if TYPE_CHECKING:
    from crate.cluster import Track

TAG_TRUE = 0.5
HEARD_TRUE = 0.65
HEARD_LIFT = 3.0
HEARD_TOP = 5
FAMILY_TRUE = 0.5
FALLBACK_SHARE = 0.6
RELATIVE_CORRELATION = 0.3
NEIGHBOURS = 10
CORE_SHARE = 0.6
LOOSE_HOMOGENEITY = 0.25
LOOSE_CORE = 0.15
BARS = 5
CHUNK = 1024
CROSSOVER_SCORE = 0.4
BEATLESS_SHARE = 0.5
VOCAL_SHARE = 0.6
VOCAL_SIBLINGS = 1.25
VOCAL_MACHINE = 0.75
MACHINE_STYLES = ("Electro", "Techno")
TEMPO_GAP = 4.0
TEMPO_AUC = 0.75
TEMPO_SHARE = 0.6
TEMPO_TRACKS = 5
ERA_SHARE = 2 / 3
ERA_LIFT = 1.5
ERA_DATED = 0.5
FIRST_YEAR = 1900
LOOKALIKES = 4
KAPPA = 20.0
RATE_FLOOR = 1e-4
Z_DISTINCT = 2.0
Z_FLOOR = -1.0
MAX_MODIFIERS = 3
MAX_STYLE_WORDS = 2
COST_CLASH = 1000.0
CLASH_WEIGHT = {"same name": 3.0, "same words": 2.0, "nested": 1.0}
COST_WORD = 10.0
COST_TIER = {2: 0.0, 1: 2.0, 0: 4.0}
COST_ERA = 0.5
LIFT_BONUS = 0.1
MAX_LIFT = 3.0
STYLE_KINDS = frozenset({"sub", "adj", "cross"})
LOOSE_KINDS = frozenset({"cross", "era", "tempo", "voice", "rhythm"})
ONE_EACH = ("tempo", "era", "voice")
BANNED = frozenset({"style:gangsta"})
TIER = {"tags+heard": 2, "tags": 1, "heard": 0}
SHOWN = {"Breakbeat": "Breaks"}
FAMILY_NOUN = {**FAMILY_DISPLAY, "breakbeat": "Breaks"}
OTHER_FAMILY_WORDS = {shown.lower() for shown in FAMILY_DISPLAY.values()} | {"soul", "funk"}
WORD_BREAK = re.compile(r"[\s/\-&,()]+")
STOP_WORDS = frozenset({"and", "n", "the"})


@dataclass(frozen=True)
class Library:
    keys: list[str]
    display: list[str]
    family_of: list[str]
    tag: np.ndarray
    heard: np.ndarray
    heard_rate: np.ndarray
    confirmed: np.ndarray
    families: list[str]
    family_index: np.ndarray
    fam_tag: np.ndarray
    fam_top1: np.ndarray
    fam_either5: np.ndarray
    fam_either5_rate: np.ndarray
    space: np.ndarray
    neighbours: np.ndarray
    activations: np.ndarray
    short_names: list[str]
    decade: np.ndarray
    decades: dict[int, float]
    vocal: np.ndarray
    beatless: np.ndarray
    bpm: np.ndarray
    gridded: np.ndarray


@dataclass(frozen=True)
class Crate:
    rows: np.ndarray
    tag: np.ndarray
    heard: np.ndarray
    by_tags: np.ndarray
    by_ear: np.ndarray
    fam_either: np.ndarray
    fam_either5: np.ndarray
    fam_score: np.ndarray
    vocal: float
    beatless: float
    leading: str
    loose: bool


@dataclass(frozen=True)
class Head:
    key: str
    display: str
    kind: str
    source: str


@dataclass(frozen=True)
class Word:
    key: str
    display: str
    kind: str
    evidence: np.ndarray
    coverage: float
    source: str
    z: float = 0.0
    lift: float = 0.0


@dataclass(frozen=True)
class Entry:
    family: str
    head: Head
    pool: list[Word]
    siblings: list[int]
    near: list[int]
    pinned: str | None = None


@dataclass(frozen=True)
class Saved:
    name: str
    folder: str
    auto_name: bool
    auto_folder: bool


class Steady(NamedTuple):
    names: list[tuple[str, str] | None]
    twins: dict[int, int]


@dataclass(frozen=True)
class Option:
    crate: int
    words: tuple[Word, ...]
    name: str
    tokens: frozenset[str]
    stems: frozenset[str]
    cost: float


def canonical(style: str) -> str:
    key = ALIASES.get(style.strip().lower(), style.strip().lower())
    return SYNONYMS.get(key, (key, ""))[0]


def genre_key(genre: str) -> str:
    return GENRE_DISPLAY.get(genre, genre).lower()


def tokens(text: str) -> set[str]:
    return {token for token in WORD_BREAK.split(text.lower()) if token and token not in STOP_WORDS}


def folder_words(family: str) -> set[str]:
    return tokens(FAMILY_DISPLAY[family]) | FOLDER_SYNONYMS.get(family, set())


def strip(display: str, family: str) -> str | None:
    banned = folder_words(family)
    parts = display.split()
    if any(len(part.split("-")) > 1 and {piece.lower() for piece in part.split("-")} & banned for part in parts):
        return None
    kept = " ".join(part for part in parts if part.lower() not in banned)
    shown = "Techy" if kept == "Tech" else kept
    return shown if shown and shown.lower() not in OTHER_FAMILY_WORDS else None


def spellings(tracks: Sequence["Track"], classes: list[str]) -> Iterator[tuple[str, str, int, str]]:
    for name in classes:
        genre, _, style = name.partition("---")
        yield canonical(style), style, 1, "style"
        if genre_key(genre) not in UNNAMED:
            yield genre_key(genre), GENRE_DISPLAY.get(genre, genre), 1, "genre"
    for track in tracks:
        for style in track.styles:
            yield canonical(style), style, 3, "style"
        for genre in track.genres:
            yield genre_key(genre), GENRE_DISPLAY.get(genre, genre), 1, "genre"


def terms(tracks: Sequence["Track"], classes: list[str]) -> tuple[list[str], list[str]]:
    shown: defaultdict[str, Counter[str]] = defaultdict(Counter)
    kinds: defaultdict[str, set[str]] = defaultdict(set)
    for key, spelling, weight, kind in spellings(tracks, classes):
        shown[key][spelling] += weight
        kinds[key].add(kind)
    fixed = dict(SYNONYMS.values())
    bare = [key for key in sorted(shown) if key not in UNNAMED]
    return (
        [f"{'genre' if kinds[key] == {'genre'} else 'style'}:{key}" for key in bare],
        [fixed.get(key) or shown[key].most_common(1)[0][0] for key in bare],
    )


def tagged(tracks: Sequence["Track"], column: dict[str, int]) -> np.ndarray:
    tag = np.zeros((len(tracks), len(column)), dtype=bool)
    for row, track in enumerate(tracks):
        named = [canonical(style) for style in track.styles] + [genre_key(genre) for genre in track.genres]
        tag[row, [column[key] for key in named if key in column]] = True
    return tag


def heard_in_top(activations: np.ndarray, classes: list[str], column: dict[str, int]) -> np.ndarray:
    class_style = np.array([column[canonical(name.split("---")[1])] for name in classes])
    class_genre = np.array([column.get(genre_key(name.split("---")[0]), -1) for name in classes])
    top = np.argsort(-activations, axis=1)[:, :HEARD_TOP]
    rows = np.broadcast_to(np.arange(len(activations))[:, None], top.shape)
    genres = class_genre[top]
    heard = np.zeros((len(activations), len(column)), dtype=bool)
    heard[rows, class_style[top]] = True
    heard[rows[genres >= 0], genres[genres >= 0]] = True
    return heard


def commonest_family(tracks: Sequence["Track"], tagged_rows: np.ndarray) -> str:
    genres = Counter(genre for row in tagged_rows for genre in tracks[row].genres)
    common = [genre for genre, _ in genres.most_common() if genre != "Electronic"]
    return GENRE_FAMILY.get(common[0], "electronic") if common else "electronic"


def column_family(key: str, class_genres: list[str], tracks: Sequence["Track"], tagged_rows: np.ndarray) -> str:
    kind, _, value = key.partition(":")
    others = [genre for genre in class_genres if genre != "Electronic"]
    if kind == "genre":
        return next((family for genre, family in GENRE_FAMILY.items() if genre_key(genre) == value), "electronic")
    if value in ELECTRONIC_FAMILY:
        return ELECTRONIC_FAMILY[value]
    if others:
        return GENRE_FAMILY.get(others[0], "electronic")
    return "electronic" if class_genres else commonest_family(tracks, tagged_rows)


def class_families(classes: list[str], keys: list[str], family_of: list[str]) -> np.ndarray:
    position = {key: index for index, key in enumerate(keys)}

    def family(name: str) -> str:
        genre, _, style = name.partition("---")
        key = f"style:{canonical(style)}"
        if genre != "Electronic":
            return GENRE_FAMILY.get(genre, "electronic")
        return ELECTRONIC_FAMILY.get(canonical(style), family_of[position[key]] if key in position else "electronic")

    return np.array([family(name) for name in classes])


def by_family(matrix: np.ndarray, family_of: list[str], families: list[str]) -> np.ndarray:
    return np.stack([matrix[:, [j for j, family in enumerate(family_of) if family == name]].any(axis=1) for name in families], axis=1)


def shown_word(display: str, family: str) -> str:
    return (strip(display, family) if family in FAMILY_DISPLAY else None) or display


def relatives(keys: list[str], display: list[str], family_of: list[str], activations: np.ndarray, classes: list[str]) -> list[list[int]]:
    mean = activations.mean(axis=0)
    columns: dict[str, int] = {}
    for index, name in enumerate(classes):
        key = f"style:{canonical(name.partition('---')[2])}"
        if key not in columns or mean[index] > mean[columns[key]]:
            columns[key] = index

    def correlated(j: int, k: int) -> bool:
        with np.errstate(invalid="ignore", divide="ignore"):
            return float(np.corrcoef(activations[:, columns[keys[j]]], activations[:, columns[keys[k]]])[0, 1]) >= RELATIVE_CORRELATION

    def found(j: int) -> list[int]:
        word = tokens(shown_word(display[j], family_of[j]))
        if not (keys[j].startswith("style:") and keys[j] in columns and word):
            return []
        return [
            k for k, other in enumerate(keys)
            if k != j and other.startswith("style:") and other in columns and word <= tokens(display[k]) and correlated(j, k)
        ]

    return [found(j) for j in range(len(keys))]


def confirmed(tracks: Sequence["Track"], tag: np.ndarray, heard: np.ndarray, related: list[list[int]]) -> np.ndarray:
    discogs = np.array([track.style_source == "discogs" and len(track.styles) > 0 for track in tracks])
    support = np.stack([tag[:, [j, *others]].any(axis=1) for j, others in enumerate(related)], axis=1)
    hearing = heard & discogs[:, None]
    return (hearing & support).sum(axis=0) > 0


def centred(tracks: Sequence["Track"]) -> np.ndarray:
    embedded = normalise_rows(np.array([track.embedding for track in tracks]))
    return normalise_rows(embedded - embedded.mean(axis=0))


def normalise_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(norms == 0, 1, norms)


def decades(decade: np.ndarray) -> dict[int, float]:
    dated = decade[decade > 0]
    return {int(value): float((dated == value).mean()) for value in np.unique(dated)}


def beatless(tracks: Sequence["Track"], classes: list[str], gridless: frozenset[str], kickless: frozenset[str]) -> frozenset[str]:
    genres = sorted({name.split("---")[0] for name in classes})
    activations = np.array([track.activations for track in tracks]).reshape(len(tracks), len(classes))
    loudest = np.stack([activations[:, [name.split("---")[0] == genre for name in classes]].sum(axis=1) for genre in genres], axis=1)
    electronic = frozenset(track.path for track, top in zip(tracks, loudest.argmax(axis=1)) if genres[top] == "Electronic")
    return gridless | (kickless & electronic)


def library(
    tracks: Sequence["Track"],
    classes: list[str],
    vocal: frozenset[str] = frozenset(),
    silent: frozenset[str] = frozenset(),
    tempos: Mapping[str, float] | None = None,
) -> Library:
    keys, display = terms(tracks, classes)
    column = {key.partition(":")[2]: index for index, key in enumerate(keys)}
    activations = np.array([track.activations for track in tracks]).reshape(len(tracks), len(classes))
    tag = tagged(tracks, column)
    heard = heard_in_top(activations, classes, column)
    class_genres: defaultdict[str, list[str]] = defaultdict(list)
    for name in classes:
        genre, _, style = name.partition("---")
        class_genres[f"style:{canonical(style)}"].append(genre)
    family_of = [column_family(key, class_genres.get(key, []), tracks, np.flatnonzero(tag[:, j])) for j, key in enumerate(keys)]
    families = sorted(set(family_of) | set(FAMILY_HEAD))
    fam_tag = by_family(tag, family_of, families)
    fam_either5 = fam_tag | by_family(heard, family_of, families)
    top_family = class_families(classes, keys, family_of)[activations.argmax(axis=1)]
    precise = activations.astype(np.float64)
    tempo_of = tempos or {}
    years = np.array([track.year for track in tracks], dtype=int).reshape(len(tracks))
    decade = np.where(years >= FIRST_YEAR, (years // 10) * 10, 0)
    space = centred(tracks)
    return Library(
        keys=keys,
        display=display,
        family_of=family_of,
        tag=tag,
        heard=heard,
        heard_rate=heard.mean(axis=0),
        confirmed=confirmed(tracks, tag, heard, relatives(keys, display, family_of, precise, classes)),
        families=families,
        family_index=np.array([families.index(family) for family in family_of], dtype=int).reshape(len(family_of)),
        fam_tag=fam_tag,
        fam_top1=top_family[:, None] == np.array(families)[None, :],
        fam_either5=fam_either5,
        fam_either5_rate=fam_either5.mean(axis=0),
        space=space,
        neighbours=neighbours(space),
        activations=precise,
        short_names=[name.split("---")[-1] for name in classes],
        decade=decade,
        decades=decades(decade),
        vocal=np.array([track.path in vocal for track in tracks], dtype=bool),
        beatless=np.array([track.path in silent for track in tracks], dtype=bool),
        bpm=np.array([tempo_of.get(track.path, np.nan) for track in tracks], dtype=float),
        gridded=np.array([track.path in tempo_of for track in tracks], dtype=bool),
    )


def nearest(space: np.ndarray, chunk: np.ndarray, count: int) -> np.ndarray:
    similarity = space[chunk] @ space.T
    similarity[np.arange(len(chunk)), chunk] = -np.inf
    return np.argpartition(-similarity, count, axis=1)[:, :count]


def neighbours(space: np.ndarray) -> np.ndarray:
    if len(space) < 2:
        return np.zeros((len(space), 0), dtype=int)
    count = min(NEIGHBOURS, len(space) - 1)
    return np.vstack([nearest(space, chunk, count) for chunk in np.array_split(np.arange(len(space)), -(-len(space) // CHUNK))])


def fit(lib: Library, groups: list[list[int]]) -> list[tuple[float, float]]:
    labels = np.full(len(lib.space), -1)
    for number, group in enumerate(groups):
        labels[group] = number
    members = np.flatnonzero(labels >= 0)
    share = (labels[lib.neighbours[members]] == labels[members][:, None]).mean(axis=1)

    def homogeneity(group: list[int]) -> float:
        total = lib.space[group].astype(np.float64).sum(axis=0)
        return float((total @ total - len(group)) / max(len(group) * (len(group) - 1), 1))

    return [(homogeneity(group), float((share[labels[members] == number] >= CORE_SHARE).mean())) for number, group in enumerate(groups)]


def leading(lib: Library, rows: np.ndarray) -> str:
    mean = lib.activations[rows].mean(axis=0)
    pooled: dict[str, float] = {}
    for name, value in zip(lib.short_names, mean):
        pooled[name] = pooled.get(name, 0.0) + float(value)
    return max(pooled, key=lambda name: pooled[name])


def crate(lib: Library, group: list[int], loose: bool = False) -> Crate:
    rows = np.array(group, dtype=int)
    tag = lib.tag[rows].mean(axis=0)
    heard = lib.heard[rows].mean(axis=0)
    fam_tag = lib.fam_tag[rows].mean(axis=0)
    fam_top1 = lib.fam_top1[rows].mean(axis=0)
    return Crate(
        rows=rows,
        tag=tag,
        heard=heard,
        by_tags=tag >= TAG_TRUE,
        by_ear=(heard >= HEARD_TRUE) & (heard >= HEARD_LIFT * lib.heard_rate) & lib.confirmed,
        fam_either=(lib.fam_tag[rows] | lib.fam_top1[rows]).mean(axis=0),
        fam_either5=lib.fam_either5[rows].mean(axis=0),
        fam_score=(fam_tag + fam_top1) / 2,
        vocal=float(lib.vocal[rows].mean()),
        beatless=float(lib.beatless[rows].mean()),
        leading=leading(lib, rows),
        loose=loose,
    )


def source(found: Crate, j: int) -> str | None:
    by_tags, by_ear = bool(found.by_tags[j]), bool(found.by_ear[j])
    return "tags+heard" if by_tags and by_ear else "tags" if by_tags else "heard" if by_ear else None


def coverage(found: Crate, j: int) -> float:
    return float(max(found.tag[j] if found.by_tags[j] else 0.0, found.heard[j] if found.by_ear[j] else 0.0))


def family_true(lib: Library, found: Crate, family: int) -> bool:
    return bool(found.fam_either[family] >= FAMILY_TRUE or (found.by_tags | found.by_ear)[lib.family_index == family].any())


def folder(lib: Library, found: Crate) -> int:
    named = [family for family, name in enumerate(lib.families) if name in FAMILY_HEAD]
    true = [family for family in named if family_true(lib, found, family)]
    if true:
        return max(true, key=lambda family: (found.fam_score[family], found.fam_either5[family]))
    fallback = [
        family for family in named
        if found.fam_either5[family] >= FALLBACK_SHARE and found.fam_either5[family] >= HEARD_LIFT * lib.fam_either5_rate[family]
    ]
    return max(fallback or named, key=lambda family: (found.fam_either5[family], found.fam_score[family]))


def heads(lib: Library, found: Crate, family: str) -> list[Head]:
    candidates = sorted(
        (
            j for j, key in enumerate(lib.keys)
            if lib.family_of[j] == family and key != FAMILY_HEAD.get(family) and key not in BANNED and source(found, j)
            and (not found.loose or source(found, j) == "tags+heard")
        ),
        key=lambda j: (-TIER[source(found, j) or ""], -(found.tag[j] + found.heard[j]) / 2, SHOWN.get(lib.display[j], lib.display[j])),
    )
    subs = [Head(lib.keys[j], SHOWN.get(lib.display[j], lib.display[j]), "sub-genre", source(found, j) or "") for j in candidates]
    true = family_true(lib, found, lib.families.index(family))
    whole = Head(FAMILY_HEAD[family], FAMILY_NOUN[family], "family", "family" if true else "fallback")
    return [*subs, whole] if true or not subs else subs


def head(lib: Library, found: Crate, family: str) -> Head:
    return heads(lib, found, family)[0]


def crates(lib: Library, groups: list[list[int]]) -> list[Crate]:
    return [
        crate(lib, group, homogeneity < LOOSE_HOMOGENEITY or core < LOOSE_CORE)
        for group, (homogeneity, core) in zip(groups, fit(lib, groups) if groups else [])
    ]


def evidence(lib: Library, j: int, how: str) -> np.ndarray:
    return {"tags": lib.tag[:, j], "heard": lib.heard[:, j], "tags+heard": lib.tag[:, j] | lib.heard[:, j]}[how]


def crossover(lib: Library, found: Crate, family: int, display: str) -> Word | None:
    name = lib.families[family]
    if found.fam_either[family] >= FAMILY_TRUE and found.fam_score[family] >= CROSSOVER_SCORE:
        return Word(FAMILY_HEAD[name], display, "cross", lib.fam_tag[:, family] | lib.fam_top1[:, family], float(found.fam_either[family]), "family")
    j = lib.keys.index(FAMILY_HEAD[name]) if FAMILY_HEAD[name] in lib.keys else None
    how = source(found, j) if j is not None else None
    return Word(lib.keys[j], display, "cross", evidence(lib, j, how), coverage(found, j), how) if j is not None and how else None


def style_words(lib: Library, found: Crate, family: str) -> Iterator[Word]:
    for j, key in enumerate(lib.keys):
        how = source(found, j)
        if not how:
            continue
        shown = strip(lib.display[j], family) if lib.family_of[j] == family and key != FAMILY_HEAD.get(family) else None
        if shown:
            yield Word(key, shown, "sub", evidence(lib, j, how), coverage(found, j), how)
        if key in ADJECTIVES and family in ADJECTIVES[key][1]:
            yield Word(key, ADJECTIVES[key][0], "adj", evidence(lib, j, how), coverage(found, j), how)
    for index, other in enumerate(lib.families):
        crossed = crossover(lib, found, index, CROSSOVER[other]) if other != family and other in CROSSOVER_OK.get(family, set()) and other in CROSSOVER else None
        if crossed:
            yield crossed
    if found.beatless >= BEATLESS_SHARE:
        yield Word("rhythm:beatless", "Beatless", "rhythm", lib.beatless, found.beatless, "beat grid")


def candidate_words(lib: Library, found: Crate, family: str) -> list[Word]:
    banned = folder_words(family)

    def keep(words: dict[str, Word], word: Word) -> dict[str, Word]:
        better = word.display not in words or words[word.display].coverage < word.coverage
        return {**words, word.display: word} if better and not tokens(word.display) & banned else words

    return list(reduce(keep, style_words(lib, found, family), {}).values())


def era_words(lib: Library, found: Crate) -> list[Word]:
    years = lib.decade[found.rows]
    dated = years[years > 0]
    if len(dated) < ERA_DATED * len(found.rows):
        return []
    return [
        Word(f"era:{decade}", ERA_DISPLAY[decade], "era", lib.decade == decade, share, "year")
        for decade, count in Counter(dated.tolist()).items()
        for share in [count / len(dated)]
        if share >= ERA_SHARE and share >= ERA_LIFT * lib.decades[decade] and decade in ERA_DISPLAY
    ]


def vocal_word(lib: Library, found: Crate, siblings: list[Crate]) -> Word | None:
    reference = float(np.mean([sibling.vocal for sibling in siblings])) if siblings else float(lib.vocal.mean())
    needed = max(VOCAL_SHARE, VOCAL_SIBLINGS * reference, VOCAL_MACHINE if found.leading in MACHINE_STYLES else 0.0)
    return Word("voice:vocal", "Vocal", "voice", lib.vocal, found.vocal, "voice model") if found.vocal >= needed else None


def tempo_word(lib: Library, found: Crate, siblings: list[Crate]) -> Word | None:
    mine = lib.bpm[found.rows][lib.gridded[found.rows]]
    theirs = np.concatenate([lib.bpm[sibling.rows][lib.gridded[sibling.rows]] for sibling in siblings]) if siblings else mine[:0]
    if len(mine) < TEMPO_TRACKS or len(theirs) < TEMPO_TRACKS:
        return None
    gap = float(np.median(mine) - np.median(theirs))
    auc = float((mine[:, None] > theirs[None, :]).mean() + 0.5 * (mine[:, None] == theirs[None, :]).mean())
    offset = float(np.median(mine) - np.median(np.concatenate([mine, theirs])))
    middle = (np.median(mine) + np.median(theirs)) / 2
    fast, slow = float((mine > middle).mean()), float((mine < middle).mean())
    if gap >= TEMPO_GAP and auc >= TEMPO_AUC and offset >= TEMPO_GAP / 2 and fast >= TEMPO_SHARE:
        return Word("tempo:fast", "Fast", "tempo", lib.gridded & (lib.bpm > middle), fast, "beat grids")
    if gap <= -TEMPO_GAP and auc <= 1 - TEMPO_AUC and offset <= -TEMPO_GAP / 2 and slow >= TEMPO_SHARE:
        return Word("tempo:slow", "Slow", "tempo", lib.gridded & (lib.bpm < middle), slow, "beat grids")
    return None


def stems(text: str) -> frozenset[str]:
    return frozenset(STEMS.get(token, token) for token in tokens(text))


def name_tokens(text: str) -> frozenset[str]:
    joined = reduce(lambda text, compound: text.replace(compound, COMPOUNDS[compound].replace("-", "_")), COMPOUNDS, text.lower())
    return frozenset(TOKEN_FORMS.get(token, token) for token in WORD_BREAK.split(joined) if token and token not in STOP_WORDS)


def pool(lib: Library, found: Crate, family: str, top: Head, siblings: list[Crate]) -> list[Word]:
    extras = [word for word in (vocal_word(lib, found, siblings), tempo_word(lib, found, siblings)) if word]
    words = [replace(word, display=SHOWN.get(word.display, word.display)) for word in candidate_words(lib, found, family)]
    allowed = [word for word in [*words, *era_words(lib, found), *extras] if not found.loose or word.kind in LOOSE_KINDS or word.source == "tags+heard"]
    return [word for word in allowed if word.key not in BANNED and word.key != top.key and not stems(word.display) & stems(top.display)]


def fightin_words(inside: float, size: int, outside: float, others: int, rate: float) -> float:
    a, b = KAPPA * rate, KAPPA * (1 - rate)
    p_in, p_bg = (inside + a) / (size + KAPPA), (outside + a) / (others + KAPPA)
    delta = np.log(p_in / (1 - p_in)) - np.log(p_bg / (1 - p_bg))
    return float(delta / np.sqrt(1 / (inside + a) + 1 / (max(size - inside, 0) + b) + 1 / (outside + a) + 1 / (max(others - outside, 0) + b)))


def scored(lib: Library, words: list[Word], found: Crate, rivals: list[Crate]) -> list[Word]:
    rows = np.concatenate([rival.rows for rival in rivals]) if rivals else np.setdiff1d(np.arange(len(lib.tag)), found.rows)

    def score(word: Word) -> Word:
        rate = float(np.clip(word.evidence.mean(), RATE_FLOOR, 1 - RATE_FLOOR))
        inside, outside = float(word.evidence[found.rows].sum()), float(word.evidence[rows].sum())
        p_in = (inside + KAPPA * rate) / (len(found.rows) + KAPPA)
        p_bg = (outside + KAPPA * rate) / (len(rows) + KAPPA)
        return replace(word, z=fightin_words(inside, len(found.rows), outside, len(rows), rate), lift=float(np.log(p_in / p_bg)))

    return [score(word) for word in words]


def order(word: Word) -> int:
    return {"tempo": 0, "era": 1, "voice": 2, "rhythm": 2}.get(word.kind, 3 if word.display in FLAVOUR else 4)


def render(top: Head, words: Sequence[Word]) -> str:
    deep_tech = DEEP_TECH <= {top.key} | {word.key for word in words}
    shown = [word for word in words if not (deep_tech and word.key in DEEP_TECH)]
    before = [word.display for word in sorted(shown, key=lambda word: (order(word), word.display)) if word.display not in NOUN_MODIFIERS]
    nouns = [word.display for word in shown if word.display in NOUN_MODIFIERS]
    return " & ".join([" ".join([*before, "Deep Tech House" if deep_tech else top.display]), *nouns])


def clash(first: str, second: str) -> str | None:
    if first == second:
        return "same name"
    if stems(first) == stems(second):
        return "same words"
    return "nested" if name_tokens(first) < name_tokens(second) or name_tokens(second) < name_tokens(first) else None


def tier(word: Word) -> int:
    return 2 if word.z >= Z_DISTINCT else 1 if word.z >= Z_FLOOR else 0


def word_cost(word: Word) -> float:
    return COST_WORD + COST_TIER[tier(word)] + (COST_ERA if word.kind == "era" else 0.0) - LIFT_BONUS * float(np.clip(word.lift, 0, MAX_LIFT))


def valid(words: tuple[Word, ...]) -> bool:
    slots = ["voice" if word.kind == "rhythm" else word.kind for word in words]
    roots = [stems(word.display) for word in words]
    return (
        len(words) <= MAX_MODIFIERS
        and all(slots.count(slot) <= 1 for slot in ONE_EACH)
        and sum(word.kind in STYLE_KINDS for word in words) <= MAX_STYLE_WORDS
        and sum(word.display in NOUN_MODIFIERS for word in words) <= 1
        and not any(roots[i] & roots[j] for i, j in combinations(range(len(roots)), 2))
    )


def bare(entry: Entry, words: tuple[Word, ...]) -> bool:
    return bool(entry.siblings) and not words and entry.head.kind == "family"


def word_sets(words: Sequence[Word]) -> Iterator[tuple[Word, ...]]:
    return (chosen for size in range(MAX_MODIFIERS + 1) for chosen in combinations(words, size) if valid(chosen))


def options(number: int, entry: Entry) -> list[Option]:
    if entry.pinned is not None:
        return [Option(number, (), entry.pinned, name_tokens(entry.pinned), stems(entry.pinned), 0.0)]
    return [
        Option(number, words, name, name_tokens(name), stems(name), sum(map(word_cost, words)) + (COST_CLASH if bare(entry, words) else 0.0))
        for words in word_sets(entry.pool)
        for name in [render(entry.head, words)]
    ]


def option_clash(first: Option, second: Option) -> str | None:
    if first.name == second.name:
        return "same name"
    if first.stems == second.stems:
        return "same words"
    return "nested" if first.tokens < second.tokens or second.tokens < first.tokens else None


def solve(entries: list[Entry], similarity: np.ndarray) -> list[tuple[Word, ...]]:
    choices = [option for number, entry in enumerate(entries) for option in options(number, entry)]
    index = [[i for i, option in enumerate(choices) if option.crate == number] for number in range(len(entries))]
    roots = [frozenset().union(*(choices[i].stems for i in found)) for found in index]
    rows: list[tuple[int, int, int]] = []
    pairs: list[tuple[int, int, str]] = []
    for a, b in combinations(range(len(entries)), 2):
        if not roots[a] & roots[b]:
            continue
        slack: dict[str, int] = {}
        for i in index[a]:
            for j in index[b]:
                why = option_clash(choices[i], choices[j])
                if why is None:
                    continue
                if why not in slack:
                    slack[why] = len(pairs)
                    pairs.append((a, b, why))
                rows.append((i, j, slack[why]))
    width = len(choices)
    clash_cells = [(row, column, value) for row, (i, j, k) in enumerate(rows) for column, value in ((i, 1.0), (j, 1.0), (width + k, -1.0))]
    choice_cells = [(len(rows) + number, i, 1.0) for number, found in enumerate(index) for i in found]
    cells = clash_cells + choice_cells
    matrix = coo_matrix(
        ([value for _, _, value in cells], ([row for row, _, _ in cells], [column for _, column, _ in cells])),
        shape=(len(rows) + len(entries), width + len(pairs)),
    ).tocsr()
    cost = np.array([option.cost for option in choices] + [COST_CLASH * CLASH_WEIGHT[why] * (2.0 - similarity[a, b]) for a, b, why in pairs])
    result = milp(
        cost,
        constraints=LinearConstraint(matrix, np.r_[np.full(len(rows), -np.inf), np.ones(len(entries))], np.ones(len(rows) + len(entries))),
        integrality=np.ones(width + len(pairs)),
        bounds=Bounds(np.zeros(width + len(pairs)), np.ones(width + len(pairs))),
    )
    if result.x is None:
        return [() for _ in entries]
    return [tuple(sorted(choices[max(found, key=lambda i: result.x[i])].words, key=lambda word: (order(word), word.display))) for found in index]


def similarities(lib: Library, groups: list[list[int]]) -> np.ndarray:
    centres = normalise_rows(np.array([lib.space[group].mean(axis=0) for group in groups]))
    return centres @ centres.T


def lookalikes(similarity: np.ndarray) -> list[list[int]]:
    apart = similarity.copy()
    np.fill_diagonal(apart, -np.inf)
    return [np.argsort(-row)[:LOOKALIKES].tolist() for row in apart]


def entries(lib: Library, found: list[Crate], similarity: np.ndarray) -> list[Entry]:
    families = [folder(lib, each) for each in found]
    near = lookalikes(similarity)

    def entry(number: int) -> Entry:
        family = lib.families[families[number]]
        siblings = [other for other, each in enumerate(families) if each == families[number] and other != number]
        rivals = siblings + [other for other in near[number] if families[other] != families[number]]
        top = head(lib, found[number], family)
        words = pool(lib, found[number], family, top, [found[sibling] for sibling in siblings])
        return Entry(family, top, scored(lib, words, found[number], [found[rival] for rival in rivals]), siblings, near[number])

    return [entry(number) for number in range(len(found))]


def chosen(lib: Library, groups: list[list[int]]) -> tuple[list[Entry], list[tuple[Word, ...]], np.ndarray]:
    similarity = similarities(lib, groups) if groups else np.zeros((0, 0))
    found = entries(lib, crates(lib, groups), similarity)
    return found, solve(found, similarity) if found else [], similarity


def shown(found: list[Entry], words: list[tuple[Word, ...]]) -> list[tuple[str, str]]:
    return [(FAMILY_DISPLAY[entry.family], render(entry.head, chosen_words)) for entry, chosen_words in zip(found, words)]


def names(lib: Library, groups: list[list[int]]) -> list[tuple[str, str]]:
    found, words, _ = chosen(lib, groups)
    return shown(found, words)


def true_names(lib: Library, found: Crate, family: str, siblings: list[Crate]) -> frozenset[str]:
    return frozenset(render(top, words) for top in heads(lib, found, family) for words in word_sets(pool(lib, found, family, top, siblings)))


def holds(lib: Library, found: list[Crate], described: list[Entry], number: int, mine: Saved) -> bool:
    current = described[number].family
    families = (
        [family for family in lib.families if FAMILY_DISPLAY.get(family) == mine.folder and family in FAMILY_HEAD]
        if mine.auto_folder
        else list(dict.fromkeys([current, *(family for family in lib.families if family in FAMILY_HEAD)]))
    )
    return any(
        (family == current or family_true(lib, found[number], lib.families.index(family)))
        and mine.name in true_names(lib, found[number], family, [found[other] for other, entry in enumerate(described) if entry.family == family and other != number])
        for family in families
    )


def final_name(mine: Saved | None, decided: tuple[str, str] | None) -> tuple[str, str]:
    if mine is None:
        return decided or ("", "")
    if decided is None:
        return mine.folder, mine.name
    return decided[0] if mine.auto_folder else mine.folder, decided[1]


def twins(
    described: list[Entry], saved: list[Saved | None], finals: list[tuple[str, str]], loose: list[bool], similarity: np.ndarray
) -> dict[int, int]:
    def stuck(number: int, other: int) -> bool:
        why = clash(finals[number][1], finals[other][1])
        return why is not None and (why != "nested" or name_tokens(finals[number][1]) < name_tokens(finals[other][1]))

    def partner(number: int) -> int | None:
        mates = [other for other, mine in enumerate(saved) if mine is not None and finals[other][0] == finals[number][0]]
        candidates = [other for other in mates if stuck(number, other)] or (mates if loose[number] else [])
        best = max(candidates, key=lambda other: (similarity[number, other], -other), default=None)
        return best if best is not None and (best in described[number].near or number in described[best].near) else None

    return {number: other for number, mine in enumerate(saved) if mine is None for other in [partner(number)] if other is not None}


def steady(lib: Library, groups: list[list[int]], saved: list[Saved | None]) -> Steady:
    similarity = similarities(lib, groups) if groups else np.zeros((0, 0))
    found = crates(lib, groups)
    described = entries(lib, found, similarity)
    kept = [mine is not None and (not mine.auto_name or holds(lib, found, described, number, mine)) for number, mine in enumerate(saved)]
    pinned = [replace(entry, pinned=mine.name) if mine is not None and keep else entry for entry, mine, keep in zip(described, saved, kept)]
    words = solve(pinned, similarity) if pinned else []
    names = [None if keep else (FAMILY_DISPLAY[entry.family], render(entry.head, chosen)) for entry, chosen, keep in zip(described, words, kept)]
    finals = [final_name(mine, name) for mine, name in zip(saved, names)]
    return Steady(names, twins(described, saved, finals, [bare(entry, chosen) for entry, chosen in zip(described, words)], similarity))


def stuck(a: int, b: int, why: str, named: list[str]) -> list[int]:
    if why != "nested":
        return [a, b]
    return [a] if name_tokens(named[a]) < name_tokens(named[b]) else [b]


def stuck_on(found: list[Entry], words: list[tuple[Word, ...]]) -> dict[int, set[int]]:
    named = [render(entry.head, chosen_words) for entry, chosen_words in zip(found, words)]
    clashing = [
        (side, b if side == a else a)
        for a, b in combinations(range(len(found)), 2)
        if found[a].family == found[b].family
        for why in [clash(named[a], named[b])]
        if why
        for side in stuck(a, b, why, named)
    ]
    held = {number for number, (entry, chosen_words) in enumerate(zip(found, words)) if bare(entry, chosen_words)}
    return {number: {other for side, other in clashing if side == number} for number in held | {side for side, _ in clashing}}


def look_alike_pairs(found: list[Entry], words: list[tuple[Word, ...]], similarity: np.ndarray) -> list[tuple[int, int]]:
    stuck_crates = stuck_on(found, words)

    def partner(number: int) -> int:
        return max(stuck_crates[number] or set(found[number].siblings), key=lambda other: (similarity[number, other], -other))

    return sorted(
        {
            (min(number, other), max(number, other))
            for number in stuck_crates
            for other in [partner(number)]
            if other in found[number].near or number in found[other].near
        },
        key=lambda pair: (-similarity[pair], pair),
    )


def settle(
    lib: Library, groups: list[list[int]], found: list[Entry], words: list[tuple[Word, ...]], similarity: np.ndarray
) -> tuple[list[list[int]], list[tuple[str, str]]]:
    for keep, gone in look_alike_pairs(found, words, similarity):
        trial = [group + groups[gone] if number == keep else group for number, group in enumerate(groups) if number != gone]
        named = chosen(lib, trial)
        if keep not in stuck_on(named[0], named[1]):
            return settle(lib, trial, *named)
    return groups, shown(found, words)


def folded(lib: Library, groups: list[list[int]]) -> tuple[list[list[int]], list[tuple[str, str]]]:
    return settle(lib, groups, *chosen(lib, groups))


def bars(lib: Library, group: list[int]) -> list[tuple[str, float]]:
    found = crate(lib, group)
    true = [j for j, key in enumerate(lib.keys) if (found.by_tags[j] or found.by_ear[j]) and key not in BANNED]
    return [(lib.display[j], coverage(found, j)) for j in sorted(true, key=lambda j: -coverage(found, j))[:BARS]]
