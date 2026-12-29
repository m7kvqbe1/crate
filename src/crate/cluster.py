import json
import re
import sqlite3
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import reduce
from itertools import groupby
from pathlib import Path
from typing import Literal, NamedTuple, NotRequired, TypedDict

import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA

from crate import camelot, copies, naming, tempo, tools
from crate.files import load_json

MIN_CLUSTER = 6
COHERENCE = 0.8
MERGE_COHERENCE = 0.775
STRAY_SIMILARITY = 0.6
NEW_CRATE = MIN_CLUSTER * 2
NEW_SHARE = 0.5
RANGE_TOLERANCE = 3
SETTLE_ROUNDS = 100
TAG_WEIGHT = 0.25
RESTARTS = 10
SEARCH_RANGE = (0.5, 0.9)
SEARCH_STEPS = 16
CRATES = 40
BPM_BAND = 4
MIN_BPM = 80
MAX_BPM = 160
SPLIT_BAND_OVER = 150
MIN_BAND = 30
TRAILING_TEMPO = re.compile(r" · (\d+)–(\d+)(?= \(\d+\)$|$)")
NUMBERED = re.compile(r" \((\d+)\)$")
AUTO = ("auto_name", "auto_folder")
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
    genres: tuple[str, ...] = ()
    year: int = 0


class Playlist(TypedDict, total=False):
    id: str
    name: str
    folder: str
    description: str
    new: bool
    auto_name: bool
    auto_folder: bool
    tracks: list[str]


class Curated(TypedDict):
    name: str
    folder: str
    tracks: list[str]
    auto_name: NotRequired[bool]
    auto_folder: NotRequired[bool]


class Vibes(NamedTuple):
    playlists: list[Playlist]
    merge_coherence: float


def load_tracks(connection: sqlite3.Connection) -> list[Track]:
    rows = connection.execute(
        """
        SELECT t.path, coalesce(t.artist, r.artist) AS artist, t.title, t.genre, t.size, r.styles, r.genres, r.year, a.duration,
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
            genres=tuple(json.loads(row["genres"] or "[]")),
            year=int(row["year"] or 0),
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


def reduced_embeddings(tracks: list[Track]) -> np.ndarray:
    embeddings = normalise_rows(np.array([track.embedding for track in tracks]))
    components = min(32, len(tracks) - 1, embeddings.shape[1])
    return normalise_rows(PCA(n_components=components, random_state=0).fit_transform(embeddings))


def features(tracks: list[Track], classes: list[str]) -> np.ndarray:
    return normalise_rows(np.hstack([reduced_embeddings(tracks), style_vectors(tracks, classes)]))


def tag_vectors(tracks: list[Track], classes: list[str], heard: np.ndarray) -> np.ndarray:
    loudest = heard.mean(axis=0)
    index = {name: max(positions, key=lambda position: loudest[position]) for name, positions in style_index(classes).items()}
    return normalise_rows(np.array(
        [
            np.bincount([index[style.lower()] for style in track.styles if style.lower() in index], minlength=len(classes)).clip(max=1)
            for track in tracks
        ],
        dtype=float,
    ))


def crate_features(tracks: list[Track], classes: list[str]) -> np.ndarray:
    embedded = normalise_rows(np.array([track.embedding for track in tracks], dtype=np.float64))
    components = min(32, len(tracks) - 1, embedded.shape[1])
    reduced = normalise_rows(PCA(n_components=components, svd_solver="full").fit_transform(embedded))
    heard = np.array([track.activations for track in tracks], dtype=np.float64).reshape(len(tracks), len(classes))
    style = normalise_rows(normalise_rows(heard) + TAG_WEIGHT * tag_vectors(tracks, classes, heard))
    return normalise_rows(np.hstack([reduced, style]))


def music_features(tracks: list[Track], classes: list[str], music: list[int]) -> np.ndarray:
    found = crate_features([tracks[i] for i in music], classes) if len(music) > 1 else np.zeros((len(music), 1))
    matrix = np.zeros((len(tracks), found.shape[1]))
    matrix[music] = found
    return matrix


def energies(tracks: list[Track]) -> np.ndarray:
    measures = np.array([[track.rms_db, track.danceability, track.onset_rate] for track in tracks], dtype=float).reshape(-1, 3)
    ranks = measures.argsort(axis=0).argsort(axis=0) / max(len(tracks) - 1, 1)
    return ranks.mean(axis=1)


def centroids(matrix: np.ndarray, groups: list[list[int]]) -> np.ndarray:
    return normalise_rows(np.array([matrix[group].mean(axis=0) for group in groups]))


def nearest_group(matrix: np.ndarray, groups: list[list[int]], members: list[int], floor: float) -> dict[int, int]:
    if not groups or not members:
        return {}
    similarity = matrix[members] @ centroids(matrix, groups).T
    best = similarity.argmax(axis=1)
    return {
        member: int(group)
        for member, group, score in zip(members, best, similarity.max(axis=1))
        if score >= floor
    }


def coherence(matrix: np.ndarray, members: list[int]) -> float:
    centre = centroids(matrix, [members])[0]
    return float((matrix[members] @ centre).mean())


def split(matrix: np.ndarray, members: list[int]) -> list[list[int]]:
    if len(members) < MIN_CLUSTER * 2 or coherence(matrix, members) >= COHERENCE:
        return [members]
    labels = KMeans(n_clusters=2, n_init=RESTARTS, random_state=0).fit_predict(matrix[members])
    halves = [[member for member, label in zip(members, labels) if label == side] for side in (0, 1)]
    return [group for half in halves if half for group in split(matrix, half)]


def merge_similar(matrix: np.ndarray, groups: list[list[int]], threshold: float = MERGE_COHERENCE) -> list[list[int]]:
    merged = list(groups)
    sums = np.array([matrix[group].sum(axis=0) for group in merged]).reshape(len(merged), matrix.shape[1])
    gram = sums @ sums.T
    sizes = np.array([len(group) for group in merged], dtype=float)
    while len(merged) > 1:
        squares = np.diag(gram)
        together = np.sqrt(np.maximum(squares[:, None] + squares[None, :] + 2 * gram, 0)) / (sizes[:, None] + sizes[None, :])
        passing = np.triu(together >= threshold, k=1)
        if not passing.any():
            return merged
        norms = np.sqrt(squares)
        i, j = np.unravel_index(np.argmax(np.where(passing, gram / np.outer(norms, norms), -np.inf)), gram.shape)
        rest = np.array([k for k in range(len(merged)) if k not in (i, j)], dtype=int)
        row = (gram[i] + gram[j])[rest]
        gram = np.block([[gram[np.ix_(rest, rest)], row[:, None]], [row[None, :], np.array([[gram[i, i] + gram[j, j] + 2 * gram[i, j]]])]])
        sizes = np.append(sizes[rest], sizes[i] + sizes[j])
        merged = [merged[k] for k in rest] + [merged[i] + merged[j]]
    return merged


def standing(matrix: np.ndarray, group: list[int]) -> bool:
    return len(group) >= MIN_CLUSTER * 2 or coherence(matrix, group) >= COHERENCE


def regrow(matrix: np.ndarray, groups: list[list[int]], stray: list[int]) -> tuple[list[list[int]], list[int]]:
    joined = nearest_group(matrix, groups, stray, STRAY_SIMILARITY)
    grown = [group + [member for member, target in joined.items() if target == index] for index, group in enumerate(groups)]
    return grown, [member for member in stray if member not in joined]


def settle(matrix: np.ndarray, groups: list[list[int]], unsorted: list[int], rounds: int = SETTLE_ROUNDS) -> tuple[list[list[int]], list[int]]:
    members = np.array([member for group in groups for member in group] + unsorted, dtype=int)
    similarity = matrix[members] @ centroids(matrix, groups).T
    nearest = similarity.argmax(axis=1)
    placed = (np.arange(len(members)) < len(members) - len(unsorted)) | (similarity.max(axis=1) >= STRAY_SIMILARITY)
    moved = [members[placed & (nearest == index)].tolist() for index in range(len(groups))]
    kept = [group for group in moved if len(group) >= MIN_CLUSTER]
    grown, left = regrow(matrix, kept, [member for group in moved if len(group) < MIN_CLUSTER for member in group])
    remaining = left + members[~placed].tolist()
    unchanged = sorted(map(sorted, grown)) == sorted(map(sorted, groups)) and sorted(remaining) == sorted(unsorted)
    return (grown, remaining) if unchanged or rounds == 1 else settle(matrix, grown, remaining, rounds - 1)


def grouped(matrix: np.ndarray, parts: list[list[int]], threshold: float) -> tuple[list[list[int]], list[int]]:
    merged = merge_similar(matrix, [part for part in parts if len(part) >= MIN_CLUSTER], threshold)
    groups = [group for group in merged if standing(matrix, group)]
    noise = [member for part in parts if len(part) < MIN_CLUSTER for member in part]
    grown, unsorted = regrow(matrix, groups, noise + [member for group in merged if not standing(matrix, group) for member in group])
    return settle(matrix, grown, unsorted) if grown else (grown, unsorted)


def cluster_groups(matrix: np.ndarray, members: list[int], threshold: float = MERGE_COHERENCE) -> tuple[list[list[int]], list[int]]:
    return grouped(matrix, split(matrix, members), threshold) if members else ([], [])


def search(
    matrix: np.ndarray, parts: list[list[int]], crates: int, low: float, high: float, steps: int
) -> tuple[list[list[int]], list[int], float]:
    middle = (low + high) / 2
    found = (*grouped(matrix, parts, middle), middle)
    count = len(found[0])
    if count == crates or steps == 1:
        return found
    finer = 0 < count < crates
    nearer = search(matrix, parts, crates, middle if finer else low, high if finer else middle, steps - 1)
    return found if abs(count - crates) <= abs(len(nearer[0]) - crates) else nearer


def sized_groups(matrix: np.ndarray, members: list[int], crates: int) -> tuple[list[list[int]], list[int], float]:
    return search(matrix, split(matrix, members), crates, *SEARCH_RANGE, SEARCH_STEPS) if members else ([], [], MERGE_COHERENCE)


def proposed(fresh: list[list[int]], unsaved: set[int]) -> list[list[int]]:
    return [
        mine
        for group in fresh
        for mine in [[member for member in group if member in unsaved]]
        if len(mine) >= NEW_CRATE and len(mine) >= NEW_SHARE * len(group)
    ]


def members(saved: list[list[int]], movable: np.ndarray, assignment: np.ndarray, index: int) -> list[int]:
    mine = movable[assignment == index].tolist()
    return saved[index] + mine if index < len(saved) else mine


def nearest_live(
    matrix: np.ndarray, saved: list[list[int]], movable: np.ndarray, assignment: np.ndarray, alive: frozenset[int], rows: np.ndarray
) -> np.ndarray:
    live = [
        (index, group)
        for index in [*range(len(saved)), *sorted(alive)]
        for group in [members(saved, movable, assignment, index)]
        if group
    ]
    if not live or not len(rows):
        return np.full(len(rows), -1)
    similarity = matrix[rows] @ centroids(matrix, [group for _, group in live]).T
    return np.where(similarity.max(axis=1) >= STRAY_SIMILARITY, np.array([index for index, _ in live])[similarity.argmax(axis=1)], -1)


def dissolved(
    matrix: np.ndarray, saved: list[list[int]], movable: np.ndarray, state: tuple[np.ndarray, frozenset[int]], index: int
) -> tuple[np.ndarray, frozenset[int]]:
    moved, alive = state
    here = moved == index
    if index not in alive or here.sum() >= NEW_CRATE:
        return state
    left = alive - {index}
    cleared = np.where(here, -1, moved)
    cleared[here] = nearest_live(matrix, saved, movable, cleared, left, movable[here])
    return cleared, left


def placed(
    matrix: np.ndarray, saved: list[list[int]], movable: np.ndarray, assignment: np.ndarray, alive: frozenset[int], rounds: int = SETTLE_ROUNDS
) -> tuple[np.ndarray, frozenset[int]]:
    first = nearest_live(matrix, saved, movable, assignment, alive, movable)
    moved, left = reduce(lambda state, index: dissolved(matrix, saved, movable, state, index), sorted(alive), (first, alive))
    return (moved, left) if np.array_equal(moved, assignment) or rounds == 1 else placed(matrix, saved, movable, moved, left, rounds - 1)


def refreshed(
    matrix: np.ndarray, saved: list[list[int]], loose: list[int], music: list[int], threshold: float
) -> tuple[list[list[int]], list[list[int]], list[int]]:
    new = proposed(cluster_groups(matrix, music, threshold)[0], set(loose)) if len(loose) >= NEW_CRATE else []
    owner = {member: len(saved) + index for index, group in enumerate(new) for member in group}
    movable = np.array(loose, dtype=int)
    moved, alive = placed(matrix, saved, movable, np.array([owner.get(member, -1) for member in loose], dtype=int), frozenset(owner.values()))
    grown = [members(saved, movable, moved, index) for index in range(len(saved))]
    return grown, [members(saved, movable, moved, index) for index in sorted(alive)], movable[moved == -1].tolist()


def description(group: list[int], energy: np.ndarray, library: naming.Library) -> str:
    mood = ENERGY_TIERS[min(int(float(np.mean(energy[group])) * 3), 2)]
    styles = ", ".join(f"{name} {share:.0%}" for name, share in naming.bars(library, group))
    return f"{len(group)} tracks, {mood}." + (f" Styles: {styles}" if styles else "")


def with_range(name: str, group: list[int], tracks: list[Track], tempos: Mapping[str, float]) -> str:
    span = tempo.crate_range([tempos.get(tracks[i].path) for i in group])
    return f"{name} · {span}" if span else name


def saved_name(name: str, tempos: list[float | None], tolerance: int = 0) -> str:
    if not tempo.gridded_enough(tempos):
        return name
    span = tempo.crate_range(tempos)
    shown = TRAILING_TEMPO.search(name)
    if span and shown and all(abs(int(new) - int(old)) < tolerance for new, old in zip(span.split("–"), shown.groups())):
        return name
    return TRAILING_TEMPO.sub(f" · {span}" if span else "", name)


def bare_name(name: str) -> str:
    return TRAILING_TEMPO.sub("", NUMBERED.sub("", name))


def without_tempo(name: str) -> str:
    return TRAILING_TEMPO.sub("", name)


def number_of(name: str) -> int:
    found = NUMBERED.search(name)
    return int(found.group(1)) if found else 1


def remembered(playlist: Curated) -> naming.Saved:
    name = bare_name(playlist["name"])
    auto_name = bool(playlist.get("auto_name")) and name not in tools.CRATES
    return naming.Saved(name, playlist["folder"], auto_name, bool(playlist.get("auto_folder")))


def saved_fields(playlist: Curated, fresh: tuple[str, str] | None, group: list[int], tracks: list[Track], tempos: Mapping[str, float]) -> Playlist:
    flags: Playlist = {key: True for key in AUTO if playlist.get(key)}
    heard = [tempos.get(tracks[i].path) for i in group]
    if fresh is None:
        return {"name": saved_name(playlist["name"], heard, RANGE_TOLERANCE if playlist.get("auto_name") else 0), "folder": playlist["folder"], **flags}
    folder, name = fresh
    return {"name": with_range(name, group, tracks, tempos), "folder": folder if playlist.get("auto_folder") else playlist["folder"], **flags}


def unsorted_playlist(paths: list[str]) -> Playlist:
    description = f"{len(paths)} tracks that didn't sit well with any group"
    return {"id": "unsorted", "name": "Unsorted", "folder": "Unsorted", "description": description, "tracks": paths}


def by_bpm(group: list[int], tracks: list[Track]) -> list[str]:
    return [tracks[i].path for i in sorted(group, key=lambda i: tracks[i].bpm)]


def free_numbers(taken: frozenset[int], needed: int) -> list[int]:
    return [number for number in range(1, len(taken) + needed + 1) if number not in taken][:needed]


def unique_names(playlists: list[Playlist], fixed: frozenset[int] = frozenset()) -> list[Playlist]:
    keys = [(playlist["folder"], bare_name(playlist["name"])) for playlist in playlists]
    shared = {key for key, count in Counter(keys).items() if count > 1}
    numbers = {
        key: free_numbers(
            frozenset(number_of(playlists[index]["name"]) for index in fixed if keys[index] == key),
            sum(index not in fixed for index, each in enumerate(keys) if each == key),
        )
        for key in shared
    }

    def renamed(index: int) -> str:
        name = NUMBERED.sub("", playlists[index]["name"])
        if keys[index] not in shared:
            return name
        order = sum(earlier not in fixed for earlier in range(index) if keys[earlier] == keys[index])
        return f"{name} ({numbers[keys[index]][order]})"

    return [playlist if index in fixed else {**playlist, "name": renamed(index)} for index, playlist in enumerate(playlists)]


def settled(playlists: list[Playlist]) -> frozenset[int]:
    shown = Counter((playlist["folder"], without_tempo(playlist["name"])) for playlist in playlists)
    alike = Counter((playlist["folder"], bare_name(playlist["name"])) for playlist in playlists)

    def stays(playlist: Playlist) -> bool:
        if not playlist.get("auto_name") or bare_name(playlist["name"]) in tools.CRATES:
            return True
        numbered = NUMBERED.search(playlist["name"]) is not None
        needed = alike[(playlist["folder"], bare_name(playlist["name"]))] > 1
        return shown[(playlist["folder"], without_tempo(playlist["name"]))] == 1 and (needed or not numbered)

    return frozenset(index for index, playlist in enumerate(playlists) if stays(playlist))


def load_curated(path: Path, backups: Path) -> list[Curated]:
    return load_json(path, backups, [])


def curated_from(vibes: list[Playlist]) -> list[Curated]:
    return [
        {"name": vibe["name"].strip(), "folder": vibe["folder"].strip() or "Unfiled", "tracks": vibe["tracks"], **{key: True for key in AUTO if vibe.get(key)}}
        for vibe in vibes
        if vibe.get("id") != "unsorted" and vibe["tracks"] and vibe["name"].strip()
    ]


def tool_homes(curated: list[Curated]) -> dict[str, int]:
    saved = {(playlist["folder"], playlist["name"]): index for index, playlist in enumerate(curated)}
    return {name: saved[(tools.FOLDER, name)] for name in tools.CRATES if (tools.FOLDER, name) in saved}


def vibe_playlists(
    tracks: list[Track],
    classes: list[str],
    curated: list[Curated],
    kinds: Mapping[str, str] | None = None,
    tempos: Mapping[str, float] | None = None,
    crates: int = CRATES,
    vocal: frozenset[str] = frozenset(),
    beatless: frozenset[str] = frozenset(),
    merge_coherence: float = MERGE_COHERENCE,
) -> Vibes:
    kind_of = kinds or {}
    tempo_of = tempos or {}
    sound = [i for i, track in enumerate(tracks) if kind_of.get(track.path) not in tools.CRATES]
    matrix = music_features(tracks, classes, sound)
    library = naming.library(tracks, classes, vocal, beatless, tempo_of)
    energy = energies(tracks)
    position = {track.path: i for i, track in enumerate(tracks)}
    kept = [[position[path] for path in playlist["tracks"] if path in position] for playlist in curated]
    placed = {member for group in kept for member in group}
    loose = [i for i in range(len(tracks)) if i not in placed]
    music = [i for i in loose if kind_of.get(tracks[i].path) not in tools.CRATES]
    spare = {name: [i for i in loose if kind_of.get(tracks[i].path) == name] for name in tools.CRATES}
    homes = tool_homes(curated)
    joinable = [index for index, group in enumerate(kept) if group and index not in homes.values()]
    joined, fresh, unsorted, threshold = (
        (*refreshed(matrix, [kept[index] for index in joinable], music, sound, merge_coherence), merge_coherence)
        if placed
        else ([], *sized_groups(matrix, music, crates))
    )
    absorbed = {index: spare[name] for name, index in homes.items()}
    regrown = dict(zip(joinable, joined))
    grown = [regrown.get(index, group) + absorbed.get(index, []) for index, group in enumerate(kept)]
    if placed:
        decided, twins = naming.steady(
            library, [grown[index] for index in joinable] + fresh, [remembered(curated[index]) for index in joinable] + [None] * len(fresh)
        )
        count = len(joinable)
        folded = {
            joinable[owner]: [member for number, target in twins.items() if target == owner for member in fresh[number - count]]
            for owner in set(twins.values())
        }
        renamed = dict(zip(joinable, decided))
        named = [pair for number, pair in enumerate(decided[count:], count) if number not in twins and pair]
        fresh = [group for number, group in enumerate(fresh, count) if number not in twins]
    else:
        folded, renamed = {}, {}
        fresh, named = naming.folded(library, fresh)
    existing: list[Playlist] = [
        {"id": f"curated-{index}", **saved_fields(playlist, renamed.get(index), whole, tracks, tempo_of),
         "description": description(whole, energy, library), "tracks": by_bpm(whole, tracks)}
        for index, (playlist, group) in enumerate(zip(curated, grown))
        for whole in [group + folded.get(index, [])]
        if whole
    ]
    proposals: list[Playlist] = [
        {"id": f"vibe-{index}", "name": with_range(name, group, tracks, tempo_of), "folder": folder,
         "description": description(group, energy, library), "new": bool(curated), "auto_name": True, "auto_folder": True,
         "tracks": by_bpm(group, tracks)}
        for index, (group, (folder, name)) in enumerate(zip(fresh, named))
    ]
    toolboxes: list[Playlist] = [
        {"id": f"tools-{index}", "name": name, "folder": tools.FOLDER,
         "description": description(group, energy, library),
         "new": bool(curated), "auto_name": True, "auto_folder": True, "tracks": by_bpm(group, tracks)}
        for index, name in enumerate(tools.CRATES)
        for group in [spare[name]]
        if group and name not in homes
    ]
    rest = [unsorted_playlist(by_bpm(unsorted, tracks))] if unsorted else []
    ordered = existing + sorted(proposals, key=lambda p: (p["folder"], p["name"]))
    return Vibes(unique_names(ordered, settled(existing)) + toolboxes + rest, threshold)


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

