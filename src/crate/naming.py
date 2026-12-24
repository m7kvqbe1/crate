import re
from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from crate.vocabulary import (
    ALIASES,
    ELECTRONIC_FAMILY,
    FAMILY_DISPLAY,
    FAMILY_HEAD,
    FOLDER_SYNONYMS,
    GENRE_DISPLAY,
    GENRE_FAMILY,
    SYNONYMS,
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
    loose: bool


@dataclass(frozen=True)
class Head:
    key: str
    display: str
    kind: str
    source: str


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


def library(tracks: Sequence["Track"], classes: list[str]) -> Library:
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
        space=centred(tracks),
    )


def nearest(space: np.ndarray, chunk: np.ndarray, count: int) -> np.ndarray:
    similarity = space[chunk] @ space.T
    similarity[np.arange(len(chunk)), chunk] = -np.inf
    return np.argpartition(-similarity, count, axis=1)[:, :count]


def fit(space: np.ndarray, groups: list[list[int]]) -> list[tuple[float, float]]:
    labels = np.full(len(space), -1)
    for number, group in enumerate(groups):
        labels[group] = number
    members = np.flatnonzero(labels >= 0)
    count = max(min(NEIGHBOURS, len(space) - 1), 1)
    near = np.vstack([nearest(space, chunk, count) for chunk in np.array_split(members, max(1, -(-len(members) // CHUNK)))])
    share = (labels[near] == labels[members][:, None]).mean(axis=1)

    def homogeneity(group: list[int]) -> float:
        total = space[group].astype(np.float64).sum(axis=0)
        return float((total @ total - len(group)) / max(len(group) * (len(group) - 1), 1))

    return [(homogeneity(group), float((share[labels[members] == number] >= CORE_SHARE).mean())) for number, group in enumerate(groups)]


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


def head(lib: Library, found: Crate, family: str) -> Head:
    candidates = [
        j for j, key in enumerate(lib.keys)
        if lib.family_of[j] == family and key != FAMILY_HEAD.get(family) and key not in BANNED and source(found, j)
        and (not found.loose or source(found, j) == "tags+heard")
    ]
    if not candidates:
        true = family_true(lib, found, lib.families.index(family))
        return Head(FAMILY_HEAD[family], FAMILY_NOUN[family], "family", "family" if true else "fallback")
    best = min(
        candidates,
        key=lambda j: (-TIER[source(found, j) or ""], -(found.tag[j] + found.heard[j]) / 2, SHOWN.get(lib.display[j], lib.display[j])),
    )
    return Head(lib.keys[best], SHOWN.get(lib.display[best], lib.display[best]), "sub-genre", source(found, best) or "")


def crates(lib: Library, groups: list[list[int]]) -> list[Crate]:
    return [
        crate(lib, group, homogeneity < LOOSE_HOMOGENEITY or core < LOOSE_CORE)
        for group, (homogeneity, core) in zip(groups, fit(lib.space, groups) if groups else [])
    ]


def names(lib: Library, groups: list[list[int]]) -> list[tuple[str, str]]:
    found = crates(lib, groups)
    families = [lib.families[folder(lib, each)] for each in found]
    return [(FAMILY_DISPLAY[family], head(lib, each, family).display) for each, family in zip(found, families)]


def bars(lib: Library, group: list[int]) -> list[tuple[str, float]]:
    found = crate(lib, group)
    true = [j for j, key in enumerate(lib.keys) if (found.by_tags[j] or found.by_ear[j]) and key not in BANNED]
    return [(lib.display[j], coverage(found, j)) for j in sorted(true, key=lambda j: -coverage(found, j))[:BARS]]
