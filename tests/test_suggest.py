import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import seeded

from crate_sort import suggest
from crate_sort.cluster import Track
from crate_sort.config import Config
from crate_sort.suggest import Library


@pytest.mark.parametrize(
    ("current", "candidate", "move"),
    [
        ("8A", "8A", "same key"),
        ("8A", "9A", "+1 key"),
        ("8A", "7A", "−1 key"),
        ("12A", "1A", "+1 key"),
        ("1B", "12B", "−1 key"),
        ("8A", "8B", "relative key"),
        ("8A", "10A", "+2 key lift"),
        ("8A", None, "key unknown"),
        ("8A", "3A", None),
        ("8A", "9B", None),
    ],
)
def test_names_camelot_moves(current: str, candidate: str | None, move: str | None) -> None:
    found = suggest.key_move(current, candidate)
    assert (found[0] if found else None) == move


@pytest.mark.parametrize(
    ("current", "candidate", "percent", "label"),
    [(120, 120, 0.0, ""), (120, 123, 2.5, ""), (124, 120, -3.2, ""), (174, 86, -1.1, "half-time"), (85, 172, 1.2, "double-time")],
)
def test_measures_tempo_shift(current: float, candidate: float, percent: float, label: str) -> None:
    shift, found = suggest.tempo_shift(current, candidate)
    assert (round((math.exp(shift) - 1) * 100, 1), found) == (percent, label)


@pytest.mark.parametrize(("delta", "note"), [(0.3, "lifts"), (0.05, "holds"), (-0.05, "holds"), (-0.2, "drops")])
def test_describes_energy_changes(delta: float, note: str) -> None:
    assert suggest.energy_note(delta) == note


def make_track(path: str, bpm: float, key: str | None, artist: str = "Artist", title: str | None = None) -> Track:
    return Track(
        path=path, artist=artist, title=title or path, bpm=bpm, key=key, rms_db=-10, danceability=1, onset_rate=4,
        styles=(), activations=np.zeros(2, dtype=np.float32), embedding=np.zeros(2, dtype=np.float32),
    )


@pytest.fixture
def library() -> Library:
    tracks = [
        make_track("/start", 124, "8A"),
        make_track("/close-sound", 125, "9A"),
        make_track("/same-key-far-sound", 124, "8A"),
        make_track("/clashing-key", 124, "3A"),
        make_track("/too-fast", 140, "8A"),
        make_track("/half-time", 62, "8B"),
    ]
    matrix = suggest.cluster.normalise_rows(np.array([[1, 0], [0.95, 0.3], [0.2, 1], [1, 0], [1, 0], [0.9, 0.4]], dtype=np.float32))
    return Library(tracks, matrix, np.array([0.5, 0.6, 0.5, 0.5, 0.5, 0.2]))


def test_suggests_mixable_tracks_best_first(library: Library) -> None:
    found = suggest.suggestions(library, "/start")
    assert [item["path"] for item in found] == ["/close-sound", "/half-time", "/same-key-far-sound"]
    assert {key: found[0][key] for key in ("key", "tempo", "energy")} == {"key": "+1 key", "tempo": "+0.8%", "energy": "holds"}
    assert found[1]["energy"] == "drops"


def test_leaves_out_the_tracks_already_in_the_run(library: Library) -> None:
    found = suggest.suggestions(library, "/start", 2, leaving_out=frozenset({"/close-sound"}))
    assert [item["path"] for item in found] == ["/half-time", "/same-key-far-sound"]


@pytest.mark.parametrize(
    ("titles", "run", "paths"),
    [
        ({"/start": "Deeper", "/close-sound": "Deeper (Dub Mix)"}, frozenset(), ["/half-time", "/same-key-far-sound"]),
        ({"/close-sound": "Deeper", "/half-time": "Deeper - Hilo Edit"}, frozenset({"/close-sound"}), ["/same-key-far-sound"]),
    ],
)
def test_leaves_out_other_versions_of_the_tunes_in_the_run(
    library: Library, titles: dict[str, str], run: frozenset[str], paths: list[str]
) -> None:
    retitled = Library([replace(track, title=titles.get(track.path, track.title)) for track in library.tracks], library.matrix, library.energy)
    assert [item["path"] for item in suggest.suggestions(retitled, "/start", leaving_out=run)] == paths


@pytest.mark.parametrize(("query", "paths"), [("close", ["/close-sound"]), ("ARTIST far", ["/same-key-far-sound"]), ("nothing", [])])
def test_searches_by_artist_title_and_path(library: Library, query: str, paths: list[str]) -> None:
    assert [track.path for track in suggest.search(library, query)] == paths


def test_reloads_the_library_once_more_tracks_are_analysed(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(3))
    assert len(suggest.load(config).tracks) == 3
    seeded.analysed(config, range(3, 5))
    assert [track.title for track in suggest.load(config).tracks] == [f"Tune {number}" for number in range(5)]
