from contextlib import closing
from dataclasses import replace
from pathlib import Path

import fake_grids
import numpy as np
import pytest
from scipy.io import wavfile

from crate import db, fixes
from crate.config import Config
from crate.fixes import Fix
from crate.mix import analysis, audio
from crate.mix.model import SAMPLE_RATE, Grid

STRAIGHT = Grid(120.0, 0.25, True, 4.0, 0.9)
LOOSE = Grid(120.0, 0.25, False, 30.0, 0.9)
FOLLOWED = Grid(120.0, 0.25, False, 30.0, 0.9, anchors=((0.0, 0.25), (16.0, 8.4), (32.0, 16.3)))
BEATS = np.arange(0.0, 32.0)


@pytest.mark.parametrize("grid", [STRAIGHT, FOLLOWED], ids=["straight", "followed"])
def test_moving_bar_one_renumbers_the_beats(grid: Grid) -> None:
    moved = fixes.fixed(grid, Fix(shift=1))
    assert moved is not None
    assert np.allclose(moved.times(BEATS), grid.times(BEATS + 1))


@pytest.mark.parametrize("grid", [STRAIGHT, FOLLOWED], ids=["straight", "followed"])
def test_nudging_moves_every_beat(grid: Grid) -> None:
    nudged = fixes.fixed(grid, Fix(nudge=-0.01))
    assert nudged is not None
    assert np.allclose(nudged.times(BEATS), grid.times(BEATS) - 0.01)


@pytest.mark.parametrize("grid", [STRAIGHT, FOLLOWED], ids=["straight", "followed"])
def test_doubling_puts_a_beat_between_every_two(grid: Grid) -> None:
    doubled = fixes.fixed(grid, Fix(tempo=2.0))
    assert doubled is not None
    assert np.allclose(doubled.times(2 * BEATS), grid.times(BEATS))
    assert doubled.bpm == 240.0


@pytest.mark.parametrize(
    ("grid", "fix", "gridded"),
    [
        (STRAIGHT, Fix(), True),
        (STRAIGHT, Fix(deck=False), False),
        (LOOSE, Fix(), False),
        (LOOSE, Fix(deck=True), True),
        (FOLLOWED, Fix(deck=False), False),
    ],
)
def test_a_fix_can_take_a_grid_off_the_deck_or_put_one_on(grid: Grid, fix: Fix, gridded: bool) -> None:
    shown = fixes.fixed(grid, fix)
    assert (shown is not None and shown.gridded) is gridded


def test_a_grid_put_on_the_deck_keeps_its_straight_beats() -> None:
    shown = fixes.fixed(LOOSE, Fix(deck=True))
    assert shown is not None
    assert np.allclose(shown.times(BEATS), LOOSE.times(BEATS))


def test_no_fix_leaves_the_grid_alone() -> None:
    assert fixes.fixed(STRAIGHT, Fix()) is STRAIGHT


@pytest.mark.parametrize(
    ("payload", "problems"),
    [
        ({"path": "/m/a.flac", "shift": 1, "nudge": 0.005, "tempo": 2, "deck": None}, []),
        ({"shift": 0, "nudge": 0, "tempo": 1, "deck": None}, ["say which track"]),
        (
            {"path": "/m/a.flac", "shift": 1.5, "nudge": 1, "tempo": 3, "deck": "yes"},
            [
                "shift must be a whole number of beats from -16 to 16",
                "nudge must be from -0.25 to 0.25 seconds",
                "tempo must be 0.5, 1 or 2",
                "deck must be true, false or null",
            ],
        ),
    ],
)
def test_checks_a_fix_before_saving_it(payload: dict[str, object], problems: list[str]) -> None:
    assert fixes.problems(payload) == problems


def library(tmp_path: Path, grids: dict[str, Grid]) -> Config:
    config = Config(home=tmp_path, roots=())
    with closing(db.connect(config.database_path)) as connection:
        for path, grid in grids.items():
            connection.execute("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/m', 1, 0, 'r')", (path,))
            analysis.store(connection, path, 0.0, replace(fake_grids.steady(path), grid=grid))
    return config


def test_remembers_fixes_and_forgets_one_put_back_to_normal(tmp_path: Path) -> None:
    config = library(tmp_path, {"/m/a.flac": STRAIGHT})
    fixes.save(config, "/m/a.flac", Fix(shift=-1, nudge=0.004, tempo=0.5, deck=True))
    with closing(db.connect(config.database_path)) as connection:
        assert fixes.load(connection, ["/m/a.flac"]) == {"/m/a.flac": Fix(-1, 0.004, 0.5, True)}
    fixes.save(config, "/m/a.flac", Fix())
    with closing(db.connect(config.database_path)) as connection:
        assert fixes.load(connection, ["/m/a.flac"]) == {}


def test_the_deck_gets_each_grid_with_its_fix(tmp_path: Path) -> None:
    config = library(tmp_path, {"/m/a.flac": STRAIGHT, "/m/b.flac": LOOSE, "/m/c.flac": STRAIGHT, "/m/d.flac": LOOSE})
    fixes.save(config, "/m/a.flac", Fix(shift=1))
    fixes.save(config, "/m/b.flac", Fix(deck=True))
    fixes.save(config, "/m/c.flac", Fix(deck=False))
    found = fixes.deck_grids(config, ["/m/a.flac", "/m/b.flac", "/m/c.flac", "/m/d.flac"])
    assert sorted(found) == ["/m/a.flac", "/m/b.flac"]
    assert found["/m/a.flac"].bar_zero == pytest.approx(STRAIGHT.bar_zero + STRAIGHT.period)


def test_describes_a_tracks_grid_and_its_fix(tmp_path: Path) -> None:
    config = library(tmp_path, {"/m/b.flac": LOOSE})
    fixes.save(config, "/m/b.flac", Fix(tempo=2.0, deck=True))
    assert fixes.state(config, "/m/b.flac") == {
        "path": "/m/b.flac",
        "analysed": True,
        "gridded": True,
        "found": False,
        "bpm": 240.0,
        "fix": {"shift": 0, "nudge": 0.0, "tempo": 2.0, "deck": True},
    }


def test_clicks_on_every_beat_and_marks_bar_one() -> None:
    track = fixes.clicks(STRAIGHT, 4 * SAMPLE_RATE)
    length = int(fixes.CLICK_SECONDS * SAMPLE_RATE)
    starts = np.rint(STRAIGHT.times(np.arange(8)) * SAMPLE_RATE).astype(int)
    windows = [track[start : start + length] for start in starts]
    clicked = np.zeros(len(track), dtype=bool)
    for start in starts:
        clicked[start : start + length] = True
    assert all(np.abs(window).max() > 0.1 for window in windows)
    assert not np.any(track[~clicked])
    crossings = [int(np.sum(np.diff(np.sign(window)) != 0)) for window in windows[:2]]
    assert crossings[0] > crossings[1]


def test_renders_the_track_with_its_clicks(tmp_path: Path) -> None:
    source = tmp_path / "tune.wav"
    wavfile.write(source, SAMPLE_RATE, (0.3 * np.sin(np.arange(6 * SAMPLE_RATE) * 2 * np.pi * 110 / SAMPLE_RATE)).astype(np.float32))
    config = library(tmp_path, {str(source): STRAIGHT})
    rendered = fixes.click_track(config, str(source))
    assert rendered is not None and rendered.suffix == ".mp3"
    assert audio.decode(str(rendered)).shape[-1] == pytest.approx(6 * SAMPLE_RATE, abs=SAMPLE_RATE // 10)
    assert fixes.click_track(config, str(source)) == rendered
    assert fixes.click_track(config, "/m/unknown.flac") is None
