import json
import re
from collections.abc import Mapping
from datetime import datetime, timezone
from functools import reduce
from typing import TypedDict

from crate import cluster, propose, tempo, tools
from crate.analyse import style_classes
from crate.cluster import Curated, Playlist
from crate.config import Config
from crate.files import fingerprint, save_json, written

CARRY_JACCARD = 0.2
CARRY_SHARE = 0.5
STAYING_SHARE = 0.5
OLD_STYLES = 2
LIST_COMMA = re.compile(r",\s+(?:&\s+)?")
CHANGED = "your saved crates changed since this preview: re-sort again"
NOT_BUILT = "there are no crates to re-sort yet: update your library first"
NOTHING_TO_UNDO = "there's no re-sort to undo"
SEND_PREVIEW = "send back the preview's token, vibes and merge_coherence"
RESTORED = ("made", "curated", "vibes", "merge_coherence", "curated_hash")


class Named(TypedDict):
    name: str
    folder: str
    tracks: int


class Count(TypedDict):
    crates: int
    unsorted: int


class Preview(TypedDict):
    token: str
    vibes: list[Playlist]
    merge_coherence: float
    before: Count
    after: Count
    staying: float
    carried: list[Named]
    dropped: list[Named]


class Undo(TypedDict):
    made: str
    crates: int
    changed: bool


class Refused(Exception):
    pass


def built(config: Config) -> dict[str, object]:
    if not config.playlists_path.exists():
        raise Refused(NOT_BUILT)
    return json.loads(config.playlists_path.read_text())


def old_folders(classes: list[str]) -> dict[str, set[str]]:
    pairs = [(style, LIST_COMMA.sub(" & ", style if genre == "Electronic" else genre)) for genre, _, style in (name.partition("---") for name in classes)]
    return {style: {folder for each, folder in pairs if each == style} for style, _ in pairs}


def made_by_crate(crate: Curated, folders: dict[str, set[str]]) -> bool:
    if crate.get("auto_name") or (crate["folder"] == tools.FOLDER and crate["name"] in tools.CRATES):
        return True
    parts = cluster.bare_name(crate["name"]).split(" · ")
    styles = parts[1].split(", ") if len(parts) == 2 else []
    return (
        len(parts) <= 2
        and len(styles) <= OLD_STYLES
        and crate["folder"] in folders.get(parts[0], set())
        and all(style in folders for style in styles)
    )


def carried(old: list[Curated], typed: list[bool], new: list[Playlist]) -> dict[int, int]:
    targets = [index for index, vibe in enumerate(new) if vibe["id"].startswith("vibe-")]
    groups = [set(new[index]["tracks"]) for index in targets]
    present = {path for vibe in new for path in vibe["tracks"]}
    picks = [
        (overlap, number, targets[best])
        for number, crate in enumerate(old)
        for mine in [set(crate["tracks"]) & present]
        if typed[number] and mine and targets
        for best in [max(range(len(targets)), key=lambda target: (len(mine & groups[target]), -target))]
        for overlap in [len(mine & groups[best])]
        if overlap / len(mine | groups[best]) >= CARRY_JACCARD or overlap >= CARRY_SHARE * len(mine)
    ]
    return reduce(lambda taken, pick: taken if pick[2] in taken.values() else {**taken, pick[1]: pick[2]}, sorted(picks, key=lambda pick: (-pick[0], pick[1])), {})


def named(vibe: Playlist, saved: Curated, tempos: Mapping[str, float]) -> Playlist:
    bare: Playlist = {key: value for key, value in vibe.items() if key not in cluster.AUTO}
    name = cluster.saved_name(saved["name"], [tempos.get(path) for path in vibe["tracks"]])
    return {**bare, "name": name, "auto_folder": True} if saved.get("auto_folder") else {**bare, "name": name, "folder": saved["folder"]}


def counted(vibes: list[Playlist]) -> Count:
    return {"crates": sum(vibe["id"] != "unsorted" for vibe in vibes), "unsorted": sum(len(vibe["tracks"]) for vibe in vibes if vibe["id"] == "unsorted")}


def staying(old: list[set[str]], new: list[Playlist]) -> float:
    groups = [set(vibe["tracks"]) for vibe in new if vibe["id"] != "unsorted"]
    held = [max((len(mine & group) for group in groups), default=0) for mine in old]
    saved = sum(len(mine) for mine in old)
    return sum(most for most, mine in zip(held, old) if most >= STAYING_SHARE * len(mine)) / saved if saved else 0.0


def preview(config: Config) -> Preview:
    before = counted(built(config).get("vibes", []))
    old = cluster.load_curated(config.curated_path, config.backups_dir)
    token = fingerprint(config.curated_path)
    tracks, beatless, grids = propose.loaded(config)
    if not tracks:
        return {"token": token, "vibes": [], "merge_coherence": cluster.MERGE_COHERENCE, "before": before, "after": counted([]), "staying": 0.0, "carried": [], "dropped": []}
    classes = style_classes(config.models_dir)
    tempos = tempo.tempos(tracks, classes, grids)
    fresh, threshold = propose.vibes(config, tracks, classes, tempos, beatless, grids, [])
    folders = old_folders(classes)
    typed = [not made_by_crate(crate, folders) for crate in old]
    taken = carried(old, typed, fresh)
    names = {new: old[number] for number, new in taken.items()}
    renamed = [named(vibe, names[index], tempos) if index in names else vibe for index, vibe in enumerate(fresh)]
    vibes = cluster.unique_names(renamed, frozenset(index for index, vibe in enumerate(renamed) if index in names or not vibe["id"].startswith("vibe-")))
    present = {track.path for track in tracks}
    mine = [set(crate["tracks"]) & present for crate in old]
    return {
        "token": token,
        "vibes": vibes,
        "merge_coherence": threshold,
        "before": before,
        "after": counted(vibes),
        "staying": staying([group for group in mine if group], vibes),
        "carried": [{"name": vibes[new]["name"], "folder": vibes[new]["folder"], "tracks": len(vibes[new]["tracks"])} for _, new in sorted(taken.items())],
        "dropped": [
            {"name": crate["name"], "folder": crate["folder"], "tracks": len(mine[number])}
            for number, crate in enumerate(old)
            if typed[number] and mine[number] and number not in taken
        ],
    }


def proper(vibe: object) -> bool:
    return (
        isinstance(vibe, dict)
        and all(isinstance(vibe.get(key), str) for key in ("id", "name", "folder"))
        and isinstance(vibe.get("tracks"), list)
        and all(isinstance(path, str) for path in vibe["tracks"])
    )


def request_from(payload: object) -> tuple[str, list[Playlist], float] | str:
    if not isinstance(payload, dict):
        return SEND_PREVIEW
    token, vibes, threshold = payload.get("token"), payload.get("vibes"), payload.get("merge_coherence")
    if not isinstance(token, str) or not isinstance(vibes, list) or not all(map(proper, vibes)):
        return SEND_PREVIEW
    if isinstance(threshold, bool) or not isinstance(threshold, int | float):
        return SEND_PREVIEW
    return token, vibes, float(threshold)


def renumbered(vibes: list[Playlist]) -> list[Playlist]:
    saved = [vibe for vibe in vibes if vibe["id"] != "unsorted"]
    return [{**vibe, "id": f"curated-{index}"} for index, vibe in enumerate(saved)] + [vibe for vibe in vibes if vibe["id"] == "unsorted"]


def apply(config: Config, token: str, vibes: list[Playlist], threshold: float) -> int:
    playlists = built(config)
    current = cluster.load_curated(config.curated_path, config.backups_dir)
    if token != fingerprint(config.curated_path):
        raise Refused(CHANGED)
    saved = renumbered(vibes)
    curated = cluster.curated_from(saved)
    earlier = json.loads(config.resort_path.read_text()) if config.resort_path.exists() else None
    before = (
        {key: earlier[key] for key in RESTORED}
        if earlier is not None and earlier["applied"] == current
        else {
            "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "curated": current,
            "vibes": playlists.get("vibes", []),
            "merge_coherence": propose.stored_threshold(config),
            "curated_hash": playlists.get("curated_hash"),
        }
    )
    config.backups_dir.mkdir(parents=True, exist_ok=True)
    written(config.resort_path, json.dumps({**before, "applied": curated}))
    save_json(config.curated_path, config.backups_dir, curated)
    marks = {"vibes": saved, "merge_coherence": threshold, "curated_hash": fingerprint(config.curated_path)}
    written(config.playlists_path, json.dumps({**playlists, **marks}, indent=1))
    return len(curated)


def undo_point(config: Config) -> Undo | None:
    if not config.resort_path.exists():
        return None
    point = json.loads(config.resort_path.read_text())
    current = cluster.load_curated(config.curated_path, config.backups_dir)
    return {"made": point["made"], "crates": counted(point["vibes"])["crates"], "changed": current != point["applied"]}


def topped_up(vibes: list[Playlist], current: list[Playlist]) -> list[Playlist]:
    present = list(dict.fromkeys(path for vibe in current for path in vibe["tracks"]))
    known = set(present)
    kept = [{**vibe, "tracks": [path for path in vibe["tracks"] if path in known]} for vibe in vibes]
    placed = {path for vibe in kept for path in vibe["tracks"]}
    added = [path for path in present if path not in placed]
    loose = [path for vibe in kept if vibe["id"] == "unsorted" for path in vibe["tracks"]] + added
    return [vibe for vibe in kept if vibe["id"] != "unsorted" and vibe["tracks"]] + ([cluster.unsorted_playlist(loose)] if loose else [])


def before_first_save(point: Mapping[str, object]) -> bool:
    return point["curated"] == [] and point["curated_hash"] == ""


def undo(config: Config) -> int:
    playlists = built(config)
    if not config.resort_path.exists():
        raise Refused(NOTHING_TO_UNDO)
    point = json.loads(config.resort_path.read_text())
    if before_first_save(point):
        config.curated_path.unlink(missing_ok=True)
    else:
        save_json(config.curated_path, config.backups_dir, point["curated"])
    vibes = topped_up(point["vibes"], playlists.get("vibes", []))
    marks = {"vibes": vibes, "merge_coherence": point["merge_coherence"], "curated_hash": point["curated_hash"]}
    written(config.playlists_path, json.dumps({**playlists, **marks}, indent=1))
    config.resort_path.unlink()
    return len(point["curated"])
