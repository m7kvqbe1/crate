import os
from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import fakes
import numpy as np
import pytest
import synth

from crate import db
from crate.config import Config
from crate.mix import analysis, audio, grid, vocals
from crate.mix.model import SAMPLE_RATE, Analysis, Grid, Section, Structure

MODELS = Config().models_dir
LIBRARY = {"/music/a.flac": 1.0, "/music/b.flac": 2.0, "/music/c.flac": 3.0}


def hand_built(path: str, bars: int = 40) -> Analysis:
    shape = Structure(
        bars=bars,
        intro_end=8,
        arrangement_start=8,
        arrangement_end=32,
        outro_start=32,
        phrase_offset=0,
        sections=(Section(16, 20, "breakdown"),),
        low=tuple(np.linspace(-12.0, 1.0, bars).tolist()),
        mid=(0.0,) * bars,
        high=(-0.5,) * bars,
        loudness=(-9.25,) * bars,
        vocal=tuple(np.linspace(0.0, 1.0, bars).tolist()),
    )
    return Analysis(path, 81.3, Grid(123.4, 0.12, True, 3.2, 0.81), shape, -8.7, -0.3)


class Fake:
    def __init__(self, failing: frozenset[str] = frozenset()) -> None:
        self.calls: list[str] = []
        self.failing = failing

    def __call__(self, path: str) -> Analysis:
        self.calls.append(path)
        if path in self.failing:
            raise ValueError("no beat grid found")
        return hand_built(path)


def library(tmp_path: Path) -> Config:
    config = Config(home=tmp_path, roots=())
    with closing(db.connect(config.database_path)) as connection:
        connection.executemany(
            "INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/music', 1, ?, ?)",
            [(path, mtime, path) for path, mtime in LIBRARY.items()],
        )
        connection.commit()
    return config


def execute(config: Config, sql: str, *parameters: object) -> list[tuple[object, ...]]:
    with closing(db.connect(config.database_path)) as connection:
        rows = [tuple(row) for row in connection.execute(sql, parameters)]
        connection.commit()
    return rows


def silent(mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    return np.zeros(0), np.zeros(0)


def singing(start: float, end: float) -> Callable[[np.ndarray, int], tuple[np.ndarray, np.ndarray]]:
    def voices(mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
        centres = np.arange(len(mono) / rate // vocals.PATCH_STEP) * vocals.PATCH_STEP + vocals.PATCH_LENGTH / 2
        return centres, ((centres >= start) & (centres < end)).astype(float)

    return voices


@pytest.mark.parametrize(
    ("centres", "probabilities", "audible", "expected"),
    [
        ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], [1.0] * 6, [True] * 3, [1.0, 1.0, 1.0]),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0], [0.2, 0.4, 0.9, 0.7, 0.1, 0.3, 1.0], [True] * 3, [0.3, 0.55, 0.5]),
        ([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], [0.2, 0.4, 0.9, 0.7, 0.1, 0.3], [True, False, True], [0.3, 0.0, 0.5]),
        ([0.2, 1.0, 9.0], [1.0, 0.5, 1.0], [True] * 3, [0.5, 0.25, 0.0]),
        ([], [], [True] * 3, [0.0, 0.0, 0.0]),
    ],
)
def test_averages_patch_probabilities_per_bar_and_smooths_over_two_bars(
    centres: list[float], probabilities: list[float], audible: list[bool], expected: list[float]
) -> None:
    grid = Grid(120.0, 0.5, True, 0, 1)
    found = vocals.per_bar(np.array(centres), np.array(probabilities), grid, 3, np.array(audible))
    assert found == pytest.approx(expected)


@pytest.mark.skipif(not (MODELS / f"{vocals.HEAD_NAME}.onnx").exists(), reason="voice model not downloaded")
def test_hears_no_voice_in_an_instrumental_clip() -> None:
    made = synth.track(bpm=124.0, bars=10, intro=2, outro=2, breakdowns=((6, 7),))
    centres, probabilities = vocals.Voices(MODELS)(audio.mono(made.audio), made.rate)
    patches = int((made.audio.shape[1] / made.rate - vocals.PATCH_LENGTH) // vocals.PATCH_STEP) + 1
    assert centres.shape == probabilities.shape == (patches,)
    assert centres[:2] == pytest.approx([vocals.PATCH_LENGTH / 2, vocals.PATCH_LENGTH / 2 + vocals.PATCH_STEP])
    assert probabilities.max() < 0.2


def test_examines_a_track_with_injected_beats_and_voices() -> None:
    made = synth.track(bpm=124.0, bars=40, intro=8, outro=8, breakdowns=((16, 24),))
    grid = Grid(made.bpm, made.bar_zero, True, 0.0, 1.0)
    heard: list[np.ndarray] = []

    def beats(mono: np.ndarray, rate: int) -> Grid:
        heard.append(mono)
        return grid

    found = analysis.examine("/music/synth.wav", made.audio, beats, singing(made.bar_time(26), made.bar_time(30)))
    shape = found.structure
    assert np.allclose(heard[0], made.audio.mean(axis=0))
    assert (found.path, found.duration, found.grid) == ("/music/synth.wav", made.audio.shape[1] / SAMPLE_RATE, grid)
    assert (shape.bars, shape.intro_end, shape.outro_start, shape.sections) == (40, 8, 32, (Section(16, 24, "breakdown"),))
    assert [round(value, 2) for value in shape.vocal[25:32]] == [0.0, 0.5, 1.0, 1.0, 1.0, 0.5, 0.0]
    assert np.array(shape.chroma).shape == (40, 12)
    assert np.array(shape.bass_chroma).shape == (40, 12)
    assert found.lufs == pytest.approx(audio.integrated_lufs(made.audio))
    assert found.peak_db == pytest.approx(20 * np.log10(0.8), abs=0.5)


def test_refuses_a_track_without_a_grid() -> None:
    made = synth.track(bpm=124.0, bars=40, intro=4, outro=4, breakdowns=())
    with pytest.raises(ValueError, match="no beat grid found"):
        analysis.examine("/music/beatless.wav", made.audio, lambda mono, rate: None, silent)


@pytest.mark.parametrize("bars", [4, 12, 24])
def test_examines_a_short_track_so_it_keeps_its_grid(bars: int) -> None:
    made = synth.track(bpm=124.0, bars=bars, intro=1, outro=1, breakdowns=())
    grid = Grid(made.bpm, made.bar_zero, True, 0.0, 1.0)
    found = analysis.examine("/music/interlude.wav", made.audio, lambda mono, rate: grid, silent)
    assert (found.grid, found.structure.bars) == (grid, bars)


def test_caches_analyses_and_round_trips_them_through_json(tmp_path: Path) -> None:
    config = library(tmp_path)
    fake = Fake()
    first = analysis.ensure(config, ["/music/a.flac", "/music/b.flac"], analyse=fake)
    second = analysis.ensure(config, ["/music/b.flac", "/music/a.flac"], analyse=fake)
    assert first == {path: hand_built(path) for path in ("/music/a.flac", "/music/b.flac")}
    assert list(second) == ["/music/b.flac", "/music/a.flac"]
    assert second == first
    assert fake.calls == ["/music/a.flac", "/music/b.flac"]
    with closing(db.connect(config.database_path)) as connection:
        assert analysis.cached(connection, ["/music/a.flac", "/music/c.flac"]) == {"/music/a.flac": hand_built("/music/a.flac")}


@pytest.mark.parametrize(
    "change",
    ["UPDATE tracks SET mtime = 9.0 WHERE path = ?", "UPDATE mix_analysis SET version = 0 WHERE path = ?"],
)
def test_reanalyses_when_the_file_or_the_analysis_version_changes(tmp_path: Path, change: str) -> None:
    config = library(tmp_path)
    fake = Fake()
    analysis.ensure(config, ["/music/a.flac", "/music/b.flac"], analyse=fake)
    execute(config, change, "/music/a.flac")
    assert analysis.ensure(config, ["/music/a.flac", "/music/b.flac"], analyse=fake) == {
        path: hand_built(path) for path in ("/music/a.flac", "/music/b.flac")
    }
    assert fake.calls == ["/music/a.flac", "/music/b.flac", "/music/a.flac"]


def test_stores_failures_and_does_not_retry_them(tmp_path: Path) -> None:
    config = library(tmp_path)
    fake = Fake(failing=frozenset({"/music/b.flac"}))
    assert analysis.ensure(config, ["/music/a.flac", "/music/b.flac"], analyse=fake) == {
        "/music/a.flac": hand_built("/music/a.flac"),
        "/music/b.flac": None,
    }
    assert analysis.ensure(config, ["/music/b.flac"], analyse=fake) == {"/music/b.flac": None}
    assert fake.calls == ["/music/a.flac", "/music/b.flac"]
    assert execute(config, "SELECT mtime, version, data, error FROM mix_analysis WHERE path = ?", "/music/b.flac") == [
        (2.0, analysis.ANALYSIS_VERSION, None, "ValueError: no beat grid found")
    ]


def test_knows_which_tracks_have_no_beat(tmp_path: Path) -> None:
    config = library(tmp_path)
    analysis.ensure(config, list(LIBRARY), analyse=Fake(failing=frozenset({"/music/b.flac", "/music/c.flac"})))
    execute(config, "UPDATE mix_analysis SET error = 'OSError: unreadable' WHERE path = ?", "/music/c.flac")
    with closing(db.connect(config.database_path)) as connection:
        assert analysis.beatless(connection, list(LIBRARY)) == {"/music/b.flac"}
    execute(config, "UPDATE tracks SET mtime = 9.0 WHERE path = ?", "/music/b.flac")
    with closing(db.connect(config.database_path)) as connection:
        assert analysis.beatless(connection, list(LIBRARY)) == frozenset()


def test_reads_stored_grids_with_the_length_they_were_measured_over(tmp_path: Path) -> None:
    config = library(tmp_path)
    analysis.ensure(config, list(LIBRARY), analyse=Fake(failing=frozenset({"/music/c.flac"})))
    execute(config, f"UPDATE mix_analysis SET version = {analysis.GRID_VERSION - 1} WHERE path = ?", "/music/b.flac")
    with closing(db.connect(config.database_path)) as connection:
        stored = analysis.stored_grids(connection, list(LIBRARY))
    assert stored == {"/music/a.flac": (hand_built("/music/a.flac").grid, 81.3)}
    assert {path: grid for path, (grid, _) in stored.items()} == analysis.grids(config, list(LIBRARY))


def test_keeps_a_tracks_last_good_analysis_and_retries_when_reanalysing_it_fails(tmp_path: Path) -> None:
    config = library(tmp_path)
    analysis.ensure(config, ["/music/b.flac"], analyse=Fake())
    execute(config, f"UPDATE mix_analysis SET version = {analysis.GRID_VERSION} WHERE path = ?", "/music/b.flac")
    fake = Fake(failing=frozenset({"/music/b.flac"}))
    assert analysis.ensure(config, ["/music/b.flac"], analyse=fake) == {"/music/b.flac": None}
    assert analysis.ensure(config, ["/music/b.flac"], analyse=fake) == {"/music/b.flac": None}
    assert fake.calls == ["/music/b.flac", "/music/b.flac"]
    assert analysis.grids(config, ["/music/b.flac"]) == {"/music/b.flac": hand_built("/music/b.flac").grid}


def near_steady(path: str) -> Analysis:
    built = hand_built(path)
    return replace(built, grid=Grid(123.4, 0.12, False, 18.0, 0.81, kicks=tuple(range(20))))


def test_reads_a_stored_near_steady_grid_as_steady(tmp_path: Path) -> None:
    config = library(tmp_path)
    analysis.ensure(config, ["/music/a.flac"], analyse=near_steady)
    execute(config, "UPDATE mix_analysis SET data = json_set(data, '$.grid.steady', json('false'))")
    assert analysis.grids(config, ["/music/a.flac"])["/music/a.flac"].steady
    assert analysis.known(config, ["/music/a.flac"])["/music/a.flac"].grid.steady


def test_examining_settles_a_near_steady_grid() -> None:
    made = synth.track(bpm=124.0, bars=40, intro=8, outro=8, breakdowns=())
    loose = Grid(made.bpm, made.bar_zero, False, 18.0, 1.0, kicks=tuple(range(10)))
    found = analysis.examine("/music/synth.wav", made.audio, lambda mono, rate: loose, silent)
    assert found.grid == replace(loose, steady=True)


def test_reports_progress_for_the_tracks_it_analyses(tmp_path: Path) -> None:
    config = library(tmp_path)
    analysis.ensure(config, ["/music/b.flac"], analyse=Fake())
    stages: list[tuple[str, float]] = []
    analysis.ensure(config, list(LIBRARY), lambda stage, share: stages.append((stage, share)), Fake())
    assert stages == [("analysing 1/2", 0.0), ("analysing 2/2", 0.5)]


def test_reports_the_beat_model_download_before_analysing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = library(tmp_path)
    loaded = fakes.beat_model(tmp_path, monkeypatch)
    monkeypatch.setattr(vocals, "Voices", lambda models_dir: None)
    stages: list[tuple[str, float]] = []
    analysis.ensure(config, ["/music/b.flac"], lambda stage, share: stages.append((stage, share)))
    assert stages == [
        ("downloading the beat model (0 of 2 MB)", 0.0),
        ("downloading the beat model (1 of 2 MB)", 0.0),
        ("downloading the beat model (2 of 2 MB)", 0.0),
        ("analysing 1/1", 0.0),
    ]
    assert loaded == [str(config.models_dir / grid.CHECKPOINT)]


def test_analyses_each_requested_path_once(tmp_path: Path) -> None:
    config = library(tmp_path)
    fake = Fake()
    found = analysis.ensure(config, ["/music/a.flac", "/music/a.flac", "/music/c.flac"], analyse=fake)
    assert list(found) == ["/music/a.flac", "/music/c.flac"]
    assert fake.calls == ["/music/a.flac", "/music/c.flac"]


def test_needs_no_models_when_everything_is_cached(tmp_path: Path) -> None:
    config = library(tmp_path)
    analysis.ensure(config, ["/music/a.flac"], analyse=Fake())
    assert analysis.ensure(config, ["/music/a.flac"]) == {"/music/a.flac": hand_built("/music/a.flac")}
    assert not config.models_dir.exists()


def test_keys_files_outside_the_library_by_their_own_mtime(tmp_path: Path) -> None:
    config = library(tmp_path)
    loose = tmp_path / "loose.flac"
    loose.write_bytes(b"")
    fake = Fake()
    analysis.ensure(config, [str(loose)], analyse=fake)
    analysis.ensure(config, [str(loose)], analyse=fake)
    os.utime(loose, (1_000_000.0, 1_000_000.0))
    analysis.ensure(config, [str(loose)], analyse=fake)
    assert fake.calls == [str(loose), str(loose)]
