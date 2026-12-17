from pathlib import Path

from crate.config import Config
from crate.device import backups, export
from crate.device.export import ExportError, Options


def row(backup: backups.Backup) -> str:
    size = export.size_text(backups.size(backup))
    return f"  {backup.taken}  {backups.when(backup)}  {size:>9}  {', '.join(backups.holds(backup))}"


def listing(config: Config, target: Path, options: Options) -> str:
    place = export.destination(config, target, options)
    refusals = [refusal for refusal in place.refusals if refusal != export.RUNNING]
    if refusals:
        raise ExportError(refusals)
    found = backups.listed(place.backups)
    if not found:
        return f"There are no backups of the library on {place.label} yet: Crate takes one each time it replaces the library."
    return "\n".join(
        [
            f"Backups of the library on {place.label}, newest first, kept in {place.backups}:",
            *map(row, found),
        ]
    )
