import json
import re
import sqlite3
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import reduce
from itertools import groupby
from pathlib import Path
from typing import Literal, TypedDict

import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA

from crate import camelot, copies, tempo, tools
from crate.files import load_json

MIN_CLUSTER = 6
COHERENCE = 0.8
MERGE_COHERENCE = 0.77
MERGE_LIMIT = 150
DISTINCT_WEIGHT = 0.25
JOIN_SIMILARITY = 0.7
BPM_BAND = 4
MIN_BPM = 80
MAX_BPM = 160
SPLIT_BAND_OVER = 150
MIN_BAND = 30
UNNAMEABLE_GENRES = ("Non-Music", "Children's")
LIST_COMMA = re.compile(r",\s+(?:&\s+)?")
TRAILING_TEMPO = re.compile(r" · \d+–\d+(?= \(\d+\)$|$)")
ENERGY_TIERS = ("low energy", "mid energy", "high energy")
SAME_RECORDING_SECONDS = 5
SAME_RECORDING_SOUND = 0.94
LOSSLESS = (".flac", ".wav", ".aiff", ".aif")

StyleSource = Literal["discogs", "genre"]


@dataclass(frozen=True)
class Track:
    path: str
    artist: str | None
    title: str | None
    bpm: float
    key: str | None
    rms_db: float
    danceability: float
    onset_rate: float
    styles: tuple[str, ...]
    activations: np.ndarray = field(repr=False)
    embedding: np.ndarray = field(repr=False)
    duration: float = 0.0
    size: int = 0
    style_source: StyleSource = "discogs"


class Playlist(TypedDict, total=False):
    id: str
    name: str
    folder: str
    description: str
    new: bool
    tracks: list[str]


class Curated(TypedDict):
    name: str
    folder: str
    tracks: list[str]


def load_tracks(connection: sqlite3.Connection) -> list[Track]:
    rows = connection.execute(
        """
        SELECT t.path, coalesce(t.artist, r.artist) AS artist, t.title, t.genre, t.size, r.styles, a.duration,
               a.bpm, a.key, a.scale, a.rms_db, a.danceability, a.onset_rate, a.activations, a.embedding
        FROM tracks t
        JOIN analysis a ON a.path = t.path AND a.error IS NULL
        JOIN releases r ON r.key = t.release_key
        ORDER BY t.path
        """
    ).fetchall()
    return without_copies(distinct([
        Track(
            path=row["path"],
            artist=row["artist"],
            title=row["title"],
            bpm=row["bpm"],
            key=camelot.camelot(row["key"], row["scale"]),
            rms_db=row["rms_db"],
            danceability=row["danceability"],
            onset_rate=row["onset_rate"],
            styles=styles,
            activations=np.frombuffer(row["activations"], dtype=np.float16).astype(np.float32),
            embedding=np.frombuffer(row["embedding"], dtype=np.float16).astype(np.float32),
            duration=row["duration"] or 0.0,
            size=row["size"] or 0,
            style_source=source,
        )
        for row in rows
        for styles, source in [release_styles(row["styles"], row["genre"])]
    ]))


def song_name(track: Track) -> str:
    return re.sub(r"\W+", " ", f"{track.artist or ''} {track.title or ''}").strip().lower() if track.title else ""


def same_recording(a: Track, b: Track) -> bool:
    sound = float(a.embedding @ b.embedding) / max(float(np.linalg.norm(a.embedding) * np.linalg.norm(b.embedding)), 1e-9)
    return abs(a.duration - b.duration) <= SAME_RECORDING_SECONDS and sound >= SAME_RECORDING_SOUND


def preference(track: Track) -> tuple[bool, int, str]:
    return not track.path.lower().endswith(LOSSLESS), -track.size, track.path


def keep_best(candidates: list[Track]) -> list[Track]:
    if not candidates:
        return []
    best, rest = candidates[0], candidates[1:]
    return [best, *keep_best([track for track in rest if not same_recording(best, track)])]


def distinct(tracks: list[Track]) -> list[Track]:
    named = sorted((track for track in tracks if song_name(track)), key=song_name)
    preferred = [
        kept
        for _, group in groupby(named, key=song_name)
        for kept in keep_best(sorted(group, key=preference))
    ]
    return sorted([*preferred, *(track for track in tracks if not song_name(track))], key=lambda track: track.path)


def without_copies(tracks: list[Track]) -> list[Track]:
    dropped = {track.path for group in copies.groups(tracks) for track in sorted(group, key=preference)[1:]}
    return [track for track in tracks if track.path not in dropped]


def genre_tags(genre: str | None) -> list[str]:
    return [part.strip() for part in (genre or "").replace("/", ",").split(",") if part.strip()]


def release_styles(styles: str | None, genre: str | None) -> tuple[tuple[str, ...], StyleSource]:
    listed = json.loads(styles or "[]")
    return (tuple(listed), "discogs") if listed else (tuple(genre_tags(genre)), "genre")


def normalise_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(norms == 0, 1, norms)


def style_index(classes: list[str]) -> dict[str, list[int]]:
    names = [name.split("---")[-1].lower() for name in classes]
    return {name: [index for index, other in enumerate(names) if other == name] for name in set(names)}


def style_vectors(tracks: list[Track], classes: list[str]) -> np.ndarray:
    index = style_index(classes)
    tagged = np.array(
        [
            np.bincount(
                [position for style in track.styles for position in index.get(style.lower(), [])],
                minlength=len(classes),
            ).clip(max=1)
            for track in tracks
        ],
        dtype=np.float32,
    )
    heard = normalise_rows(np.array([track.activations for track in tracks]))
    return normalise_rows(heard + normalise_rows(tagged))


def features(tracks: list[Track], classes: list[str]) -> np.ndarray:
    embeddings = normalise_rows(np.array([track.embedding for track in tracks]))
    components = min(32, len(tracks) - 1, embeddings.shape[1])
    reduced = normalise_rows(PCA(n_components=components, random_state=0).fit_transform(embeddings))
    return normalise_rows(np.hstack([reduced, style_vectors(tracks, classes)]))


def energies(tracks: list[Track]) -> np.ndarray:
    measures = np.array([[track.rms_db, track.danceability, track.onset_rate] for track in tracks], dtype=float).reshape(-1, 3)
    ranks = measures.argsort(axis=0).argsort(axis=0) / max(len(tracks) - 1, 1)
    return ranks.mean(axis=1)


def centroids(matrix: np.ndarray, groups: list[list[int]]) -> np.ndarray:
    return normalise_rows(np.array([matrix[group].mean(axis=0) for group in groups]))


def nearest_group(matrix: np.ndarray, groups: list[list[int]], members: list[int]) -> dict[int, int]:
    if not groups or not members:
        return {}
    similarity = matrix[members] @ centroids(matrix, groups).T
    best = similarity.argmax(axis=1)
    return {
        member: int(group)
        for member, group, score in zip(members, best, similarity.max(axis=1))
        if score >= JOIN_SIMILARITY
    }


def coherence(matrix: np.ndarray, members: list[int]) -> float:
    centre = centroids(matrix, [members])[0]
    return float((matrix[members] @ centre).mean())


def split(matrix: np.ndarray, members: list[int]) -> list[list[int]]:
    if len(members) < MIN_CLUSTER * 2 or coherence(matrix, members) >= COHERENCE:
        return [members]
    labels = KMeans(n_clusters=2, n_init=4, random_state=0).fit_predict(matrix[members])
    halves = [[member for member, label in zip(members, labels) if label == side] for side in (0, 1)]
    return [group for half in halves if half for group in split(matrix, half)]


def mergeable_pair(matrix: np.ndarray, groups: list[list[int]]) -> tuple[int, int] | None:
    similarity = np.triu(centroids(matrix, groups) @ centroids(matrix, groups).T, k=1)
    ranked = zip(*np.unravel_index(np.argsort(similarity, axis=None)[::-1], similarity.shape))
    return next(
        (
            (int(i), int(j))
            for i, j in ranked
            if i < j
            and len(groups[i]) + len(groups[j]) <= MERGE_LIMIT
            and coherence(matrix, groups[i] + groups[j]) >= MERGE_COHERENCE
        ),
        None,
    )


def merge_similar(matrix: np.ndarray, groups: list[list[int]]) -> list[list[int]]:
    pair = mergeable_pair(matrix, groups) if len(groups) > 1 else None
    if pair is None:
        return groups
    rest = [group for index, group in enumerate(groups) if index not in pair]
    return merge_similar(matrix, rest + [groups[pair[0]] + groups[pair[1]]])


def cluster_groups(matrix: np.ndarray, members: list[int]) -> tuple[list[list[int]], list[int]]:
    if not members:
        return [], []
    parts = split(matrix, members)
    groups = merge_similar(matrix, [part for part in parts if len(part) >= MIN_CLUSTER])
    noise = [member for part in parts if len(part) < MIN_CLUSTER for member in part]
    joined = nearest_group(matrix, groups, noise)
    grown = [group + [member for member, target in joined.items() if target == index] for index, group in enumerate(groups)]
    return grown, [member for member in noise if member not in joined]


def describe(
    group: list[int], tracks: list[Track], styles: np.ndarray, classes: list[str], energy: np.ndarray, tempos: Mapping[str, float]
) -> tuple[str, str, str]:
    nameable = np.array([not name.startswith(UNNAMEABLE_GENRES) for name in classes])
    weights = styles[group].mean(axis=0) * nameable
    top = weights.argsort()[::-1]
    lift = weights / np.maximum(styles.mean(axis=0), 1e-6)
    notable = [i for i in np.argsort(lift)[::-1] if i != top[0] and weights[i] >= weights[top[0]] * DISTINCT_WEIGHT]
    leading = classes[top[0]].split("---")[-1]
    distinct = [name for name in dict.fromkeys(classes[i].split("---")[-1] for i in notable) if name != leading][:2]
    names = [leading, ", ".join(distinct)] if distinct else [leading]
    genre, _, style = classes[top[0]].partition("---")
    folder = style if genre == "Electronic" else genre
    span = tempo.crate_range([tempos.get(tracks[i].path) for i in group])
    mood = ENERGY_TIERS[min(int(float(np.mean(energy[group])) * 3), 2)]
    shown = list(dict.fromkeys(classes[i].split("---")[-1] for i in top))[:5]
    strongest = {name: next(i for i in top if classes[i].split("---")[-1] == name) for name in shown}
    summary = ", ".join(f"{name} {weights[strongest[name]] / weights[top[0]]:.0%}" for name in shown)
    return (
        " · ".join([*names, span] if span else names),
        LIST_COMMA.sub(" & ", folder),
        f"{len(group)} tracks, {mood}. Styles: {summary}",
    )


def saved_name(name: str, tempos: list[float | None]) -> str:
    if not tempo.gridded_enough(tempos):
        return name
    span = tempo.crate_range(tempos)
    return TRAILING_TEMPO.sub(f" · {span}" if span else "", name)


def by_bpm(group: list[int], tracks: list[Track]) -> list[str]:
    return [tracks[i].path for i in sorted(group, key=lambda i: tracks[i].bpm)]


def unique_names(playlists: list[Playlist]) -> list[Playlist]:
    keys = [(playlist["folder"], playlist["name"]) for playlist in playlists]
    counts = Counter(keys)
    return [
        playlist if counts[key] == 1 else {**playlist, "name": f"{playlist['name']} ({keys[: index + 1].count(key)})"}
        for index, (playlist, key) in enumerate(zip(playlists, keys))
    ]


def load_curated(path: Path, backups: Path) -> list[Curated]:
    return load_json(path, backups, [])


def tool_homes(curated: list[Curated]) -> dict[str, int]:
    saved = {(playlist["folder"], playlist["name"]): index for index, playlist in enumerate(curated)}
    return {name: saved[(tools.FOLDER, name)] for name in tools.CRATES if (tools.FOLDER, name) in saved}


def vibe_playlists(
    tracks: list[Track],
    classes: list[str],
    curated: list[Curated],
    kinds: Mapping[str, str] | None = None,
    tempos: Mapping[str, float] | None = None,
) -> list[Playlist]:
    kind_of = kinds or {}
    tempo_of = tempos or {}
    matrix = features(tracks, classes)
    styles = style_vectors(tracks, classes)
    energy = energies(tracks)
    position = {track.path: i for i, track in enumerate(tracks)}
    kept = [[position[path] for path in playlist["tracks"] if path in position] for playlist in curated]
    placed = {member for group in kept for member in group}
    loose = [i for i in range(len(tracks)) if i not in placed]
    music = [i for i in loose if kind_of.get(tracks[i].path) not in tools.CRATES]
    spare = {name: [i for i in loose if kind_of.get(tracks[i].path) == name] for name in tools.CRATES}
    homes = tool_homes(curated)
    joinable = [index for index, group in enumerate(kept) if group and index not in homes.values()]
    joined = nearest_group(matrix, [kept[index] for index in joinable], music)
    absorbed = {index: spare[name] for name, index in homes.items()}
    grown = [
        group + [member for member, target in joined.items() if joinable[target] == index] + absorbed.get(index, [])
        for index, group in enumerate(kept)
    ]
    leftover = [i for i in music if i not in joined]
    fresh, unsorted = cluster_groups(matrix, leftover)
    existing: list[Playlist] = [
        {"id": f"curated-{index}", "name": saved_name(playlist["name"], [tempo_of.get(tracks[i].path) for i in group]),
         "folder": playlist["folder"], "description": describe(group, tracks, styles, classes, energy, tempo_of)[2],
         "tracks": by_bpm(group, tracks)}
        for index, (playlist, group) in enumerate(zip(curated, grown))
        if group
    ]
    proposed: list[Playlist] = [
        {"id": f"vibe-{index}", "name": name, "folder": folder, "description": description, "new": bool(curated),
         "tracks": by_bpm(group, tracks)}
        for index, group in enumerate(fresh)
        for name, folder, description in [describe(group, tracks, styles, classes, energy, tempo_of)]
    ]
    toolboxes: list[Playlist] = [
        {"id": f"tools-{index}", "name": name, "folder": tools.FOLDER,
         "description": describe(group, tracks, styles, classes, energy, tempo_of)[2],
         "new": bool(curated), "tracks": by_bpm(group, tracks)}
        for index, name in enumerate(tools.CRATES)
        for group in [spare[name]]
        if group and name not in homes
    ]
    rest: list[Playlist] = (
        [{"id": "unsorted", "name": "Unsorted", "folder": "Unsorted",
          "description": f"{len(unsorted)} tracks that didn't sit well with any group", "tracks": by_bpm(unsorted, tracks)}]
        if unsorted
        else []
    )
    return existing + unique_names(sorted(proposed, key=lambda p: (p["folder"], p["name"]))) + toolboxes + rest


def bpm_band(bpm: float) -> int:
    clamped = min(max(bpm, MIN_BPM - BPM_BAND), MAX_BPM)
    return int(clamped // BPM_BAND * BPM_BAND)


def band_name(run: list[int]) -> str:
    low, high = run[0], run[-1]
    if high == MAX_BPM:
        return f"{low}+"
    if low == MIN_BPM - BPM_BAND:
        return f"Under {high + BPM_BAND}"
    return f"{low}–{high + BPM_BAND - 1}"


def band_runs(sizes: dict[int, int]) -> list[list[int]]:
    def small(run: list[int]) -> bool:
        return sum(sizes[band] for band in run) < MIN_BAND

    def step(runs: list[list[int]], band: int) -> list[list[int]]:
        joins = bool(runs) and small(runs[-1]) and runs[-1][-1] + BPM_BAND == band
        return runs[:-1] + [runs[-1] + [band]] if joins else runs + [[band]]

    runs = reduce(step, sorted(sizes), [])
    tail_joins = len(runs) > 1 and small(runs[-1]) and runs[-2][-1] + BPM_BAND == runs[-1][0]
    return runs[:-2] + [runs[-2] + runs[-1]] if tail_joins else runs


def by_key(group: list[int], tracks: list[Track], energy: np.ndarray) -> list[str]:
    return [tracks[i].path for i in sorted(group, key=lambda i: (camelot.sort_key(tracks[i].key), energy[i]))]


def mix_playlists(tracks: list[Track], tempos: Mapping[str, float] | None = None) -> list[Playlist]:
    tempo_of = tempos or {}
    energy = energies(tracks)
    tiers = np.minimum((energy * 3).astype(int), 2)
    bands = [bpm_band(round(tempo_of.get(track.path, track.bpm))) for track in tracks]
    runs = band_runs(Counter(bands))
    members = {run[0]: [i for i, band in enumerate(bands) if band in run] for run in runs}
    return [
        {"id": f"mix-{run[0]}-{suffix}", "name": f"{band_name(run)} BPM{label}", "folder": "Mix",
         "description": f"{len(group)} tracks, ordered by Camelot key", "tracks": by_key(group, tracks, energy)}
        for run in runs
        for suffix, label, group in (
            [(str(tier), f" · {ENERGY_TIERS[tier]}", [i for i in members[run[0]] if tiers[i] == tier]) for tier in range(3)]
            if len(members[run[0]]) > SPLIT_BAND_OVER
            else [("all", "", members[run[0]])]
        )
        if group
    ]

