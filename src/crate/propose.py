import json
from collections.abc import Mapping
from contextlib import closing

from crate import cluster, db, heads, naming, notes, progress, roles, settings, tempo, tools
from crate.analyse import style_classes
from crate.cluster import Playlist, Track
from crate.config import Config
from crate.files import written
from crate.mix import analysis
from crate.mix.model import Grid

Proposals = tuple[list[Playlist], list[Playlist], list[Playlist], dict[str, float]]


def tally(tracks: int, vibes: list[Playlist], mixes: list[Playlist], sets: list[Playlist]) -> dict[str, int]:
    unsorted = [playlist for playlist in vibes if playlist["id"] == "unsorted"]
    return {
        "tracks": tracks,
        "crates": len(vibes) - len(unsorted),
        "unsorted": sum(len(playlist["tracks"]) for playlist in unsorted),
        "tempo playlists": len(mixes),
        "role playlists": len(sets),
    }


def proposals(
    config: Config, tracks: list[Track], beatless: frozenset[str], grids: Mapping[str, tuple[Grid, float]], report: progress.Report
) -> Proposals:
    if not tracks:
        return [], [], [], {}
    classes = style_classes(config.models_dir)
    tempos = tempo.tempos(tracks, classes, grids)
    report(0.3, "grouping vibes")
    curated = cluster.load_curated(config.curated_path, config.backups_dir)
    crates = settings.load(config.settings_path).get("crates", cluster.CRATES)
    voice = heads.predict(config.models_dir, tracks, notes.VOCAL_HEAD)
    vocal = frozenset(track.path for track, chance in zip(tracks, voice) if chance >= notes.VOCAL_THRESHOLD)
    kickless = frozenset(path for path, (grid, _) in grids.items() if not grid.kicks)
    silent = naming.beatless(tracks, classes, beatless.difference(grids), kickless)
    vibes = cluster.vibe_playlists(
        tracks, classes, curated, tools.kinds(tracks, classes, beatless), tempos, crates=crates, vocal=vocal, beatless=silent
    )
    report(0.7, "banding tempo playlists")
    mixes = cluster.mix_playlists(tracks, tempos)
    report(0.75, "finding roles")
    sets = roles.role_playlists(tracks, classes, roles.moods(config.models_dir, tracks))
    return vibes, mixes, sets, tempos


def propose(config: Config) -> dict[str, int]:
    report = progress.reporter(interval=0)
    report(0.0, "loading tracks")
    with closing(db.connect(config.database_path)) as connection:
        tracks = cluster.load_tracks(connection)
        paths = [track.path for track in tracks]
        grids = analysis.stored_grids(connection, paths)
        beatless = tools.beatless(connection, paths, grids)
    vibes, mixes, sets, tempos = proposals(config, tracks, beatless, grids, report)
    written(config.playlists_path, json.dumps({"vibes": vibes, "mixes": mixes, "roles": sets, "tempos": tempos}, indent=1))
    report(1.0, "done")
    return tally(len(tracks), vibes, mixes, sets)
