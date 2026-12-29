import os
import time
from collections.abc import Callable
from pathlib import Path

from crate.mix.model import Analysis, Grid, Structure

SHAPE = Structure(32, 8, 8, 24, 24, 0, (), (0.0,) * 32, (0.0,) * 32, (0.0,) * 32, (-9.0,) * 32, (0.0,) * 32)


def steady(path: str) -> Analysis:
    return Analysis(path, 64.0, Grid(120.0, 0.1, True, 3.0, 0.4), SHAPE, -9.0, -0.5)


def unsteady(path: str) -> Analysis:
    return Analysis(path, 64.0, Grid(120.0, 0.1, False, 30.0, 0.9), SHAPE, -9.0, -0.5)


def broken(path: str) -> Analysis:
    raise ValueError("no beat grid found")


def crashing(path: str) -> Analysis:
    time.sleep(0.5)
    os._exit(1)


def slow(path: str) -> Analysis:
    time.sleep(3)
    return steady(path)


def vanishing(path: str) -> Analysis:
    Path(path).unlink()
    raise FileNotFoundError(path)


KINDS: dict[str, Callable[[str], Analysis]] = {
    "unsteady": unsteady,
    "broken": broken,
    "crash": crashing,
    "slow": slow,
    "vanish": vanishing,
}


def analyse(path: str) -> Analysis:
    return KINDS.get(Path(path).stem.split("-")[0], steady)(path)


def made(models_dir: Path) -> Callable[[str], Analysis]:
    return analyse


def unloadable(models_dir: Path) -> Callable[[str], Analysis]:
    raise RuntimeError("no models")
