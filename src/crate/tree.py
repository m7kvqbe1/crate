import json
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from typing import TYPE_CHECKING

from crate import runs
from crate.config import Config

if TYPE_CHECKING:
    from crate.cluster import Playlist

ROOT_FOLDER = "Crate"


@dataclass(frozen=True)
class Node:
    name: str
    children: tuple["Node", ...] = ()
    tracks: tuple[str, ...] | None = None

    @property
    def is_folder(self) -> bool:
        return self.tracks is None


def clean(text: str | None) -> str:
    return "".join("’" if char == "\x19" else char for char in (text or "") if char >= " " or char == "\x19")


def folder(name: str, children: Iterable[Node]) -> Node:
    return Node(name, tuple(children))


def playlist(entry: "Playlist") -> Node:
    return Node(clean(entry["name"]), tracks=tuple(entry["tracks"]))


def families(entries: Sequence["Playlist"]) -> list[Node]:
    order = dict.fromkeys(entry["folder"] for entry in entries)
    return [folder(name, [playlist(entry) for entry in entries if entry["folder"] == name]) for name in order]


def crate(vibes: Sequence["Playlist"], mixes: Sequence["Playlist"], sets: Sequence["Playlist"], saved: Sequence["Playlist"]) -> Node:
    crates = [
        folder(name, map(playlist, entries))
        for name, entries in groupby(sorted(vibes, key=lambda entry: entry["folder"]), key=lambda entry: entry["folder"])
    ]
    sections = [
        folder("Crates", crates),
        folder("Tempo", map(playlist, mixes)),
        *([folder("Roles", families(sets))] if sets else []),
        *([folder("Runs", map(playlist, saved))] if saved else []),
    ]
    return folder(ROOT_FOLDER, sections)


def saved_runs(path: Path, backups: Path) -> list["Playlist"]:
    return [{"name": run["name"], "tracks": run["tracks"]} for run in runs.load(path, backups)]


def load(config: Config) -> Node:
    playlists = json.loads(config.playlists_path.read_text())
    return crate(playlists["vibes"], playlists["mixes"], playlists.get("roles", []), saved_runs(config.runs_path, config.backups_dir))


def paths(node: Node) -> Iterator[str]:
    yield from node.tracks or ()
    for child in node.children:
        yield from paths(child)
