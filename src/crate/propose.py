import json

from crate import cluster, db, progress, roles
from crate.analyse import style_classes
from crate.cluster import Playlist, Track
from crate.config import Config
from crate.files import written

Proposals = tuple[list[Playlist], list[Playlist], list[Playlist]]


def tally(tracks: int, vibes: list[Playlist], mixes: list[Playlist], sets: list[Playlist]) -> dict[str, int]:
    unsorted = [playlist for playlist in vibes if playlist["id"] == "unsorted"]
    return {
        "tracks": tracks,
        "crates": len(vibes) - len(unsorted),
        "unsorted": sum(len(playlist["tracks"]) for playlist in unsorted),
        "tempo playlists": len(mixes),
        "role playlists": len(sets),
    }


def proposals(config: Config, tracks: list[Track], report: progress.Report) -> Proposals:
    if not tracks:
        return [], [], []
    classes = style_classes(config.models_dir)
    report(0.3, "grouping vibes")
    vibes = cluster.vibe_playlists(tracks, classes, cluster.load_curated(config.curated_path, config.backups_dir))
    report(0.7, "banding tempo playlists")
    mixes = cluster.mix_playlists(tracks)
    report(0.75, "finding roles")
    sets = roles.role_playlists(tracks, classes, roles.moods(config.models_dir, tracks))
    return vibes, mixes, sets


def propose(config: Config) -> dict[str, int]:
    report = progress.reporter(interval=0)
    report(0.0, "loading tracks")
    tracks = cluster.load_tracks(db.connect(config.database_path))
    vibes, mixes, sets = proposals(config, tracks, report)
    written(config.playlists_path, json.dumps({"vibes": vibes, "mixes": mixes, "roles": sets}, indent=1))
    report(1.0, "done")
    return tally(len(tracks), vibes, mixes, sets)
