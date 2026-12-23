import hashlib
import sqlite3
import time
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from crate import db
from crate.config import Config
from crate.files import staged
from crate.mix import analysis, audio
from crate.mix.model import BEATS_PER_BAR, SAMPLE_RATE, Grid, Json, encode

TEMPOS = (0.5, 1.0, 2.0)
MAX_SHIFT = 16
MAX_NUDGE = 0.25
CLICK_SECONDS = 0.03
CLICK_HZ = 1000.0
ACCENT_HZ = 2000.0
CLICK_LEVEL = 0.5
KEPT_CLICKS = 4
CHUNK_SECONDS = 30


@dataclass(frozen=True)
class Fix:
    shift: int = 0
    nudge: float = 0.0
    tempo: float = 1.0
    deck: bool | None = None


def fixed(grid: Grid, fix: Fix) -> Grid | None:
    if fix.deck is False or not (grid.gridded or fix.deck):
        return None
    if fix == Fix():
        return grid
    lined = grid.anchors or (() if grid.steady else ((0.0, grid.bar_zero), (1.0, grid.bar_zero + grid.period)))
    scaled = replace(grid, bpm=grid.bpm * fix.tempo, kicks=grid.kicks if fix.tempo == 1.0 else ())
    return replace(
        scaled,
        bar_zero=scaled.bar_zero + fix.shift * scaled.period + fix.nudge,
        anchors=tuple((number * fix.tempo - fix.shift, seconds + fix.nudge) for number, seconds in lined),
        warp=tuple((centre + fix.nudge, shift) for centre, shift in grid.warp),
    )


def problems(payload: Json) -> list[str]:
    if not isinstance(payload, dict) or not isinstance(payload.get("path"), str):
        return ["say which track"]
    shift, nudge, tempo, deck = (payload.get(name) for name in ("shift", "nudge", "tempo", "deck"))
    checks = {
        f"shift must be a whole number of beats from -{MAX_SHIFT} to {MAX_SHIFT}": isinstance(shift, int)
        and not isinstance(shift, bool)
        and abs(shift) <= MAX_SHIFT,
        f"nudge must be from -{MAX_NUDGE} to {MAX_NUDGE} seconds": isinstance(nudge, (int, float))
        and not isinstance(nudge, bool)
        and abs(nudge) <= MAX_NUDGE,
        "tempo must be 0.5, 1 or 2": tempo in TEMPOS and not isinstance(tempo, bool),
        "deck must be true, false or null": deck is None or isinstance(deck, bool),
    }
    return [problem for problem, ok in checks.items() if not ok]


def of(payload: Json) -> Fix:
    assert isinstance(payload, dict)
    return Fix(int(payload["shift"]), float(payload["nudge"]), float(payload["tempo"]), payload["deck"])


def load(connection: sqlite3.Connection, paths: Iterable[str]) -> dict[str, Fix]:
    wanted = list(dict.fromkeys(paths))
    return {
        str(row["path"]): Fix(row["shift"], row["nudge"], row["tempo"], None if row["deck"] is None else bool(row["deck"]))
        for chunk in analysis.chunks(wanted)
        for row in connection.execute(
            f"SELECT path, shift, nudge, tempo, deck FROM grid_fixes WHERE path IN ({analysis.placeholders(chunk)})", chunk
        )
    }


def save(config: Config, path: str, fix: Fix) -> None:
    with closing(db.connect(config.database_path)) as connection:
        if fix == Fix():
            connection.execute("DELETE FROM grid_fixes WHERE path = ?", (path,))
        else:
            connection.execute(
                "INSERT INTO grid_fixes (path, shift, nudge, tempo, deck, changed) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (path) DO UPDATE SET"
                " shift = excluded.shift, nudge = excluded.nudge, tempo = excluded.tempo, deck = excluded.deck, changed = excluded.changed",
                (path, fix.shift, fix.nudge, fix.tempo, fix.deck, time.time()),
            )
        connection.commit()


def deck_grids(config: Config, paths: Iterable[str]) -> dict[str, Grid]:
    wanted = list(dict.fromkeys(paths))
    with closing(db.connect(config.database_path)) as connection:
        chosen = load(connection, wanted)
    found = {path: fixed(grid, chosen.get(path, Fix())) for path, grid in analysis.grids(config, wanted).items()}
    return {path: grid for path, grid in found.items() if grid is not None}


def state(config: Config, path: str) -> Json:
    stored = analysis.grids(config, [path]).get(path)
    with closing(db.connect(config.database_path)) as connection:
        fix = load(connection, [path]).get(path, Fix())
    shown = fixed(stored, fix) if stored else None
    return {
        "path": path,
        "analysed": stored is not None,
        "gridded": shown is not None,
        "found": bool(stored and stored.gridded),
        "bpm": round((shown or stored).bpm, 2) if stored else None,
        "fix": encode(fix),
    }


def clicks(grid: Grid, samples: int, rate: int = SAMPLE_RATE) -> np.ndarray:
    duration = samples / rate
    beats = np.arange(int(np.ceil(grid.beat(0.0))), int(np.floor(grid.beat(duration))) + 1)
    times = grid.times(beats)
    length = int(CLICK_SECONDS * rate)
    t = np.arange(length) / rate
    fade = np.exp(-t / (CLICK_SECONDS / 4))
    sounds = {True: np.sin(2 * np.pi * ACCENT_HZ * t) * fade, False: np.sin(2 * np.pi * CLICK_HZ * t) * fade}
    starts = np.rint(times * rate).astype(int)
    inside = (starts >= 0) & (starts < samples)
    accented = (beats % BEATS_PER_BAR == 0)[inside]
    shapes = np.where(accented[:, None], sounds[True][None, :], sounds[False][None, :])
    track = np.zeros(samples + length)
    np.add.at(track, starts[inside][:, None] + np.arange(length)[None, :], shapes)
    return CLICK_LEVEL * track[:samples]


def click_track(config: Config, path: str) -> Path | None:
    stored = analysis.grids(config, [path]).get(path)
    if stored is None:
        return None
    with closing(db.connect(config.database_path)) as connection:
        fix = load(connection, [path]).get(path, Fix())
    shown = fixed(stored, replace(fix, deck=True))
    assert shown is not None
    folder = config.snippets_dir / "clicks"
    folder.mkdir(parents=True, exist_ok=True)
    stat = Path(path).stat()
    key = hashlib.sha1(f"{path}:{stat.st_mtime}:{encode(shown)}".encode()).hexdigest()
    target = folder / f"{key}.mp3"
    if not target.exists():
        stereo = audio.decode(path)
        mixed = stereo * (1 - CLICK_LEVEL / 2) + clicks(shown, stereo.shape[-1])[None, :]
        step = CHUNK_SECONDS * SAMPLE_RATE
        with staged(target, ".mp3") as temp:
            audio.write_mp3(temp, (mixed[:, start : start + step] for start in range(0, mixed.shape[-1], step)))
        for old in sorted(folder.glob("*.mp3"), key=lambda found: found.stat().st_mtime, reverse=True)[KEPT_CLICKS:]:
            old.unlink(missing_ok=True)
    return target
