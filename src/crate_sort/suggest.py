import math
from contextlib import closing
from dataclasses import dataclass, field
from functools import cached_property, lru_cache

import numpy as np

from crate_sort import cluster, db
from crate_sort.analyse import style_classes
from crate_sort.cluster import Track
from crate_sort.config import Config
from crate_sort.tunes import tune

PITCH_RANGE = 0.06
TEMPO_FACTORS = {1.0: "", 2.0: "half-time", 0.5: "double-time"}
KEY_MOVES = {
    (0, True): ("same key", 1.0),
    (1, True): ("+1 key", 0.9),
    (11, True): ("−1 key", 0.9),
    (0, False): ("relative key", 0.85),
    (2, True): ("+2 key lift", 0.6),
}
UNKNOWN_KEY = ("key unknown", 0.5)
WEIGHTS = {"sound": 0.5, "key": 0.25, "tempo": 0.15, "energy": 0.1}
ENERGY_STEP = 0.1


@dataclass(frozen=True)
class Library:
    tracks: list[Track]
    matrix: np.ndarray = field(repr=False)
    energy: np.ndarray = field(repr=False)

    @property
    def positions(self) -> dict[str, int]:
        return {track.path: index for index, track in enumerate(self.tracks)}

    @cached_property
    def tunes(self) -> tuple[str, ...]:
        return tuple(tune(track) for track in self.tracks)


def key_move(current: str | None, candidate: str | None) -> tuple[str, float] | None:
    if current is None or candidate is None:
        return UNKNOWN_KEY
    step = (int(candidate[:-1]) - int(current[:-1])) % 12
    return KEY_MOVES.get((step, current[-1] == candidate[-1]))


def tempo_shift(current: float, candidate: float) -> tuple[float, str]:
    return min(
        ((math.log(candidate * factor / current), label) for factor, label in TEMPO_FACTORS.items()),
        key=lambda shift: abs(shift[0]),
    )


def energy_note(delta: float) -> str:
    if delta > ENERGY_STEP:
        return "lifts"
    if delta < -ENERGY_STEP:
        return "drops"
    return "holds"


def suggestion(library: Library, current: int, candidate: int, sound: float) -> dict[str, object] | None:
    here, there = library.tracks[current], library.tracks[candidate]
    move = key_move(here.key, there.key)
    shift, tempo_label = tempo_shift(here.bpm, there.bpm)
    if move is None or abs(shift) > math.log(1 + PITCH_RANGE) or here.path == there.path:
        return None
    delta = float(library.energy[candidate] - library.energy[current])
    scores = {
        "sound": sound,
        "key": move[1],
        "tempo": 1 - abs(shift) / math.log(1 + PITCH_RANGE),
        "energy": 1 - min(abs(delta), 1),
    }
    return {
        "path": there.path,
        "score": round(sum(WEIGHTS[name] * value for name, value in scores.items()), 3),
        "sound": round(sound, 2),
        "key": move[0],
        "tempo": " ".join(part for part in (f"{(math.exp(shift) - 1) * 100:+.1f}%", tempo_label) if part),
        "energy": energy_note(delta),
    }


def suggestions(library: Library, path: str, count: int = 12, leaving_out: frozenset[str] = frozenset()) -> list[dict[str, object]]:
    positions = library.positions
    current = positions[path]
    played = {library.tunes[positions[each]] for each in {path, *leaving_out} if each in positions}
    sounds = library.matrix @ library.matrix[current]
    ranked = (
        suggestion(library, current, int(index), float(sounds[index]))
        for index in np.argsort(sounds)[::-1]
        if library.tunes[index] not in played
    )
    return sorted((found for found in ranked if found), key=lambda found: -found["score"])[:count]


def fingerprint(config: Config) -> tuple[float, ...]:
    with closing(db.connect(config.database_path)) as connection:
        found = connection.execute(
            "SELECT (SELECT count(*) FROM tracks), (SELECT max(mtime) FROM tracks), (SELECT count(*) FROM analysis),"
            " (SELECT max(rowid) FROM analysis)"
        ).fetchone()
    return tuple(float(value or 0) for value in found)


@lru_cache(maxsize=1)
def loaded(config: Config, version: tuple[float, ...]) -> Library:
    with closing(db.connect(config.database_path)) as connection:
        tracks = cluster.load_tracks(connection)
    return Library(tracks, cluster.features(tracks, style_classes(config.models_dir)), cluster.energies(tracks))


def load(config: Config) -> Library:
    return loaded(config, fingerprint(config))


def search(library: Library, query: str) -> list[Track]:
    words = query.lower().split()
    return [
        track
        for track in library.tracks
        if all(word in f"{track.artist or ''} {track.title or ''} {track.path}".lower() for word in words)
    ]
