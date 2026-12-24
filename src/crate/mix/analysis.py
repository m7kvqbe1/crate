import json
import os
import sqlite3
from collections.abc import Callable, Iterable
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import numpy as np

from crate import db, downloads
from crate.config import Config
from crate.mix import audio, structure, vocals
from crate.mix.model import SAMPLE_RATE, Analysis, Grid, decode, encode

ANALYSIS_VERSION = 7
GRID_VERSION = 3
MIN_BARS = 1
NO_GRID = "no beat grid found"
CHUNK = 500
Analyser = Callable[[str], Analysis]
Beats = Callable[[np.ndarray, int], Grid | None]
Voicing = Callable[[np.ndarray, int], tuple[np.ndarray, np.ndarray]]
Progress = Callable[[str, float], None]


def examine(path: str, stereo: np.ndarray, beats: Beats, voices: Voicing, rate: int = SAMPLE_RATE) -> Analysis:
    mono = audio.mono(stereo)
    duration = stereo.shape[-1] / rate
    found = beats(mono, rate)
    if found is None:
        raise ValueError(NO_GRID)
    grid = found.settled(duration)
    bars = structure.bar_count(duration, grid)
    if bars < MIN_BARS:
        raise ValueError(f"only {bars} bars, need {MIN_BARS}")
    levels = structure.band_levels(stereo, rate, grid, bars)
    centres, probabilities = voices(mono, rate)
    vocal = vocals.per_bar(centres, probabilities, grid, bars, structure.audible(levels["full"]))
    described = structure.describe(levels, structure.loudness_per_bar(stereo, rate, grid, bars), vocal)
    shape = structure.with_chroma(described, stereo, rate, grid)
    return Analysis(path, duration, grid, shape, audio.integrated_lufs(stereo, rate), audio.true_peak_db(stereo))


def analyser(models_dir: Path, progress: Progress) -> Analyser:
    from crate.mix import grid

    tracker = grid.Tracker(models_dir, report=downloads.reporting(progress, "the beat model", 0.0))

    def beats(mono: np.ndarray, rate: int) -> Grid | None:
        return grid.found(mono, rate, tracker)

    voices = vocals.Voices(models_dir)
    return lambda path: examine(path, audio.decode(path), beats, voices)


def chunks(paths: list[str]) -> list[list[str]]:
    return [paths[start : start + CHUNK] for start in range(0, len(paths), CHUNK)]


def placeholders(paths: list[str]) -> str:
    return ", ".join("?" * len(paths))


def file_mtime(path: str) -> float:
    return os.stat(path).st_mtime if os.path.exists(path) else 0.0


def mtimes(connection: sqlite3.Connection, paths: list[str]) -> dict[str, float]:
    known = {
        str(path): float(mtime)
        for chunk in chunks(paths)
        for path, mtime in connection.execute(f"SELECT path, mtime FROM tracks WHERE path IN ({placeholders(chunk)})", chunk)
    }
    return {path: known[path] if path in known else file_mtime(path) for path in paths}


def settled(analysis: Analysis) -> Analysis:
    return replace(analysis, grid=analysis.grid.settled(analysis.duration))


def loaded(data: str | None) -> Analysis | None:
    return settled(decode(Analysis, json.loads(data))) if data is not None else None


def decoded_grid(data: str) -> Grid:
    stored = json.loads(data)
    return decode(Grid, stored["grid"]).settled(stored["duration"])


def rows(connection: sqlite3.Connection, paths: list[str], oldest: int) -> dict[str, str | None]:
    current = mtimes(connection, paths)
    return {
        str(path): data
        for chunk in chunks(paths)
        for path, mtime, version, data in connection.execute(
            f"SELECT path, mtime, version, data FROM mix_analysis WHERE path IN ({placeholders(chunk)})", chunk
        )
        if oldest <= version <= ANALYSIS_VERSION and mtime == current[path]
    }


def beatless(connection: sqlite3.Connection, paths: Iterable[str]) -> frozenset[str]:
    wanted = list(dict.fromkeys(paths))
    current = mtimes(connection, wanted)
    return frozenset(
        str(path)
        for chunk in chunks(wanted)
        for path, mtime, version in connection.execute(
            f"SELECT path, mtime, version FROM mix_analysis WHERE data IS NULL AND error = ? AND path IN ({placeholders(chunk)})",
            [f"ValueError: {NO_GRID}", *chunk],
        )
        if GRID_VERSION <= version <= ANALYSIS_VERSION and mtime == current[path]
    )


def stored_grids(connection: sqlite3.Connection, paths: Iterable[str]) -> dict[str, tuple[Grid, float]]:
    wanted = list(dict.fromkeys(paths))
    current = mtimes(connection, wanted)
    return {
        str(path): (decode(Grid, json.loads(grid)).settled(duration), duration)
        for chunk in chunks(wanted)
        for path, mtime, version, grid, duration in connection.execute(
            "SELECT path, mtime, version, json_extract(data, '$.grid'), json_extract(data, '$.duration')"
            f" FROM mix_analysis WHERE data IS NOT NULL AND path IN ({placeholders(chunk)})",
            chunk,
        )
        if GRID_VERSION <= version <= ANALYSIS_VERSION and mtime == current[path]
    }


def cached(connection: sqlite3.Connection, paths: Iterable[str]) -> dict[str, Analysis | None]:
    wanted = list(dict.fromkeys(paths))
    stored = rows(connection, wanted, ANALYSIS_VERSION)
    return {path: loaded(stored[path]) for path in wanted if path in stored}


def grids(config: Config, paths: Iterable[str]) -> dict[str, Grid]:
    wanted = list(dict.fromkeys(paths))
    with closing(db.connect(config.database_path)) as connection:
        stored = rows(connection, wanted, GRID_VERSION)
    return {path: decoded_grid(data) for path in wanted if (data := stored.get(path)) is not None}


def attempt(analyse: Analyser, path: str) -> Analysis | str:
    try:
        return analyse(path)
    except Exception as error:
        return f"{type(error).__name__}: {error}"


def store(connection: sqlite3.Connection, path: str, mtime: float, outcome: Analysis | str) -> None:
    data, error = (json.dumps(encode(outcome)), None) if isinstance(outcome, Analysis) else (None, outcome)
    connection.execute(
        "INSERT INTO mix_analysis (path, mtime, version, data, error) VALUES (?, ?, ?, ?, ?) ON CONFLICT (path) DO UPDATE SET"
        " mtime = excluded.mtime, version = excluded.version, data = excluded.data, error = excluded.error"
        " WHERE excluded.data IS NOT NULL OR mix_analysis.data IS NULL",
        (path, mtime, ANALYSIS_VERSION, data, error),
    )
    connection.commit()


def quiet(stage: str, share: float) -> None:
    return None


def analyse_all(connection: sqlite3.Connection, paths: list[str], analyse: Analyser, progress: Progress) -> None:
    current = mtimes(connection, paths)
    for index, path in enumerate(paths, 1):
        progress(f"analysing {index}/{len(paths)}", (index - 1) / len(paths))
        store(connection, path, current[path], attempt(analyse, path))


def known(config: Config, paths: Iterable[str]) -> dict[str, Analysis | None]:
    with closing(db.connect(config.database_path)) as connection:
        return cached(connection, paths)


def ensure(
    config: Config,
    paths: Iterable[str],
    progress: Progress | None = None,
    analyse: Analyser | None = None,
) -> dict[str, Analysis | None]:
    wanted = list(dict.fromkeys(paths))
    notify = progress or quiet
    with closing(db.connect(config.database_path)) as connection:
        known = cached(connection, wanted)
        missing = [path for path in wanted if path not in known]
        if missing:
            analyse_all(connection, missing, analyse or analyser(config.models_dir, notify), notify)
        found = known | cached(connection, missing)
    return {path: found.get(path) for path in wanted}
