import json
from dataclasses import dataclass, field
from pathlib import Path

from crate.device import sync
from crate.device.model import DeviceAudio
from crate.mix.model import decode, encode

VERSION = 1


class ManifestError(ValueError):
    pass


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
    def tracks(self) -> dict[str, Delivery]:
        return {delivery.source: delivery for delivery in self.deliveries}

    @property
    def audio(self) -> set[str]:
        return {*self.claims, *(delivery.audio.path for delivery in self.deliveries)}

    @property
    def owned(self) -> set[str]:
        return {path.lower() for path in (*self.audio, *self.files)}


def load(path: Path) -> Manifest:
    if not path.exists():
        return Manifest()
    try:
        data = json.loads(path.read_text())
        found = decode(Manifest, data) if data.get("version") == VERSION else None
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise ManifestError(f"can't read {path}: {error}") from error
    if found is None:
        raise ManifestError(f"{path} was written by another version of Crate Dig")
    return found


def dumped(manifest: Manifest) -> bytes:
    return json.dumps({"version": VERSION, **encode(manifest)}, indent=1).encode()


def save(path: Path, manifest: Manifest) -> None:
    sync.put(path, dumped(manifest))
