import argparse
import json
import random
from pathlib import Path

from crate import sticks, suggest, tree
from crate.config import Config

CRATES = (
    ("Deep House · House · 120–126", "House", "#55ffff"),
    ("Techno · 124–133", "Techno", "#ffff55"),
    ("Techno · Electro, Acid · 122–135", "Electro, Acid", "#55ff55"),
    ("House · Disco, Nu-Disco · 111–124", "Disco, Nu-Disco", "#ff55ff"),
    ("Abstract, Experimental", "Abstract, Experimental", "#ffffff"),
    ("Breakbeat · Breaks, Electro · 126–135", "Breaks, Electro", "#00aaaa"),
)
MIX = "20261217-1049-house-journey"
SEEDS = ("Solar Vortex", "Thrilla", "Fiber Link", "Giedi Prime", "Hypnotize")
BLOCKS = 540
SUGGESTIONS = 7
CAVEATS = ("unclear", "already full")


def bpm_range(name: str, bpms: list[float]) -> str:
    if "–" in name:
        return name.rsplit("· ", 1)[1]
    ordered = sorted(bpms)
    trim = len(ordered) // 20
    return f"{ordered[trim]:.0f}–{ordered[-trim - 1]:.0f}"


def crates(config: Config, library: suggest.Library) -> list[dict[str, object]]:
    vibes = {playlist["name"]: playlist for playlist in json.loads((config.home / "playlists.json").read_text())["vibes"]}
    tracks = {track.path: track for track in library.tracks}
    total = sum(len(vibes[name]["tracks"]) for name, _, _ in CRATES)
    rand = random.Random(17)

    def crate(name: str, label: str, colour: str) -> dict[str, object]:
        known = [tracks[path] for path in vibes[name]["tracks"] if path in tracks and tracks[path].artist and tracks[path].title]
        share = round(BLOCKS * len(vibes[name]["tracks"]) / total)
        return {
            "name": label,
            "bpm": bpm_range(name, [track.bpm for track in known]),
            "colour": colour,
            "count": len(vibes[name]["tracks"]),
            "tracks": [
                [track.artist, track.title, round(track.bpm, 1), track.key or ""] for track in rand.sample(known, min(share, len(known)))
            ],
        }

    return [crate(*picked) for picked in CRATES]


def reason(reasons: list[str]) -> str:
    return next((text for text in reasons if not any(caveat in text for caveat in CAVEATS)), "")


def mix(config: Config) -> dict[str, object]:
    found = json.loads((config.home / "mixes" / MIX / "mix.json").read_text())
    fields = ("artist", "title", "key", "bpm", "tempo", "enters", "leaves", "phase", "energy")
    return {
        "name": found["name"],
        "seconds": round(found["seconds"]),
        "report": {name: value for name, value in found["report"].items() if isinstance(value, (int, float, str))},
        "tracks": [{name: track[name] for name in fields} for track in found["tracks"]],
        "transitions": [
            {
                "label": transition["label"],
                "origin": transition["origin"],
                "swap": transition["swap"],
                "end": transition["end"],
                "bars": transition["bars"],
                "verdict": transition["check"]["verdict"],
                "reason": reason(transition["reasons"]),
            }
            for transition in found["transitions"]
        ],
    }


def upcoming(library: suggest.Library) -> list[dict[str, object]]:
    tracks = {track.path: track for track in library.tracks}

    def row(found: dict[str, object]) -> list[object]:
        track = tracks[str(found["path"])]
        return [
            found["score"],
            track.artist,
            track.title,
            round(track.bpm, 1),
            track.key or "",
            found["key"],
            found["tempo"],
            found["energy"],
        ]

    def seed(query: str) -> dict[str, object]:
        track = suggest.search(library, query)[0]
        return {
            "artist": track.artist,
            "title": track.title,
            "bpm": round(track.bpm, 1),
            "key": track.key or "",
            "next": [row(found) for found in suggest.suggestions(library, track.path, SUGGESTIONS)],
        }

    return [seed(query) for query in SEEDS]


def library_totals(config: Config, library: suggest.Library) -> dict[str, int]:
    manifests = sorted(config.home.glob("device/*/manifest.json"), key=lambda path: path.stat().st_mtime)
    return {
        "tracks": len(library.tracks),
        "crates": len(json.loads((config.home / "playlists.json").read_text())["vibes"]),
        "stick_tracks": len(json.loads(manifests[-1].read_text())["deliveries"]) if manifests else 0,
        "stick_playlists": sticks.playlists(tree.load(config)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the website's data files from a Crate library")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "site" / "data")
    args = parser.parse_args()
    config = Config.load()
    library = suggest.load(config)
    args.out.mkdir(parents=True, exist_ok=True)
    files = {"crates": crates(config, library), "mix": mix(config), "next": upcoming(library), "library": library_totals(config, library)}
    for name, data in files.items():
        (args.out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
        print(f"Wrote {name}.json")


if __name__ == "__main__":
    main()
