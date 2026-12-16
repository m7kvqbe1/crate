import os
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


def default_roots() -> tuple[Path, ...]:
    music = Path.home() / "Music"
    return (music / "Tunes", music / "Soulseek")


def roots_from(saved: list[str] | None) -> tuple[Path, ...]:
    return default_roots() if saved is None else tuple(Path(root) for root in saved)


@dataclass(frozen=True)
class Config:
    home: Path = field(default_factory=lambda: Path(os.environ.get("CRATE_HOME") or Path.home() / ".crate"))
    roots: tuple[Path, ...] = field(default_factory=default_roots)
    slsk_db: Path = Path.home() / ".slsk-search" / "state.db"
    discogs_token: Path = Path.home() / ".config" / "discogs" / "token"
    web_root: Path = Path(__file__).parent / "web"

    @classmethod
    def load(cls) -> Self:
        config = cls()
        return replace(config, roots=roots_from(settings.load(config.settings_path).get("roots")))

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
    def settings_path(self) -> Path:
        return self.home / "settings.json"

    @property
    def rekordbox_xml_path(self) -> Path:
        return self.home / "rekordbox.xml"

    @property
    def mixes_dir(self) -> Path:
        return self.home / "mixes"
