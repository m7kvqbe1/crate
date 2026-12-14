import json
from pathlib import Path
from typing import TypedDict


class Run(TypedDict):
    id: str
    name: str
    tracks: list[str]


def load(path: Path) -> list[Run]:
    return json.loads(path.read_text()) if path.exists() else []


def save(path: Path, runs: list[Run]) -> int:
    kept: list[Run] = [
        {"id": run["id"], "name": run["name"].strip(), "tracks": list(dict.fromkeys(run["tracks"]))}
        for run in runs
        if run["name"].strip() and run["tracks"]
    ]
    path.write_text(json.dumps(kept, indent=1))
    return len(kept)
