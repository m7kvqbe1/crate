from pathlib import Path
from typing import TypedDict

from crate.files import load_json, save_json


class Run(TypedDict):
    id: str
    name: str
    tracks: list[str]


def load(path: Path, backups: Path) -> list[Run]:
    return load_json(path, backups, [])


def tidied(runs: list[Run]) -> list[Run]:
    return [
        {"id": run["id"], "name": run["name"].strip(), "tracks": list(dict.fromkeys(run["tracks"]))}
        for run in runs
        if run["name"].strip() and run["tracks"]
    ]


def save(path: Path, backups: Path, runs: list[Run]) -> int:
    kept = tidied(runs)
    save_json(path, backups, kept)
    return len(kept)


def update(path: Path, backups: Path, changed: list[Run], deleted: list[str]) -> list[Run]:
    known = {run["id"] for run in changed} | set(deleted)
    merged = [*changed, *(run for run in load(path, backups) if run["id"] not in known)]
    save(path, backups, merged)
    return tidied(merged)
