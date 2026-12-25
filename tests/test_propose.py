import json
from contextlib import closing
from pathlib import Path

import fake_grids
import numpy as np
import pytest
import seeded

from crate import cluster, db, heads, notes, propose, settings, tools
from crate.cluster import Playlist
from crate.config import Config
from crate.files import fingerprint, save_json
from crate.mix import analysis

NOTHING = {"tracks": 0, "crates": 0, "unsorted": 0, "tempo playlists": 0, "role playlists": 0}


def silent(models_dir: Path, tracks: list[cluster.Track], head: str) -> np.ndarray:
    return np.zeros(len(tracks), dtype=np.float32)


def test_writes_no_crates_for_an_empty_library(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    assert propose.propose(config) == NOTHING
    assert json.loads(config.playlists_path.read_text()) == {"vibes": [], "mixes": [], "roles": [], "tempos": {}, "merge_coherence": 0.775, "curated_hash": ""}


def test_marks_the_crates_with_the_saved_crates_they_were_made_from_once_a_broken_file_is_put_back(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    save_json(config.curated_path, config.backups_dir, [{"name": "Sunday", "folder": "Mine", "tracks": []}])
    save_json(config.curated_path, config.backups_dir, [])
    config.curated_path.write_text("{not json")
    propose.propose(config)
    assert json.loads(config.playlists_path.read_text())["curated_hash"] == fingerprint(config.curated_path) != ""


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
    monkeypatch.setattr(heads, "predict", silent)
    propose.propose(config)
    vibes = json.loads(config.playlists_path.read_text())["vibes"]
    assert [(vibe["name"], sorted(vibe["tracks"])) for vibe in vibes if vibe["folder"] == tools.FOLDER] == [
        (tools.SKETCHES, ["/music/0.flac", "/music/1.flac"])
    ]


def test_takes_crate_ranges_and_tempo_bands_from_the_beat_grids(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(12))
    with closing(db.connect(config.database_path)) as connection:
        for number in range(12):
            analysis.store(connection, f"/music/{number}.flac", 1.0, fake_grids.steady(f"/music/{number}.flac"))
    monkeypatch.setattr(heads, "predict", silent)
    propose.propose(config)
    playlists = json.loads(config.playlists_path.read_text())
    assert {vibe["name"].rsplit(" · ", 1)[-1] for vibe in playlists["vibes"] if vibe["id"] != "unsorted"} == {"120–120"}
    assert [mix["name"] for mix in playlists["mixes"]] == ["120–123 BPM"]
    assert playlists["tempos"] == {f"/music/{number}.flac": 120.0 for number in range(12)}


def test_hands_the_namer_the_tracks_with_a_voice_and_those_with_no_beat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(12))
    with closing(db.connect(config.database_path)) as connection:
        analysis.store(connection, "/music/0.flac", 1.0, f"ValueError: {analysis.NO_GRID}")
        analysis.store(connection, "/music/1.flac", 1.0, fake_grids.steady("/music/1.flac"))
    asked: dict[str, frozenset[str]] = {}
    sort = cluster.vibe_playlists
    monkeypatch.setattr(cluster, "vibe_playlists", lambda *args, **kwargs: asked.update(kwargs) or sort(*args, **kwargs))
    monkeypatch.setattr(
        heads, "predict", lambda models_dir, tracks, head: np.array([head == notes.VOCAL_HEAD and track.path == "/music/2.flac" for track in tracks], dtype=np.float32)
    )
    propose.propose(config)
    assert (asked["vocal"], asked["beatless"]) == ({"/music/2.flac"}, {"/music/0.flac", "/music/1.flac"})


@pytest.mark.parametrize(("stored", "crates"), [(None, 40), ({"crates": 20}, 20)])
def test_sorts_into_the_number_of_crates_in_the_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stored: settings.Settings | None, crates: int
) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(12))
    if stored:
        settings.update(config.settings_path, stored)
    asked: list[int] = []
    sort = cluster.vibe_playlists
    monkeypatch.setattr(cluster, "vibe_playlists", lambda *args, **kwargs: asked.append(kwargs["crates"]) or sort(*args, **kwargs))
    monkeypatch.setattr(heads, "predict", silent)
    propose.propose(config)
    assert asked == [crates]


@pytest.mark.parametrize(("stored", "threshold"), [({}, cluster.MERGE_COHERENCE), ({"merge_coherence": 0.8}, 0.8)])
def test_refreshes_saved_crates_at_the_threshold_they_were_sorted_with(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stored: dict[str, float], threshold: float
) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(12))
    config.playlists_path.write_text(json.dumps({"vibes": [], **stored}))
    config.curated_path.write_text(json.dumps([{"name": "Sunday", "folder": "Mine", "tracks": ["/music/0.flac"]}]))
    asked: list[float] = []
    sort = cluster.vibe_playlists
    monkeypatch.setattr(cluster, "vibe_playlists", lambda *args, **kwargs: asked.append(kwargs["merge_coherence"]) or sort(*args, **kwargs))
    monkeypatch.setattr(heads, "predict", silent)
    propose.propose(config)
    assert asked == [threshold]
    assert json.loads(config.playlists_path.read_text())["merge_coherence"] == threshold


def test_counts_crates_without_the_unsorted_list() -> None:
    vibes: list[Playlist] = [
        {"id": "vibe-1", "name": "Deep", "folder": "House", "description": "", "tracks": ["/a", "/b"]},
        {"id": "unsorted", "name": "Unsorted", "folder": "Unsorted", "description": "", "tracks": ["/c"]},
    ]
    assert propose.tally(3, vibes, [], []) == {**NOTHING, "tracks": 3, "crates": 1, "unsorted": 1}
