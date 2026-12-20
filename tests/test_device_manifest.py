import hashlib
import json
from pathlib import Path

import pytest

from crate.device import manifest
from crate.device.destination import Destination
from crate.device.manifest import Delivery, DeviceAudio, Manifest, ManifestError
from crate.mix.model import encode

EPLE = Delivery(
    "/Music/Röyksopp - Eple.flac",
    38_000_000,
    1_700_000_000.25,
    "aiff",
    DeviceAudio("/Contents/Royksopp/Melody A.M/Royksopp - Eple.aiff", "AIFF", 44100, 16, 1411, 220.0, 38_874_054),
    "5f0c1d2e3a4b",
)
TRACK = Delivery(
    "/Music/a/Track.mp3",
    9_000_000,
    1_600_000_000.0,
    "",
    DeviceAudio("/Contents/Daft Punk/Homework/Track.mp3", "MP3", 44100, 16, 320, 225.0, 9_000_000, 8613),
)
FOUND = Manifest(
    deliveries=(EPLE, TRACK),
    claims=("/Contents/Daft Punk/Homework/TRACK (2).mp3",),
    files={"/PIONEER/rekordbox/export.pdb": "ab12", "/PIONEER/USBANLZ/P016/0000875E/ANLZ0000.DAT": ""},
)


def saved(path: Path, found: Manifest) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": 1, **encode(found)}))


def test_reads_what_an_earlier_crate_wrote(tmp_path: Path) -> None:
    saved(tmp_path / "manifest.json", FOUND)
    assert manifest.load(tmp_path / "manifest.json") == FOUND


def test_starts_empty_for_a_new_stick(tmp_path: Path) -> None:
    assert manifest.load(tmp_path / "manifest.json") == Manifest()


def test_knows_which_audio_crate_put_on_the_stick() -> None:
    assert FOUND.audio == {EPLE.audio.path, TRACK.audio.path, "/Contents/Daft Punk/Homework/TRACK (2).mp3"}


def stick(tmp_path: Path, library: bytes) -> Destination:
    place = Destination(tmp_path / "stick", tmp_path / "workspace", "TOMDJ")
    (place.root / manifest.PDB_PATH).parent.mkdir(parents=True)
    (place.root / manifest.PDB_PATH).write_bytes(library)
    return place


def signed(found: Manifest, library: bytes) -> Manifest:
    return Manifest(found.deliveries, found.claims, {f"/{manifest.PDB_PATH}": hashlib.sha256(library).hexdigest()})


MAC = Manifest(deliveries=(TRACK,))
STICK = Manifest(deliveries=(EPLE,))


@pytest.mark.parametrize(
    ("on_mac", "on_stick", "expected"),
    [
        (None, None, Manifest()),
        (MAC, None, MAC),
        (None, signed(STICK, b"library"), signed(STICK, b"library")),
        (None, signed(STICK, b"another library"), Manifest()),
        (signed(MAC, b"library"), signed(STICK, b"library"), signed(MAC, b"library")),
        (signed(MAC, b"older library"), signed(STICK, b"library"), signed(STICK, b"library")),
        (MAC, signed(STICK, b"another library"), MAC),
    ],
    ids=["neither", "the mac's alone", "the stick's", "a stick record of another library", "both", "an older mac record", "no match"],
)
def test_trusts_the_record_that_matches_the_library_on_the_stick(
    tmp_path: Path, on_mac: Manifest | None, on_stick: Manifest | None, expected: Manifest
) -> None:
    place = stick(tmp_path, b"library")
    for path, found in ((manifest.on_mac(place), on_mac), (place.root / manifest.RECORD_PATH, on_stick)):
        if found is not None:
            saved(path, found)
    assert manifest.recorded(place) == expected


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{not json", "can't read"),
        ('{"version": 1, "deliveries": [{"source": "/a.mp3"}]}', "can't read"),
        ("[]", "can't read"),
        ('{"version": 99}', "written by another version of Crate"),
    ],
)
def test_refuses_a_manifest_it_cannot_trust(tmp_path: Path, text: str, message: str) -> None:
    (tmp_path / "manifest.json").write_text(text)
    with pytest.raises(ManifestError, match=message):
        manifest.load(tmp_path / "manifest.json")
