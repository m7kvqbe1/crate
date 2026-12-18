import os
import shutil
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

from crate.device import pdb
from crate.device.model import DeviceAudio, DeviceTrack, Library

KEPT_LETTERS = 6
TYPES = {".mp3": "MP3", ".wav": "WAV", ".aiff": "AIFF"}


def numbered(runs: Path) -> Path:
    runs.mkdir(parents=True, exist_ok=True)
    run = runs / str(len(list(runs.iterdir())))
    run.mkdir()
    return run


def free_name(folder: Path, source: Path) -> Path:
    stem = source.stem[:KEPT_LETTERS]
    names = (folder / f"{stem}{suffix}{source.suffix}" for suffix in ("", *(f"-{n}" for n in range(1, 99))))
    return next(path for path in names if not path.exists() or path.stat().st_size == source.stat().st_size)


def placed(device: Path, location: str, counts: dict[str, int]) -> Path | None:
    source = Path(urllib.parse.unquote(location.removeprefix("file://localhost")))
    if source.is_relative_to(device):
        counts["kept"] += source.is_file()
        return source if source.is_file() else None
    if not source.is_file():
        return None
    folder = device / "Contents" / "Artist" / "Album"
    folder.mkdir(parents=True, exist_ok=True)
    target = free_name(folder, source)
    counts["kept" if target.exists() else "copied"] += 1
    shutil.copyfile(source, target)
    return target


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
    counts = {"copied": 0, "kept": 0}
    tracks = [track for track in ET.parse(args[1]).getroot().iter("TRACK") if track.get("Location")]
    paths = [found for track in tracks for found in [placed(device, track.get("Location", ""), counts)] if found]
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
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
