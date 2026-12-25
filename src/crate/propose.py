import json
from collections.abc import Mapping
from contextlib import closing

from crate import cluster, db, heads, naming, notes, progress, roles, settings, tempo, tools
from crate.analyse import style_classes
from crate.cluster import Curated, Playlist, Track
from crate.config import Config
from crate.files import fingerprint, written
from crate.mix import analysis
from crate.mix.model import Grid

Proposals = tuple[list[Playlist], list[Playlist], list[Playlist], dict[str, float], float]


def tally(tracks: int, vibes: list[Playlist], mixes: list[Playlist], sets: list[Playlist]) -> dict[str, int]:
    unsorted = [playlist for playlist in vibes if playlist["id"] == "unsorted"]
    return {
        "tracks": tracks,
        "crates": len(vibes) - len(unsorted),
        "unsorted": sum(len(playlist["tracks"]) for playlist in unsorted),
        "tempo playlists": len(mixes),
        "role playlists": len(sets),
    }


def stored_threshold(config: Config) -> float:
    if not config.playlists_path.exists():
        return cluster.MERGE_COHERENCE
    return float(json.loads(config.playlists_path.read_text()).get("merge_coherence", cluster.MERGE_COHERENCE))


def vibes(
    config: Config,
    tracks: list[Track],
    classes: list[str],
    tempos: Mapping[str, float],
    beatless: frozenset[str],
    grids: Mapping[str, tuple[Grid, float]],
    curated: list[Curated],
) -> cluster.Vibes:
    crates = settings.load(config.settings_path).get("crates", cluster.CRATES)
    voice = heads.predict(config.models_dir, tracks, notes.VOCAL_HEAD)
    vocal = frozenset(track.path for track, chance in zip(tracks, voice) if chance >= notes.VOCAL_THRESHOLD)
    kickless = frozenset(path for path, (grid, _) in grids.items() if not grid.kicks)
    silent = naming.beatless(tracks, classes, beatless.difference(grids), kickless)
    return cluster.vibe_playlists(
        tracks, classes, curated, tools.kinds(tracks, classes, beatless), tempos,
        crates=crates, vocal=vocal, beatless=silent, merge_coherence=stored_threshold(config),
    )


def proposals(
    config: Config,
    tracks: list[Track],
    beatless: frozenset[str],
    grids: Mapping[str, tuple[Grid, float]],
    curated: list[Curated],
    report: progress.Report,
) -> Proposals:
    if not tracks:
        return [], [], [], {}, stored_threshold(config)
    classes = style_classes(config.models_dir)
    tempos = tempo.tempos(tracks, classes, grids)
    report(0.3, "grouping vibes")
    crates, threshold = vibes(config, tracks, classes, tempos, beatless, grids, curated)
    report(0.7, "banding tempo playlists")
    mixes = cluster.mix_playlists(tracks, tempos)
    report(0.75, "finding roles")
    sets = roles.role_playlists(tracks, classes, roles.moods(config.models_dir, tracks))
    return crates, mixes, sets, tempos, threshold


def loaded(config: Config) -> tuple[list[Track], frozenset[str], dict[str, tuple[Grid, float]]]:
    with closing(db.connect(config.database_path)) as connection:
        tracks = cluster.load_tracks(connection)
        paths = [track.path for track in tracks]
        grids = analysis.stored_grids(connection, paths)
        return tracks, tools.beatless(connection, paths, grids), grids


def propose(config: Config) -> dict[str, int]:
    report = progress.reporter(interval=0)
    report(0.0, "loading tracks")
    curated = cluster.load_curated(config.curated_path, config.backups_dir)
    seen = fingerprint(config.curated_path)
    tracks, beatless, grids = loaded(config)
    crates, mixes, sets, tempos, threshold = proposals(config, tracks, beatless, grids, curated, report)
    built = {"vibes": crates, "mixes": mixes, "roles": sets, "tempos": tempos, "merge_coherence": threshold, "curated_hash": seen}
    written(config.playlists_path, json.dumps(built, indent=1))
    report(1.0, "done")
    return tally(len(tracks), crates, mixes, sets)
