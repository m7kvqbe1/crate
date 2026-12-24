from contextlib import closing
from pathlib import Path

import numpy as np
import pytest
from fake_grids import SHAPE

from crate import db, tools
from crate.cluster import Track
from crate.mix import analysis
from crate.mix.model import Analysis, Grid

CLASSES = ["Electronic---Deep House", "Non-Music---Spoken Word", "Non-Music---Interview", "Electronic---Techno"]


def track(title: str | None, duration: float = 300, spoken: float = 0.0, path: str = "/music/a.flac") -> Track:
    return Track(
        path=path, artist="Velvet Orchard", title=title, bpm=124, key="8A", rms_db=-10, danceability=1, onset_rate=4, styles=(),
        activations=np.array([0.6, spoken / 2, spoken / 2, 0.1], dtype=np.float32), embedding=np.array([1, 0], dtype=np.float32),
        duration=duration,
    )


@pytest.mark.parametrize(
    ("found", "flat", "kind"),
    [
        (track("Copper Tide (Acapella)", 420), False, tools.VOCALS),
        (track("Copper Tide (A Cappella)", 420), False, tools.VOCALS),
        (track("Copper Tide (Vocals Only)", 420), False, tools.VOCALS),
        (track("Copper Tide (Scratchapella)", 420), False, tools.VOCALS),
        (track("Copper Tide (The Vox)", 420), False, tools.VOCALS),
        (track("Copper Tide (Locked Groove)", 420), False, tools.LOOPS),
        (track("Copper Tide (Acapella Loop)", 420), False, tools.VOCALS),
        (track("Copper Tide (DJ Tool)", 420), False, tools.SKETCHES),
        (track("Copper Tide (Snippet)", 420), False, tools.SKETCHES),
        (track("Copper Tide (Research Hook)", 420), False, tools.SKETCHES),
        (track("Copper Tide (Clip)", 420), False, tools.SKETCHES),
        (track("Skit", 420), False, tools.SKETCHES),
        (track("Interview", 420), False, tools.SKETCHES),
        (track("Intro", 150), True, tools.SKETCHES),
        (track("Intro", 150), False, None),
        (track("Intro", 80), False, tools.SKETCHES),
        (track("Intro", 90), False, None),
        (track("Intro", 180), True, None),
        (track("Intro", 200), True, None),
        (track("Copper Tide (Outro)", 150), True, tools.SKETCHES),
        (track("Copper Tide (Interlude)", 150), True, tools.SKETCHES),
        (track("Copper Tide (Reprise)", 150), True, tools.SKETCHES),
        (track("Copper Tide (Prologue)", 150), True, tools.SKETCHES),
        (track("Copper Tide (Epilogue)", 150), True, tools.SKETCHES),
        (track("Copper Tide (Segue)", 150), True, tools.SKETCHES),
        (track("Copper Tide (Excerpt)", 150), True, tools.SKETCHES),
        (track("Copper Tide (Loop)", 80), False, tools.LOOPS),
        (track("Copper Tide (Loop)", 150), False, None),
        (track("Copper Tide", 45), False, tools.SKETCHES),
        (track(None, 45), False, tools.SKETCHES),
        (track("Copper Tide", 60), False, None),
        (track("Copper Tide", 0), True, None),
        (track("Copper Tide", spoken=0.25), True, tools.SKETCHES),
        (track("Copper Tide", spoken=0.25), False, None),
        (track("Copper Tide", spoken=0.15), True, None),
        (track("Copper Tide (Radio Edit)", 200), False, None),
        (track("Copper Tide (Extended Mix)", 420), True, None),
    ],
)
def test_spots_dj_tools_by_title_length_and_sound(found: Track, flat: bool, kind: str | None) -> None:
    beatless = frozenset({found.path}) if flat else frozenset()
    assert tools.kinds([found], CLASSES, beatless).get(found.path) == kind


@pytest.mark.parametrize(
    "classes",
    [
        ["Electronic---Deep House", "Electronic---Techno", "Jazz---Fusion", "Funk / Soul---Disco"],
        ["Electronic---Deep House", "Non-Music---Field Recording", "Non-Music---Political", "Electronic---Techno"],
    ],
)
def test_hears_speech_only_through_the_spoken_styles(classes: list[str]) -> None:
    talk = track("Copper Tide", spoken=0.25)
    assert tools.kinds([talk], classes, frozenset({talk.path})) == {}


@pytest.mark.parametrize(
    ("kicks", "duration", "share"),
    [(range(4), 64, 0.5), (range(3), 64, 0.375), (range(12), 64, 1.0), (range(4), 0, 0.0)],
)
def test_measures_how_much_of_a_track_has_a_kick(kicks: range, duration: float, share: float) -> None:
    assert tools.kick_share(Grid(120.0, 0.1, True, 3.0, 0.4, kicks=tuple(kicks)), duration) == share


def gridded(path: str, kicks: int) -> Analysis:
    return Analysis(path, 64.0, Grid(120.0, 0.1, kicks > 0, 3.0, 0.4, kicks=tuple(range(kicks))), SHAPE, -9.0, -0.5)


def test_counts_tracks_without_a_steady_kick_as_beatless(tmp_path: Path) -> None:
    outcomes: dict[str, Analysis | str] = {
        "kicking": gridded("/music/kicking.flac", 4),
        "sparse": gridded("/music/sparse.flac", 3),
        "flat": "ValueError: no beat grid found",
        "unreadable": "OSError: unreadable",
        "changed": gridded("/music/changed.flac", 0),
        "old": gridded("/music/old.flac", 0),
    }
    paths = [f"/music/{name}.flac" for name in [*outcomes, "waiting"]]
    with closing(db.connect(tmp_path / "state.db")) as connection:
        connection.executemany(
            "INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/music', 1, 1.0, 'r')", [(path,) for path in paths]
        )
        for name, outcome in outcomes.items():
            analysis.store(connection, f"/music/{name}.flac", 1.0, outcome)
        connection.execute("UPDATE tracks SET mtime = 9.0 WHERE path = '/music/changed.flac'")
        connection.execute(f"UPDATE mix_analysis SET version = {analysis.GRID_VERSION - 1} WHERE path = '/music/old.flac'")
        assert tools.beatless(connection, paths, analysis.stored_grids(connection, paths)) == {"/music/sparse.flac", "/music/flat.flac"}
