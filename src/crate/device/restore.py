from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath

from crate.config import Config
from crate.device import backups, export, manifest, sync, verify, volume
from crate.device.backups import Backup
from crate.device.export import Destination, ExportError, Options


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
    size = export.size_text(backups.size(backup))
    return f"  {backup.taken}  {backups.when(backup)}  {size:>9}  {', '.join(backups.holds(backup))}"


def listing(config: Config, target: Path, options: Options) -> str:
    place = export.destination(config, target, options)
    refusals = [refusal for refusal in place.refusals if refusal != export.RUNNING]
    if refusals:
        raise ExportError(refusals)
    found = backups.listed(place.backups)
    if not found:
        return f"There are no backups of the library on {place.label} yet: Crate Dig takes one each time it replaces the library."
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
    found = verify.problems(data) if data else ["it has no export.pdb"]
    return [f"the backup taken {backups.when(backup)} can't be put back: {found[0]}"] if found else []


def put_back(place: Destination, files: dict[str, Path]) -> None:
    library = PurePosixPath(export.PDB_PATH)
    for name in (name for name in backups.EXTENDED if name in files):
        sync.copy(files[name], sync.location(place.root, str(library.with_name(name))))


def missing(place: Destination, data: bytes) -> tuple[int, int]:
    rows = verify.tracks(data)
    exact = sync.entries(place.root)
    return len(rows), sum(not exact(row.file_path) for row in rows)


def restore(config: Config, target: Path, options: Options, wanted: str = "") -> Restored:
    place = export.destination(config, target, options)
    if place.refusals:
        raise ExportError(place.refusals)
    with export.locked(place.workspace):
        found = export.adopted(place)
        backup = chosen(backups.listed(place.backups), wanted, place.label)
        files = backups.contents(backup)
        data = files[backups.LIBRARY].read_bytes() if backups.LIBRARY in files else b""
        room = volume.space(place.backups)
        problems = [
            *export.foreign(place, found),
            *unreadable(backup, data),
            *export.cramped(place, export.backup_bytes(place, found, room), room),
        ]
        if problems:
            raise ExportError(problems)
        target_pdb = sync.location(place.root, export.PDB_PATH)
        replaced = export.replace_library(place, found, target_pdb, data, export.quiet, spare=(backup.path,))
        put_back(place, files)
        record = replace(found, files={**found.files, export.PDB_PATH: export.digest(data)})
        manifest.save(place.manifest_path, record)
        unkept = export.onto_stick(place, record)
        tracks, gone = missing(place, data)
        return Restored(place, backup, replaced.backup, tracks, gone, not files.keys().isdisjoint(backups.ONELIBRARY), tuple(unkept))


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
