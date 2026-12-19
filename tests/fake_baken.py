import os
import re
import shutil
import sys
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

from crate.device import pdb
from crate.device.model import DeviceAudio, DeviceTrack, Library

MAX_NAME = 48
FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
TYPES = {".mp3": "MP3", ".wav": "WAV", ".aiff": "AIFF"}


def numbered(runs: Path) -> Path:
    runs.mkdir(parents=True, exist_ok=True)
    run = runs / str(len(list(runs.iterdir())))
    run.mkdir()
    return run


def directory(name: str, fallback: str) -> str:
    safe = FORBIDDEN.sub("_", unicodedata.normalize("NFC", name).strip())
    if not safe:
        return fallback
    cut = safe[:MAX_NAME].rstrip()
    kept = cut.rstrip(".")
    return kept + "_" * (len(cut) - len(kept))


def file_name(name: str, suffix: str) -> str:
    found = unicodedata.normalize("NFC", name)
    dot = found.rfind(".")
    stem, ext = (found[:dot], found[dot:]) if dot > 0 else (found, "")
    safe = FORBIDDEN.sub("_", ext)
    return FORBIDDEN.sub("_", stem if stem.strip() else "track")[: MAX_NAME - len(safe) - len(suffix)] + suffix + safe


def stick_path(track: ET.Element, name: str, suffix: str) -> str:
    folders = (directory(track.get("Artist", ""), "UnknownArtist"), directory(track.get("Album", ""), "UnknownAlbum"))
    return "/".join(("Contents", *folders, file_name(name, suffix)))


def assign(track: ET.Element, name: str, used: set[str]) -> str:
    candidates = (stick_path(track, name, suffix) for suffix in ("", *(f"-{n}" for n in range(1, 999))))
    chosen = next(path for path in candidates if path.lower() not in used)
    used.add(chosen.lower())
    return chosen


def ordered(root: ET.Element) -> list[ET.Element]:
    tracks = {track.get("TrackID"): track for track in root.iter("TRACK") if track.get("Location")}
    keys = (entry.get("Key") for node in root.iter("NODE") if node.get("Type") == "1" for entry in node.iter("TRACK"))
    return [tracks[key] for key in dict.fromkeys(keys) if key in tracks]


def source_of(track: ET.Element) -> Path:
    return Path(urllib.parse.unquote(track.get("Location", "").removeprefix("file://localhost")))


def same(source: Path, target: Path) -> bool:
    return target.is_file() and (source == target or source.read_bytes() == target.read_bytes())


def placed(device: Path, track: ET.Element, used: set[str], counts: dict[str, int]) -> Path | None:
    source = source_of(track)
    target = device / assign(track, source.name, used)
    if not source.is_file():
        offline = target.is_file() and target.stat().st_size == int(track.get("Size", "0"))
        counts["missing"] += not offline
        counts["kept"] += offline
        return target if offline else None
    if same(source, target):
        counts["kept"] += 1
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    counts["copied"] += 1
    return target


def pruned(device: Path, wanted: set[Path]) -> int:
    stale = [path for path in (device / "Contents").rglob("*") if path.is_file() and not path.name.startswith("._") and path not in wanted]
    for path in stale:
        path.unlink()
    return len(stale)


def main(args: list[str]) -> int:
    run = numbered(Path(os.environ["FAKE_RUNS"]))
    (run / "args").write_text("\n".join(args) + "\n")
    shutil.copyfile(args[1], run / "collection.xml")
    device = Path(args[args.index("--device") + 1])
    if "--dry-run" in args:
        print("▸ Tracks: 3 (no rekordbox analysis directory)")
        print(f"▸ Space: up to {os.environ.get('FAKE_NEEDED', '1.5 MB')} to write, 2.0 GB free")
        print("⚠ 3 of them have no beat grid in the XML (no TEMPO)")
        return 0
    sys.stderr.write("\r\x1b[2K⠁ Exporting... [█░] 1/3")
    sys.stderr.flush()
    if os.environ.get("FAKE_SLOW"):
        time.sleep(30)
    if os.environ.get("FAKE_FAIL_AT", "-1") == run.name:
        sys.stderr.write("\r\x1b[2KError: the stick went away\n")
        return 1
    counts = {"copied": 0, "kept": 0, "missing": 0}
    used: set[str] = set()
    paths = [found for track in ordered(ET.parse(args[1]).getroot()) for found in [placed(device, track, used, counts)] if found]
    if os.environ.get("FAKE_FAIL_AFTER", "-1") == run.name:
        sys.stderr.write("\r\x1b[2KError: the stick went away\n")
        return 1
    removed = pruned(device, set(paths)) if "--prune" in args and not counts["missing"] else 0
    audio = [
        DeviceAudio(f"/{path.relative_to(device)}", TYPES.get(path.suffix, "MP3"), 44100, 16, 1411, 3.0, path.stat().st_size)
        for path in paths
    ]
    library = Library("2026-12-18", tuple(DeviceTrack(number, f"t{number}", found) for number, found in enumerate(audio, 1)))
    (device / "PIONEER/rekordbox").mkdir(parents=True, exist_ok=True)
    (device / "PIONEER/rekordbox/export.pdb").write_bytes(pdb.export(library))
    sys.stderr.write("\r\x1b[2K⠁ Exporting... [██] 3/3")
    print("⚠ Skipped Gone: the source file is missing")
    print(f"\n✓ Done! {len(paths)} tracks in the device library.")
    print(f"  • {counts['copied']} audio files copied\n  • {counts['kept']} audio files already on the stick")
    if removed:
        print(f"  • {removed} stale files removed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
