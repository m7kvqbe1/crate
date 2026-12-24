import re
import unicodedata
from collections.abc import Iterable, Iterator
from difflib import SequenceMatcher
from itertools import takewhile
from typing import TYPE_CHECKING, Literal

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

if TYPE_CHECKING:
    from crate.cluster import Track

CANDIDATE_SOUND = 0.85
CANDIDATE_SECONDS = 12
SAME_AUDIO_SOUND = 0.9995
SAME_AUDIO_SECONDS = 1
SAME_SONG_SOUND = 0.95
SAME_SONG_SECONDS = 8
OTHER_MASTER_SOUND = 0.9
OTHER_MASTER_SECONDS = 1.5
OTHER_MASTER_BPM = 1
TITLE_RATIO = 0.85
VERSION_RATIO = 0.9
ARTIST_LETTERS = 3
CONTAINED_LETTERS = 4
CHUNK = 512
VERSION = frozenset(
    {
        *("mix", "remix", "rmx", "dub", "instrumental", "inst", "vocal", "vox", "vokz", "acapella", "accapella", "cappella"),
        *("edit", "rework", "refix", "version", "live", "reprise", "beats", "vip", "club", "radio", "extended", "bootleg"),
        *("part", "pt", "demo", "take", "alternate", "alt", "interlude", "intro", "outro", "skit", "reedit", "re", "vocals"),
        *("dubs", "instrumentals", "mixes", "remixes", "edits", "versions", "acappella"),
    }
)
TRAILING = frozenset(
    {
        *("mix", "remix", "rmx", "dub", "instrumental", "vocal", "edit", "rework", "version", "reprise", "beats", "vip"),
        *("original", "acapella", "accapella"),
    }
)
NOISE = frozenset(
    {
        *("original", "the", "a", "remastered", "remaster", "album", "digital", "bonus", "track", "explicit", "clean"),
        *("mono", "stereo", "declicked"),
    }
)
PLAIN = frozenset({"mix", "version"})
ARTICLES = frozenset({"the", "a"})
VARIOUS = frozenset({"various", "variousartists", "unknownartist", "unknown", "va", "na", ""})
POSITION = re.compile(r"^(?:digi\.?\s+|(?:[a-h]\d{1,2}|\d{1,2}[a-h])(?:[\.\-\)]\s*|\s+)|\d{1,2}[\.\-\)]\s+)", re.IGNORECASE)
BRACKETS = re.compile(r"[\(\[](.*?)[\)\]]")
DASHES = re.compile(r"[\u2010-\u2015\u2212\u2043\ufe58\ufe63\uff0d]")
QUOTES = re.compile(r"[\u2018\u2019\u201a\u201b\u2032\u00b4`]")
YEAR = re.compile(r"\b(?:19|20)\d\d\b")
NUMBER = re.compile(r"\d+")
WORD = re.compile(r"[a-z0-9]+")
CREDITS = re.compile(r"\s+(?:feat\.?|ft\.?|featuring|and|x|vs\.?|with|presents|pres\.?|meets)\s+|,|/")
EDITS = re.compile(r"\s+edits?$")
UNTITLED = re.compile(r"untitled|untitled track|no title|track|track \d+|[a-h]\d?|\d{1,2}|[a-h]\d? untitled|untitled \d+|unknown")

Likeness = Literal["same audio", "same song", "other master"]


def fold(text: str | None) -> str:
    bare = "".join(char for char in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(char))
    joined = DASHES.sub("-", QUOTES.sub("'", bare)).replace("_", " ").replace("&", " and ").replace("+", " and ")
    return " ".join(joined.casefold().split())


def words(text: str) -> list[str]:
    return WORD.findall(text.replace("'", ""))


def compact(text: str) -> str:
    return "".join(words(text))


def alike(a: str, b: str, ratio: float) -> bool:
    return a == b or SequenceMatcher(None, a, b).ratio() >= ratio


def leading(sequence: Iterable[str], kinds: frozenset[str]) -> int:
    return sum(1 for _ in takewhile(kinds.__contains__, sequence))


def artist_names(artist: str | None) -> list[str]:
    folded = fold(artist)
    first = CREDITS.split(folded)[0].strip()
    return [name for name in dict.fromkeys([folded, first, EDITS.sub("", first)]) if len(compact(name)) >= ARTIST_LETTERS]


def after_artist(text: str, name: str) -> str:
    whole, artist = compact(text), compact(name)
    if not whole.startswith(artist) or len(whole) <= len(artist):
        return ""
    cut = re.match(r"\W*".join(artist) + r"[\s\-:.]*", text)
    rest = text[cut.end() :] if cut else ""
    return rest if words(BRACKETS.sub(" ", rest)) else ""


def split_title(title: str | None, artists: list[str]) -> tuple[str, list[str]]:
    plain = POSITION.sub("", fold(title))
    text = next(filter(None, (after_artist(plain, name) for name in artists)), plain)
    core, *tail = BRACKETS.sub(" ", text).split(" - ")
    named = words(YEAR.sub(" ", core))
    cut = len(named) - leading(reversed(named[1:]), TRAILING)
    kept = named[:cut]
    song = kept[leading(kept[:-1], ARTICLES) :]
    return " ".join(song), words(" ".join([*BRACKETS.findall(text), *tail, *YEAR.findall(core), *named[cut:]]))


def version_of(extras: list[str]) -> list[str]:
    kept = [word for word in extras if word not in NOISE and not YEAR.fullmatch(word)]
    return [] if set(kept) <= PLAIN else kept


def same_version(a: list[str], b: list[str]) -> bool:
    if a == b:
        return True
    if not a or not b:
        return set(a or b).isdisjoint(VERSION)
    left, right = [word for word in a if word not in PLAIN], [word for word in b if word not in PLAIN]
    return left == right or (
        sorted(NUMBER.findall(" ".join(left))) == sorted(NUMBER.findall(" ".join(right)))
        and (set(left) ^ set(right)).isdisjoint(VERSION)
        and alike("".join(left), "".join(right), VERSION_RATIO)
    )


def same_title(a: str, b: str) -> bool:
    x, y = compact(a), compact(b)
    numbers_a, numbers_b = sorted(NUMBER.findall(a)), sorted(NUMBER.findall(b))
    if not x or not y or (numbers_a and numbers_b and numbers_a != numbers_b):
        return False
    return alike(x, y, TITLE_RATIO)


def titled_as_mix(song: str, extras: list[str], version: list[str]) -> bool:
    whole = compact(song) + "".join(extras)
    return bool(whole) and whole == "".join(word for word in version if word != "the")


def same_song(a: "Track", b: "Track") -> bool:
    names = [*artist_names(a.artist), *artist_names(b.artist)]
    (song_a, extras_a), (song_b, extras_b) = split_title(a.title, names), split_title(b.title, names)
    version_a, version_b = version_of(extras_a), version_of(extras_b)
    if same_title(song_a, song_b):
        return same_version(version_a, version_b)
    return titled_as_mix(song_b, extras_b, version_a) or titled_as_mix(song_a, extras_a, version_b)


def credited(artist: str | None) -> set[str]:
    return {compact(name) for name in artist_names(artist)} or {compact(fold(artist))}


def alike_names(a: str, b: str) -> bool:
    return alike(a, b, TITLE_RATIO) or (min(len(a), len(b)) >= CONTAINED_LETTERS and (a in b or b in a))


def named_in(names: set[str], title: str | None) -> bool:
    text = compact(fold(title))
    return any(len(name) >= CONTAINED_LETTERS and name in text for name in names)


def same_artist(a: "Track", b: "Track") -> bool:
    left, right = credited(a.artist), credited(b.artist)
    return (
        not left.isdisjoint(VARIOUS)
        or not right.isdisjoint(VARIOUS)
        or any(alike_names(x, y) for x in left for y in right)
        or named_in(left, b.title)
        or named_in(right, a.title)
    )


def untitled(track: "Track") -> bool:
    song, _ = split_title(track.title, artist_names(track.artist))
    return not song or UNTITLED.fullmatch(song) is not None


def named_alike(a: "Track", b: "Track") -> bool:
    return not untitled(a) and not untitled(b) and same_artist(a, b) and same_song(a, b)


def likeness(a: "Track", b: "Track", sound: float, seconds: float) -> Likeness | None:
    if sound >= SAME_AUDIO_SOUND and seconds <= SAME_AUDIO_SECONDS:
        return "same audio"
    if sound < OTHER_MASTER_SOUND or seconds > SAME_SONG_SECONDS or not named_alike(a, b):
        return None
    if sound >= SAME_SONG_SOUND:
        return "same song"
    return "other master" if seconds <= OTHER_MASTER_SECONDS and abs(a.bpm - b.bpm) <= OTHER_MASTER_BPM else None


def window(embeddings: np.ndarray, ends: np.ndarray, start: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    stop = min(start + CHUNK, len(embeddings))
    similarity = embeddings[start:stop] @ embeddings[start : ends[stop - 1]].T
    rows, columns = np.nonzero(similarity >= CANDIDATE_SOUND)
    inside = (columns > rows) & (columns + start < ends[rows + start])
    return rows[inside] + start, columns[inside] + start, similarity[rows[inside], columns[inside]]


def unit_embeddings(tracks: list["Track"]) -> np.ndarray:
    embeddings = np.array([track.embedding for track in tracks], dtype=np.float32)
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    return embeddings / np.where(norms == 0, 1, norms)


def candidates(tracks: list["Track"]) -> Iterator[tuple[int, int, float, float]]:
    order = np.argsort([track.duration for track in tracks], kind="stable")
    lengths = np.array([tracks[i].duration for i in order], dtype=float)
    embeddings = unit_embeddings([tracks[i] for i in order])
    ends = np.searchsorted(lengths, lengths + CANDIDATE_SECONDS, side="right")
    for start in range(0, len(order), CHUNK):
        rows, columns, similarity = window(embeddings, ends, start)
        for row, column, cosine in zip(rows.tolist(), columns.tolist(), similarity.tolist()):
            first, second = sorted((int(order[row]), int(order[column])))
            yield first, second, cosine, float(abs(lengths[row] - lengths[column]))


def groups(tracks: list["Track"]) -> list[list["Track"]]:
    if len(tracks) < 2:
        return []
    found = [(i, j) for i, j, sound, seconds in candidates(tracks) if likeness(tracks[i], tracks[j], sound, seconds)]
    pairs = np.array(found, dtype=int).reshape(-1, 2)
    edges = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(tracks), len(tracks)))
    labels = connected_components(edges, directed=False)[1]
    joined = np.unique(pairs)
    return [[tracks[i] for i in joined[labels[joined] == label]] for label in np.unique(labels[joined])]
