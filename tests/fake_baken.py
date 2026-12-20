import json
import os
import re
import shutil
import struct
import sys
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

import fake_pdb
from fake_pdb import DeviceAudio, DeviceTrack, Library

from crate.device import reuse, verify

MAX_NAME = 48
FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
TYPES = {".mp3": "MP3", ".wav": "WAV", ".aiff": "AIFF"}
EMPTY = b"PMAI" + struct.pack(">II", 0x1C, 0x1C) + bytes(16)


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


def offered(roots: list[Path]) -> dict[str, Path]:
    dats = [dat for root in roots for dat in sorted(root.glob("*/*/ANLZ0000.DAT"))]
    return {Path(reuse.path_in(dat.read_bytes()) or "").name: dat for dat in dats}


def analyse(device: Path, path: Path, track: ET.Element, found: dict[str, Path], counts: dict[str, int]) -> str:
    usb = f"/{path.relative_to(device)}"
    analysis = f"/PIONEER/USBANLZ/{verify.anlz_folder(usb)}/ANLZ0000.DAT"
    dat = device / analysis.lstrip("/")
    dat.parent.mkdir(parents=True, exist_ok=True)
    source = found.get(Path(urllib.parse.unquote(track.get("Location", ""))).name)
    counts["analysed"] += source is None
    counts["gridless"] += source is None and track.find("TEMPO") is None
    for suffix in (".DAT", ".EXT"):
        data = source.with_suffix(suffix).read_bytes() if source else EMPTY
        dat.with_suffix(suffix).write_bytes(reuse.renamed(data, usb))
    return analysis


def main(args: list[str]) -> int:
    if args == ["--version"]:
        print(os.environ.get("FAKE_BAKEN_VERSION", "baken 4.20.0"))
        return 0
    runs = Path(os.environ["FAKE_RUNS"])
    run = numbered(runs.with_name("dry-runs") if "--dry-run" in args else runs)
    (run / "args").write_text("\n".join(args) + "\n")
    shutil.copyfile(args[1], run / "collection.xml")
    device = Path(args[args.index("--device") + 1])
    if "--dry-run" in args:
        if os.environ.get("FAKE_SLOW_DRY_RUN"):
            time.sleep(30)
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
    counts = {"copied": 0, "kept": 0, "missing": 0, "analysed": 0, "gridless": 0}
    roots = [Path(args[at + 1]) for at, arg in enumerate(args) if arg == "--anlz-dir"]
    found = offered(roots)
    (run / "anlz.json").write_text(json.dumps({name: reuse.path_in(dat.read_bytes()) for name, dat in found.items()}))
    used: set[str] = set()
    tracks = ordered(ET.parse(args[1]).getroot())
    paths = [(track, path) for track in tracks for path in [placed(device, track, used, counts)] if path]
    if os.environ.get("FAKE_FAIL_AFTER", "-1") == run.name:
        sys.stderr.write("\r\x1b[2KError: the stick went away\n")
        return 1
    removed = pruned(device, {path for _, path in paths}) if "--prune" in args and not counts["missing"] else 0
    rows = (
        DeviceTrack(
            number,
            f"t{number}",
            DeviceAudio(f"/{path.relative_to(device)}", TYPES.get(path.suffix, "MP3"), 44100, 16, 1411, 3.0, path.stat().st_size),
            analyze_path=analyse(device, path, track, found, counts),
            content_id=int(track.get("TrackID", "0")),
        )
        for number, (track, path) in enumerate(paths, 1)
    )
    library = Library("2026-12-18", tuple(rows))
    (device / "PIONEER/rekordbox").mkdir(parents=True, exist_ok=True)
    (device / "PIONEER/rekordbox/export.pdb").write_bytes(fake_pdb.export(library))
    sys.stderr.write("\r\x1b[2K⠁ Exporting... [██] 3/3")
    if counts["gridless"]:
        print(f"⚠ {counts['gridless']} of them have no beat grid in the XML (no TEMPO)")
    print("⚠ Skipped Gone: the source file is missing")
    print(f"\n✓ Done! {len(paths)} tracks in the device library.")
    print(f"  • {counts['copied']} audio files copied\n  • {counts['kept']} audio files already on the stick")
    if removed:
        print(f"  • {removed} stale files removed")
    print(f"  • {counts['analysed']} tracks with analysis computed from the audio")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
