import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Self

from crate import settings

AUDIO_EXTENSIONS = frozenset({".flac", ".mp3", ".aiff", ".aif", ".wav", ".m4a"})


def move_old_home() -> Path | None:
    if os.environ.get("CRATE_HOME"):
        return None
    old, new = Path.home() / ".crate-sort", Path.home() / ".crate"
    if new.exists() or new.is_symlink() or not old.is_dir() or old.is_symlink():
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
