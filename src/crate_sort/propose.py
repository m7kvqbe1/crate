import json

from crate_sort import cluster, db, roles
from crate_sort.analyse import style_classes
from crate_sort.config import Config


def propose(config: Config) -> dict[str, int]:
    tracks = cluster.load_tracks(db.connect(config.database_path))
    classes = style_classes(config.models_dir)
    vibes = cluster.vibe_playlists(tracks, classes, cluster.load_curated(config.curated_path))
    mixes = cluster.mix_playlists(tracks)
    sets = roles.role_playlists(tracks, classes, roles.moods(config.models_dir, tracks))
    config.playlists_path.write_text(json.dumps({"vibes": vibes, "mixes": mixes, "roles": sets}, indent=1))
    unsorted = sum(len(p["tracks"]) for p in vibes if p["id"] == "unsorted")
    return {
        "tracks": len(tracks),
        "vibe playlists": len(vibes),
        "unsorted": unsorted,
        "mix playlists": len(mixes),
        "role playlists": len(sets),
    }
