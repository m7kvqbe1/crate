import json
from contextlib import closing
from pathlib import Path

import numpy as np
import pytest
import seeded

from crate import db, propose, roles, tools
from crate.cluster import Playlist
from crate.config import Config
from crate.mix import analysis

NOTHING = {"tracks": 0, "crates": 0, "unsorted": 0, "tempo playlists": 0, "role playlists": 0}


def test_writes_no_crates_for_an_empty_library(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    assert propose.propose(config) == NOTHING
    assert json.loads(config.playlists_path.read_text()) == {"vibes": [], "mixes": [], "roles": []}


def test_files_dj_tools_in_the_tools_crates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(12))
    with closing(db.connect(config.database_path)) as connection:
        connection.execute("UPDATE analysis SET duration = 45 WHERE path = '/music/0.flac'")
        connection.execute("UPDATE analysis SET duration = 150 WHERE path = '/music/1.flac'")
        connection.execute("UPDATE tracks SET title = 'Intro' WHERE path = '/music/1.flac'")
        connection.commit()
        analysis.store(connection, "/music/1.flac", 1.0, f"ValueError: {analysis.NO_GRID}")
    monkeypatch.setattr(roles, "moods", lambda models_dir, tracks: {head: np.zeros(len(tracks), dtype=np.float32) for head in roles.MOODS})
    propose.propose(config)
    vibes = json.loads(config.playlists_path.read_text())["vibes"]
    assert [(vibe["name"], sorted(vibe["tracks"])) for vibe in vibes if vibe["folder"] == tools.FOLDER] == [
        (tools.SKETCHES, ["/music/0.flac", "/music/1.flac"])
    ]


def test_counts_crates_without_the_unsorted_list() -> None:
    vibes: list[Playlist] = [
        {"id": "vibe-1", "name": "Deep", "folder": "House", "description": "", "tracks": ["/a", "/b"]},
        {"id": "unsorted", "name": "Unsorted", "folder": "Unsorted", "description": "", "tracks": ["/c"]},
    ]
    assert propose.tally(3, vibes, [], []) == {**NOTHING, "tracks": 3, "crates": 1, "unsorted": 1}
