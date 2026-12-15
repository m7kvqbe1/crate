from pathlib import Path

import pytest

from crate_sort.device import manifest
from crate_sort.device.manifest import Delivery, Manifest, ManifestError
from crate_sort.device.model import DeviceAudio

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


def test_round_trips_through_json(tmp_path: Path) -> None:
    manifest.save(tmp_path / "device" / "manifest.json", FOUND)
    assert manifest.load(tmp_path / "device" / "manifest.json") == FOUND
    assert [path.name for path in (tmp_path / "device").iterdir()] == ["manifest.json"]


def test_starts_empty_for_a_new_stick(tmp_path: Path) -> None:
    assert manifest.load(tmp_path / "manifest.json") == Manifest()


def test_knows_which_paths_crate_sort_owns() -> None:
    assert FOUND.tracks == {EPLE.source: EPLE, TRACK.source: TRACK}
    assert FOUND.audio == {EPLE.audio.path, TRACK.audio.path, "/Contents/Daft Punk/Homework/TRACK (2).mp3"}
    assert FOUND.owned == {
        "/contents/royksopp/melody a.m/royksopp - eple.aiff",
        "/contents/daft punk/homework/track.mp3",
        "/contents/daft punk/homework/track (2).mp3",
        "/pioneer/rekordbox/export.pdb",
        "/pioneer/usbanlz/p016/0000875e/anlz0000.dat",
    }


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{not json", "can't read"),
        ('{"version": 1, "deliveries": [{"source": "/a.mp3"}]}', "can't read"),
        ("[]", "can't read"),
        ('{"version": 99}', "written by another version of crate-sort"),
    ],
)
def test_refuses_a_manifest_it_cannot_trust(tmp_path: Path, text: str, message: str) -> None:
    (tmp_path / "manifest.json").write_text(text)
    with pytest.raises(ManifestError, match=message):
        manifest.load(tmp_path / "manifest.json")
