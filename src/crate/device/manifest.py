import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from crate.device.destination import Destination
from crate.mix.model import decode

VERSION = 1
PDB_PATH = "PIONEER/rekordbox/export.pdb"
RECORD_PATH = "PIONEER/.crate/manifest.json"
MAC_RECORD = "manifest.json"


class ManifestError(ValueError):
    pass


@dataclass(frozen=True)
class DeviceAudio:
    path: str
    file_type: Literal["MP3", "WAV", "AIFF"]
    sample_rate: int
    sample_depth: int
    bitrate: int
    duration: float
    size: int
    frames: int | None = None


@dataclass(frozen=True)
class Delivery:
    source: str
    size: int
    mtime: float
    format: str
    audio: DeviceAudio
    anlz: str = ""


@dataclass(frozen=True)
class Manifest:
    deliveries: tuple[Delivery, ...] = ()
    claims: tuple[str, ...] = ()
    files: dict[str, str] = field(default_factory=dict)

    @property
    def audio(self) -> set[str]:
        return {*self.claims, *(delivery.audio.path for delivery in self.deliveries)}


def load(path: Path) -> Manifest:
    if not path.exists():
        return Manifest()
    try:
        data = json.loads(path.read_text())
        found = decode(Manifest, data) if data.get("version") == VERSION else None
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise ManifestError(f"can't read {path}: {error}") from error
    if found is None:
        raise ManifestError(f"{path} was written by another version of Crate")
    return found


def matches(destination: Destination, found: Manifest) -> bool:
    library = destination.root / PDB_PATH
    return library.is_file() and found.files.get(f"/{PDB_PATH}") == hashlib.sha256(library.read_bytes()).hexdigest()


def from_stick(destination: Destination) -> Manifest:
    try:
        found = load(destination.root / RECORD_PATH)
        return found if matches(destination, found) else Manifest()
    except (ManifestError, OSError):
        return Manifest()


def on_mac(destination: Destination) -> Path:
    return destination.workspace / MAC_RECORD


def recorded(destination: Destination) -> Manifest:
    mac = load(on_mac(destination)) if on_mac(destination).exists() else None
    if mac is not None and (not (destination.root / RECORD_PATH).is_file() or matches(destination, mac)):
        return mac
    found = from_stick(destination)
    return mac if mac is not None and not found.files else found
