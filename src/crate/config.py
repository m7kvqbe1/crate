import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Self

from crate import settings

AUDIO_EXTENSIONS = frozenset({".flac", ".mp3", ".aiff", ".aif", ".wav", ".m4a"})


def leftover_home() -> str | None:
    old = os.environ.get("CRATE_SORT_HOME")
    return old if old and not os.environ.get("CRATE_HOME") else None


def old_home_moves(old: Path, new: Path) -> bool:
    return old.is_dir() and not old.is_symlink() and not (new.exists() or new.is_symlink())


def unsetting_is_enough(folder: str) -> bool:
    old, new = Path.home() / ".crate-sort", Path.home() / ".crate"
    left_behind = (old.is_dir() or old.is_symlink()) and not old_home_moves(old, new)
    return not left_behind and os.path.realpath(os.path.expanduser(folder)) == os.path.realpath(old)


def move_old_home() -> Path | None:
    if os.environ.get("CRATE_HOME"):
        return None
    old, new = Path.home() / ".crate-sort", Path.home() / ".crate"
    if not old_home_moves(old, new):
        return None
    old.rename(new)
    return new


def roots_from(saved: list[str] | None) -> tuple[Path, ...]:
    return tuple(Path(root) for root in saved or ())


def scanned_roots(database: Path) -> list[str]:
    if not database.exists():
        return []
    with closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True)) as connection:
        try:
            return [row[0] for row in connection.execute("SELECT DISTINCT root FROM tracks ORDER BY root")]
        except sqlite3.OperationalError:
            return []


def chosen_roots(settings_path: Path, database: Path) -> list[str] | None:
    saved = settings.load(settings_path).get("roots")
    if saved is not None:
        return saved
    scanned = scanned_roots(database)
    if scanned:
        settings.update(settings_path, {"roots": scanned})
    return scanned or None


@dataclass(frozen=True)
class Config:
    home: Path = field(default_factory=lambda: Path(os.environ.get("CRATE_HOME") or Path.home() / ".crate"))
    roots: tuple[Path, ...] = ()
    discogs_token: Path = Path.home() / ".config" / "discogs" / "token"
    web_root: Path = Path(__file__).parent / "web"

    @classmethod
    def load(cls) -> Self:
        config = cls()
        return replace(config, roots=roots_from(chosen_roots(config.settings_path, config.database_path)))

    @property
    def database_path(self) -> Path:
        return self.home / "state.db"

    @property
    def models_dir(self) -> Path:
        return self.home / "models"

    @property
    def snippets_dir(self) -> Path:
        return self.home / "snippets"

    @property
    def playlists_path(self) -> Path:
        return self.home / "playlists.json"

    @property
    def curated_path(self) -> Path:
        return self.home / "curated.json"

    @property
    def runs_path(self) -> Path:
        return self.home / "runs.json"

    @property
    def backups_dir(self) -> Path:
        return self.home / "backups"

    @property
    def resort_path(self) -> Path:
        return self.backups_dir / "resort.json"

    @property
    def settings_path(self) -> Path:
        return self.home / "settings.json"

    @property
    def deck_path(self) -> Path:
        return self.home / "deck.json"

    @property
    def rekordbox_xml_path(self) -> Path:
        return self.home / "rekordbox.xml"

    @property
    def mixes_dir(self) -> Path:
        return self.home / "mixes"
