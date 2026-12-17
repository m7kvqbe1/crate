from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import fakes
import pytest

from crate.config import Config
from crate.device import backups, export, manifest, pdb, restore, sync
from crate.device.export import Destination, Options
from crate.device.manifest import Delivery, Manifest
from crate.device.model import Album, DeviceAudio, DeviceTrack, Library, Named
from crate.device.volume import Space

TITLES = ("Eple", "Da Funk", "Shades")


def library(*titles: str) -> bytes:
    tracks = tuple(track(number, title) for number, title in enumerate(titles, 1))
    keys = tuple(Named(number, name) for number, name in enumerate(pdb.KEY_NAMES, 1))
    named = {"artists": (Named(1, "A"),), "albums": (Album(1, "B", 1),), "genres": (Named(1, "House"),)}
    return pdb.export(Library(date="2026-12-17", tracks=tracks, keys=keys, artwork=(Named(pdb.ARTWORK_ID, pdb.ARTWORK_PATH),), **named))


def track(number: int, title: str) -> DeviceTrack:
    return DeviceTrack(number, title, audio(title), artist_id=1, album_id=1, genre_id=1, key_id=1, artwork_id=pdb.ARTWORK_ID)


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
        f"Put one back with crate usb --stage {root} --restore TIME, or leave out TIME for the newest.",
    ]


def test_says_when_a_stick_has_no_backups_yet(config: Config, tmp_path: Path) -> None:
    said = restore.listing(config, tmp_path / "stick", Options(stage=True))
    assert said == f"There are no backups of the library on {tmp_path / 'stick'} yet: Crate Dig takes one each time it replaces the library."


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


LIBRARY = "/PIONEER/rekordbox/export.pdb"
EXTENDED = "/PIONEER/rekordbox/exportExt.pdb"
ONELIBRARY = "/PIONEER/rekordbox/exportLibrary.db"
AUDIO = {f"/Contents/A/B/{title}.mp3": b"audio" for title in TITLES[:2]}


def rekordbox(root: Path) -> dict[str, bytes]:
    return {path: data for path, data in held(root).items() if path.startswith("/PIONEER/rekordbox/")}


def written_since(place: Destination, files: dict[str, bytes]) -> None:
    for path in rekordbox(place.root):
        sync.location(place.root, path).unlink()
    put(place.root, files)
    record = manifest.load(place.manifest_path)
    manifest.save(place.manifest_path, Manifest(claims=record.claims, files={export.PDB_PATH: export.digest(files[LIBRARY])}))


@pytest.fixture
def place(config: Config, tmp_path: Path) -> Destination:
    return staged(config, tmp_path / "stick", {LIBRARY: library(*TITLES), EXTENDED: b"extended", ONELIBRARY: b"old onelibrary", **AUDIO})


def test_restores_the_newest_backup_after_backing_up_the_library_it_replaces(config: Config, place: Destination) -> None:
    older = backed_up(place)
    written_since(place, {LIBRARY: library(*TITLES[:2]), ONELIBRARY: b"new onelibrary"})
    record = manifest.load(place.manifest_path)
    restored = restore.restore(config, place.root, Options(stage=True))
    assert restored.backup.path == older
    assert rekordbox(place.root) == {LIBRARY: library(*TITLES), EXTENDED: b"extended"}
    assert restored.kept is not None
    assert {path.name: path.read_bytes() for path in restored.kept.iterdir() if path.name != "manifest.json"} == {
        "export.pdb": library(*TITLES[:2]),
        "exportLibrary.db": b"new onelibrary",
    }
    assert manifest.load(restored.kept / "manifest.json") == record
    assert manifest.load(place.manifest_path) == Manifest(claims=record.claims, files={LIBRARY: export.digest(library(*TITLES))})
    assert (restored.tracks, restored.missing, restored.onelibrary) == (3, 1, True)
    assert restore.summarise(restored).splitlines() == [
        f"Restored the library on {place.root} from the backup taken {backups.when(restored.backup)}",
        f"Kept the library it replaced on your Mac in {restored.kept}: crate usb --stage {place.root} --restore {restored.kept.name} puts it back",
        f"rekordbox's OneLibrary copy stays on your Mac in {older}, so a OneLibrary player can't read an out-of-date library",
        f"1 of the 3 tracks in the restored library isn't on {place.root} any more, so the deck will list it but can't play it",
    ]


def test_keeps_crates_record_of_what_it_wrote_since_the_backup(config: Config, place: Destination) -> None:
    backed_up(place)
    written_since(place, {LIBRARY: library(*TITLES[:2])})
    since = Delivery("/Music/Shades.mp3", 5, 1.0, "MP3", audio("Shades"), "/PIONEER/USBANLZ/P001/0001/ANLZ0000.DAT")
    record = replace(manifest.load(place.manifest_path), deliveries=(since,))
    manifest.save(place.manifest_path, record)
    restore.restore(config, place.root, Options(stage=True))
    assert manifest.load(place.manifest_path) == replace(record, files={LIBRARY: export.digest(library(*TITLES))})


def test_undoes_a_restore_by_restoring_the_backup_it_took(config: Config, place: Destination) -> None:
    backed_up(place)
    written_since(place, {LIBRARY: library(*TITLES[:2]), ONELIBRARY: b"new onelibrary"})
    restored = restore.restore(config, place.root, Options(stage=True))
    assert restored.kept is not None
    undone = restore.restore(config, place.root, Options(stage=True), restored.kept.name)
    assert rekordbox(place.root) == {LIBRARY: library(*TITLES[:2])}
    assert (undone.tracks, undone.missing) == (2, 0)
    assert (
        restore.summarise(undone).splitlines()[2]
        == f"rekordbox's OneLibrary copy stays on your Mac in {restored.kept}, so a OneLibrary player can't read an out-of-date library"
    )
    assert len(backups.listed(place.backups)) == 3


def test_restores_the_backup_taken_at_the_time_given(config: Config, place: Destination) -> None:
    older = backed_up(place)
    written_since(place, {LIBRARY: library(*TITLES[:1])})
    backed_up(place)
    written_since(place, {LIBRARY: library(*TITLES[:2])})
    restored = restore.restore(config, place.root, Options(stage=True), older.name[:-3])
    assert restored.backup.path == older
    assert rekordbox(place.root) == {LIBRARY: library(*TITLES), EXTENDED: b"extended"}


def test_restores_an_older_copy_of_export_pdb_alone(config: Config, place: Destination) -> None:
    place.backups.mkdir(parents=True)
    (place.backups / "export-20261201-104300-000000.pdb").write_bytes(library(*TITLES[:1]))
    record = manifest.load(place.manifest_path)
    restored = restore.restore(config, place.root, Options(stage=True))
    assert rekordbox(place.root) == {LIBRARY: library(*TITLES[:1])}
    assert manifest.load(place.manifest_path) == Manifest(claims=record.claims, files={LIBRARY: export.digest(library(*TITLES[:1]))})
    assert (restored.tracks, restored.missing, restored.onelibrary) == (1, 0, False)
    assert len(restore.summarise(restored).splitlines()) == 2


def test_keeps_the_backup_it_restores_when_the_new_one_pushes_it_past_ten(config: Config, place: Destination) -> None:
    oldest = backed_up(place)
    sync.location(place.root, ONELIBRARY).unlink()
    for _ in range(backups.KEPT - 1):
        backed_up(place)
    restored = restore.restore(config, place.root, Options(stage=True), oldest.name)
    assert restored.backup.path == oldest
    assert oldest.is_dir()
    assert rekordbox(place.root) == {LIBRARY: library(*TITLES), EXTENDED: b"extended"}


def test_refuses_to_restore_while_a_write_holds_the_stick(config: Config, place: Destination) -> None:
    backed_up(place)
    written_since(place, {LIBRARY: library(*TITLES[:2])})
    before = (held(place.root), sorted(place.backups.iterdir()))
    with export.locked(place.workspace), pytest.raises(export.ExportError, match="another export to this stick is already running"):
        restore.restore(config, place.root, Options(stage=True))
    assert (held(place.root), sorted(place.backups.iterdir())) == before


def test_refuses_to_restore_while_rekordbox_is_running(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "TOMDJ"
    root.mkdir()
    fakes.diskutil(tmp_path, monkeypatch, {**fakes.STICK, "MountPoint": str(root)})
    fakes.pgrep(tmp_path, monkeypatch, True)
    place = staged(config, root, {LIBRARY: library(*TITLES)}, Options())
    backed_up(place)
    with pytest.raises(export.ExportError, match=export.RUNNING):
        restore.restore(config, root, Options())
    assert place.workspace.name == fakes.STICK["VolumeUUID"]
    assert len(backups.listed(place.backups)) == 1


def nothing(monkeypatch: pytest.MonkeyPatch, place: Destination) -> tuple[str, str]:
    for backup in backups.listed(place.backups):
        backups.discard(backup.path)
    return "", f"there are no backups of the library on {place.root} yet"


def no_room(monkeypatch: pytest.MonkeyPatch, place: Destination) -> tuple[str, str]:
    fakes.statvfs(monkeypatch, 0)
    needed = export.size_text(export.backup_bytes(place, manifest.load(place.manifest_path), Space(0, 512)))
    return "", f"backing up the library on {place.root} needs {needed} on your Mac, but it has 0 bytes free"


def not_ours(monkeypatch: pytest.MonkeyPatch, place: Destination) -> tuple[str, str]:
    manifest.save(place.manifest_path, Manifest())
    move = "use another stick, or move its PIONEER folder aside first"
    return "", f"{place.root} already has /PIONEER/rekordbox/export.pdb, which Crate Dig didn't write: {move}"


def unreadable(monkeypatch: pytest.MonkeyPatch, place: Destination) -> tuple[str, str]:
    newest = backups.listed(place.backups)[0]
    (newest.path / "export.pdb").write_bytes(b"not a library")
    return "", f"the backup taken {backups.when(newest)} can't be put back: file length is not a whole number of pages"


def emptied(monkeypatch: pytest.MonkeyPatch, place: Destination) -> tuple[str, str]:
    newest = backups.listed(place.backups)[0]
    (newest.path / "export.pdb").unlink()
    return "", f"the backup taken {backups.when(newest)} can't be put back: it has no export.pdb"


def never_taken(monkeypatch: pytest.MonkeyPatch, place: Destination) -> tuple[str, str]:
    return "2025", f"there's no backup of the library on {place.root} taken at 2025: --backups lists them"


def ambiguous(monkeypatch: pytest.MonkeyPatch, place: Destination) -> tuple[str, str]:
    return "2", f"2 matches 2 backups of the library on {place.root}: give more of the time, as --backups lists it"


@pytest.mark.parametrize(
    "refusal",
    [nothing, no_room, not_ours, unreadable, emptied, never_taken, ambiguous],
    ids=[
        "no backups",
        "no room on the Mac",
        "not Crate's library",
        "unreadable backup",
        "no export.pdb",
        "no backup then",
        "two backups then",
    ],
)
def test_refuses_to_restore_and_leaves_the_stick_alone(
    config: Config,
    place: Destination,
    monkeypatch: pytest.MonkeyPatch,
    refusal: Callable[[pytest.MonkeyPatch, Destination], tuple[str, str]],
) -> None:
    backed_up(place)
    backed_up(place)
    written_since(place, {LIBRARY: library(*TITLES[:2])})
    wanted, said = refusal(monkeypatch, place)
    before = (held(place.root), sorted(place.backups.iterdir()))
    with pytest.raises(export.ExportError) as raised:
        restore.restore(config, place.root, Options(stage=True), wanted)
    assert raised.value.problems == (said,)
    assert (held(place.root), sorted(place.backups.iterdir())) == before


def test_keeps_its_record_on_the_stick_in_step_with_the_restored_library(config: Config, place: Destination) -> None:
    backed_up(place)
    written_since(place, {LIBRARY: library(*TITLES[:2])})
    restored = restore.restore(config, place.root, Options(stage=True))
    record = manifest.load(place.manifest_path)
    assert manifest.load(sync.location(place.root, export.RECORD_PATH)) == record
    assert restored.warnings == ()
    place.manifest_path.unlink()
    assert export.previous(place) == record


def test_says_when_it_cannot_keep_its_record_on_the_stick_after_a_restore(config: Config, place: Destination) -> None:
    backed_up(place)
    written_since(place, {LIBRARY: library(*TITLES[:2])})
    put(place.root, {"/PIONEER/.crate": b"in the way"})
    restored = restore.restore(config, place.root, Options(stage=True))
    assert rekordbox(place.root)[LIBRARY] == library(*TITLES)
    (warning,) = restored.warnings
    assert warning.startswith(f"couldn't keep Crate Dig's record of {place.root} on it (")
    assert restore.summarise(restored).splitlines()[-1] == warning
