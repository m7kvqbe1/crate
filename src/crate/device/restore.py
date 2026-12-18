from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from crate.config import Config
from crate.device import backups, usb, verify, volume
from crate.device.backups import Backup
from crate.device.usb import Destination, ExportError, Options
from crate.files import staged


@dataclass(frozen=True)
class Restored:
    destination: Destination
    backup: Backup
    kept: Path | None
    tracks: int
    missing: int
    onelibrary: bool
    warnings: tuple[str, ...] = ()


def command(place: Destination) -> str:
    return f"crate usb {place.root}" if place.stick else f"crate usb --stage {place.root}"


def row(backup: Backup) -> str:
    size = usb.size_text(backups.size(backup))
    return f"  {backup.taken}  {backups.when(backup)}  {size:>9}  {', '.join(backups.holds(backup))}"


def listing(config: Config, target: Path, options: Options) -> str:
    place = usb.destination(config, target, options)
    refusals = [refusal for refusal in place.refusals if refusal != usb.RUNNING]
    if refusals:
        raise ExportError(refusals)
    found = backups.listed(place.backups)
    if not found:
        return f"There are no backups of the library on {place.label} yet: Crate takes one each time it replaces the library."
    return "\n".join(
        [
            f"Backups of the library on {place.label}, newest first, kept in {place.backups}:",
            *map(row, found),
            f"Put one back with {command(place)} --restore TIME, or leave out TIME for the newest.",
        ]
    )


def chosen(found: Sequence[Backup], wanted: str, label: str) -> Backup:
    matching = [backup for backup in found if backup.taken.startswith(wanted)]
    if not found:
        raise ExportError([f"there are no backups of the library on {label} yet"])
    if not matching:
        raise ExportError([f"there's no backup of the library on {label} taken at {wanted}: --backups lists them"])
    if wanted and len(matching) > 1:
        raise ExportError(
            [f"{wanted} matches {len(matching)} backups of the library on {label}: give more of the time, as --backups lists it"]
        )
    return matching[0]


def unreadable(backup: Backup, data: bytes) -> list[str]:
    found = verify.problems(data, strict=False) if data else ["it has no export.pdb"]
    return [f"the backup taken {backups.when(backup)} can't be put back: {found[0]}"] if found else []


def put(target: Path, data: bytes) -> None:
    with staged(target, target.suffix) as temporary:
        temporary.write_bytes(data)


def put_back(place: Destination, files: dict[str, Path], data: bytes) -> None:
    library = place.root / usb.PDB_PATH
    for name in usb.REKORDBOX_COPY:
        (place.root / name).unlink(missing_ok=True)
    put(library, data)
    for name in (name for name in backups.EXTENDED if name in files):
        put(library.with_name(name), files[name].read_bytes())


def missing(place: Destination, data: bytes) -> tuple[int, int]:
    rows = verify.tracks(data)
    return len(rows), sum(not (place.root / row.file_path.lstrip("/")).is_file() for row in rows)


def restore(config: Config, target: Path, options: Options, wanted: str = "") -> Restored:
    place = usb.destination(config, target, options)
    if place.refusals:
        raise ExportError(place.refusals)
    with usb.locked(place.workspace):
        backup = chosen(backups.listed(place.backups), wanted, place.label)
        files = backups.contents(backup)
        data = files[backups.LIBRARY].read_bytes() if backups.LIBRARY in files else b""
        room = volume.space(place.backups)
        problems = [*unreadable(backup, data), *usb.backup_problems(place, backups.needed(usb.held_library(place), room), room)]
        if problems:
            raise ExportError(problems)
        kept = usb.backed_up(place, spare=(backup.path,))
        put_back(place, files, data)
        tracks, gone = missing(place, data)
        return Restored(place, backup, kept, tracks, gone, not files.keys().isdisjoint(backups.ONELIBRARY))


def lost(restored: Restored) -> list[str]:
    if not restored.missing:
        return []
    verb, them = ("isn't", "it") if restored.missing == 1 else ("aren't", "them")
    label = restored.destination.label
    return [
        f"{restored.missing} of the {restored.tracks} tracks in the restored library {verb} on {label} any more, so the deck will list {them} but can't play {them}"
    ]


def summarise(restored: Restored) -> str:
    place, kept = restored.destination, restored.kept
    undo = [f"Kept the library it replaced on your Mac in {kept}: {command(place)} --restore {kept.name} puts it back"] if kept else []
    onelibrary = "rekordbox's OneLibrary copy stays on your Mac in {}, so a OneLibrary player can't read an out-of-date library"
    left = [onelibrary.format(restored.backup.path)] if restored.onelibrary else []
    eject = [f"Eject {place.label} before unplugging it."] if place.stick else []
    head = f"Restored the library on {place.label} from the backup taken {backups.when(restored.backup)}"
    return "\n".join([head, *undo, *left, *lost(restored), *restored.warnings, *eject])
