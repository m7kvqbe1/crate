import json
from pathlib import Path
from typing import TypedDict

from crate.files import written


class Run(TypedDict):
    id: str
    name: str
    tracks: list[str]


def load(path: Path) -> list[Run]:
    return json.loads(path.read_text()) if path.exists() else []


def tidied(runs: list[Run]) -> list[Run]:
    return [
        {"id": run["id"], "name": run["name"].strip(), "tracks": list(dict.fromkeys(run["tracks"]))}
        for run in runs
        if run["name"].strip() and run["tracks"]
    ]


def save(path: Path, runs: list[Run]) -> int:
    kept = tidied(runs)
    written(path, json.dumps(kept, indent=1))
    return len(kept)


def update(path: Path, changed: list[Run], deleted: list[str]) -> list[Run]:
    known = {run["id"] for run in changed} | set(deleted)
    merged = [*changed, *(run for run in load(path) if run["id"] not in known)]
    save(path, merged)
    return tidied(merged)
