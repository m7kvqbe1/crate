import json
from pathlib import Path

from crate_sort import propose
from crate_sort.cluster import Playlist
from crate_sort.config import Config

NOTHING = {"tracks": 0, "crates": 0, "unsorted": 0, "mix playlists": 0, "role playlists": 0}


def test_writes_no_crates_for_an_empty_library(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    assert propose.propose(config) == NOTHING
    assert json.loads(config.playlists_path.read_text()) == {"vibes": [], "mixes": [], "roles": []}


def test_counts_crates_without_the_unsorted_list() -> None:
    vibes: list[Playlist] = [
        {"id": "vibe-1", "name": "Deep", "folder": "House", "description": "", "tracks": ["/a", "/b"]},
        {"id": "unsorted", "name": "Unsorted", "folder": "Unsorted", "description": "", "tracks": ["/c"]},
    ]
    assert propose.tally(3, vibes, [], []) == {**NOTHING, "tracks": 3, "crates": 1, "unsorted": 1}
