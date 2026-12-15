import json
from pathlib import Path

from crate_sort import runs, tree
from crate_sort.cluster import Playlist
from crate_sort.config import Config
from crate_sort.tree import Node

VIBES: list[Playlist] = [
    {"name": "Deep · 118–122", "folder": "Deep House", "tracks": ["/eple.flac"]},
    {"name": "Acid\x19s", "folder": "Acid", "tracks": ["/c.mp3"]},
]
MIXES: list[Playlist] = [{"name": "120–123 BPM", "folder": "Mix", "tracks": ["/c.mp3", "/eple.flac"]}]
SETS: list[Playlist] = [
    {"name": "Warm-up", "folder": "House", "tracks": ["/eple.flac"]},
    {"name": "Peak time", "folder": "Techno", "tracks": ["/c.mp3"]},
    {"name": "Peak time", "folder": "House", "tracks": ["/c.mp3"]},
]
SAVED: list[Playlist] = [{"name": "Friday", "tracks": ["/eple.flac", "/loose.wav"]}]


def shape(node: Node) -> object:
    return (node.name, [shape(child) for child in node.children]) if node.is_folder else (node.name, list(node.tracks or ()))


def test_builds_the_crate_sort_folder_tree() -> None:
    assert shape(tree.crate_sort(VIBES, MIXES, SETS, SAVED)) == (
        "Crate Sort",
        [
            ("Crates", [("Acid", [("Acid’s", ["/c.mp3"])]), ("Deep House", [("Deep · 118–122", ["/eple.flac"])])]),
            ("Mix", [("120–123 BPM", ["/c.mp3", "/eple.flac"])]),
            ("Roles", [("House", [("Warm-up", ["/eple.flac"]), ("Peak time", ["/c.mp3"])]), ("Techno", [("Peak time", ["/c.mp3"])])]),
            ("Runs", [("Friday", ["/eple.flac", "/loose.wav"])]),
        ],
    )


def test_leaves_out_empty_roles_and_runs() -> None:
    assert [child.name for child in tree.crate_sort(VIBES, MIXES, [], []).children] == ["Crates", "Mix"]


def test_lists_tracks_in_tree_order() -> None:
    assert list(tree.paths(tree.crate_sort(VIBES, MIXES, [], SAVED))) == [
        "/c.mp3",
        "/eple.flac",
        "/c.mp3",
        "/eple.flac",
        "/eple.flac",
        "/loose.wav",
    ]


def test_loads_playlists_and_saved_runs(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    config.playlists_path.write_text(json.dumps({"vibes": VIBES, "mixes": MIXES}))
    runs.save(config.runs_path, [{"id": "run-1", "name": "Friday", "tracks": ["/eple.flac", "/loose.wav"]}])
    assert tree.load(config) == tree.crate_sort(VIBES, MIXES, [], SAVED)
