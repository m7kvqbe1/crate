from pathlib import Path

import fakes
import pytest

from crate.config import Config
from crate.device import destination


def plugged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "TOMDJ"
    root.mkdir(exist_ok=True)
    fakes.diskutil(tmp_path, monkeypatch, {**fakes.STICK, "MountPoint": str(root)})
    fakes.pgrep(tmp_path, monkeypatch, False)
    return root


@pytest.mark.parametrize(
    ("gone", "total", "refused"),
    [
        (0, 0, False),
        (0, 7, False),
        (1, 7, False),
        (5, 7, False),
        (6, 7, True),
        (7, 7, True),
        (1, 1, True),
        (450, 4500, False),
        (451, 4500, True),
    ],
)
def test_refuses_to_remove_every_track_or_more_than_a_tenth(gone: int, total: int, refused: bool) -> None:
    assert destination.too_many(gone, total) == refused


def test_counts_bytes_the_way_finder_does() -> None:
    counts = (0, 999, 1000, 1_500_000, 206_000_000_000)
    assert [destination.size_text(count) for count in counts] == ["0 bytes", "999 bytes", "1.0 KB", "1.5 MB", "206.0 GB"]


def test_refuses_a_path_that_is_not_a_mounted_volume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fakes.diskutil(tmp_path, monkeypatch, None)
    fakes.pgrep(tmp_path, monkeypatch, False)
    found = destination.destination(Config(home=tmp_path / "home", roots=()), tmp_path / "nowhere", False, None)
    assert any("is not the root of a mounted volume" in refusal for refusal in found.refusals)


@pytest.mark.parametrize(
    ("chosen", "refusals"),
    [
        (None, ()),
        (str(fakes.STICK["VolumeUUID"]), ()),
        ("0B5E-0000", ("the TOMDJ plugged in now isn't the stick you picked: look again and pick it",)),
    ],
)
def test_refuses_a_stick_other_than_the_one_picked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, chosen: str | None, refusals: tuple[str, ...]
) -> None:
    root = plugged(tmp_path, monkeypatch)
    assert destination.destination(Config(home=tmp_path / "home", roots=()), root, False, chosen).refusals == refusals


def test_refuses_to_stage_into_the_root_of_a_stick(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = plugged(tmp_path, monkeypatch)
    found = destination.destination(Config(home=tmp_path / "home", roots=()), root, True, None)
    assert found.refusals == (f"{root} is the root of TOMDJ: export to it with crate usb {root}",)
