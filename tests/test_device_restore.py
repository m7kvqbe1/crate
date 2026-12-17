from pathlib import Path

import fakes
import pytest

from crate.config import Config
from crate.device import backups, export, manifest, pdb, restore, sync
from crate.device.export import Destination, Options
from crate.device.manifest import Manifest
from crate.device.model import DeviceAudio, DeviceTrack, Library

TITLES = ("Eple", "Da Funk", "Shades")


def library(*titles: str) -> bytes:
    tracks = (DeviceTrack(number, title, audio(title)) for number, title in enumerate(titles, 1))
    return pdb.export(Library(date="2026-12-17", tracks=tuple(tracks)))


def audio(title: str) -> DeviceAudio:
    return DeviceAudio(f"/Contents/A/B/{title}.mp3", "MP3", 44100, 16, 320, 300.0, 7)


def put(root: Path, files: dict[str, bytes]) -> None:
    for path, data in files.items():
        sync.location(root, path).parent.mkdir(parents=True, exist_ok=True)
        sync.location(root, path).write_bytes(data)


def held(root: Path) -> dict[str, bytes]:
    return {sync.stick_path(root, path): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Config:
    fakes.diskutil(tmp_path, monkeypatch, None)
    return Config(home=tmp_path / "home", roots=())


def staged(config: Config, root: Path, files: dict[str, bytes], options: Options = Options(stage=True)) -> Destination:
    place = export.destination(config, root, options)
    put(root, files)
    owned = {export.PDB_PATH: export.digest(files[export.PDB_PATH])}
    manifest.save(place.manifest_path, Manifest(claims=tuple(f"/Contents/A/B/{title}.mp3" for title in TITLES), files=owned))
    return place


def backed_up(place: Destination) -> Path:
    files = [sync.location(place.root, path) for path in held(place.root) if path.startswith("/PIONEER/rekordbox/")]
    return backups.take(place.backups, files, manifest.load(place.manifest_path))


def test_lists_a_sticks_backups_newest_first(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    place = staged(config, root, {export.PDB_PATH: library(*TITLES), "/PIONEER/rekordbox/exportLibrary.db": b"rekordbox"})
    first = backed_up(place)
    put(root, {export.PDB_PATH: library(*TITLES[:2])})
    sync.location(root, "/PIONEER/rekordbox/exportLibrary.db").unlink()
    second = backed_up(place)
    found = {backup.path: backup for backup in backups.listed(place.backups)}
    sizes = {path: export.size_text(backups.size(found[path])) for path in (first, second)}
    assert restore.listing(config, root, Options(stage=True)).splitlines() == [
        f"Backups of the library on {root}, newest first, kept in {place.backups}:",
        f"  {second.name}  {backups.when(found[second])}  {sizes[second]:>9}  export.pdb",
        f"  {first.name}  {backups.when(found[first])}  {sizes[first]:>9}  export.pdb, rekordbox's OneLibrary copy",
    ]


def test_says_when_a_stick_has_no_backups_yet(config: Config, tmp_path: Path) -> None:
    said = restore.listing(config, tmp_path / "stick", Options(stage=True))
    assert said == f"There are no backups of the library on {tmp_path / 'stick'} yet: Crate takes one each time it replaces the library."


def stick_with_a_backup(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Destination, Path]:
    root = tmp_path / "TOMDJ"
    root.mkdir()
    fakes.diskutil(tmp_path, monkeypatch, {**fakes.STICK, "MountPoint": str(root)})
    fakes.pgrep(tmp_path, monkeypatch, False)
    place = staged(config, root, {export.PDB_PATH: library(*TITLES)}, Options())
    return place, backed_up(place)


@pytest.mark.parametrize(
    ("info", "said"),
    [
        (None, "{root} is not the root of a mounted volume"),
        (fakes.STICK, "{root} is not the root of a volume: export to {parent} instead"),
    ],
    ids=["not plugged in", "not the root of the stick"],
)
def test_says_why_it_cannot_list_a_sticks_backups(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, info: dict[str, object] | None, said: str
) -> None:
    root = stick_with_a_backup(config, tmp_path, monkeypatch)[0].root
    fakes.diskutil(tmp_path, monkeypatch, info and {**info, "MountPoint": str(tmp_path)})
    with pytest.raises(export.ExportError) as raised:
        restore.listing(config, root, Options())
    assert raised.value.problems == (said.format(root=root, parent=tmp_path),)


def test_lists_a_sticks_backups_while_rekordbox_is_running(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    place, taken = stick_with_a_backup(config, tmp_path, monkeypatch)
    fakes.pgrep(tmp_path, monkeypatch, True)
    said = restore.listing(config, place.root, Options()).splitlines()
    assert said[0] == f"Backups of the library on TOMDJ, newest first, kept in {place.backups}:"
    assert said[1].startswith(f"  {taken.name}  ")

