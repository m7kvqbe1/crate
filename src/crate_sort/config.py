import os
from dataclasses import dataclass, field
from pathlib import Path

AUDIO_EXTENSIONS = frozenset({".flac", ".mp3", ".aiff", ".aif", ".wav", ".m4a"})


def default_roots() -> tuple[Path, ...]:
    music = Path.home() / "Music"
    return (music / "Tunes", music / "Soulseek")


@dataclass(frozen=True)
class Config:
    home: Path = field(default_factory=lambda: Path(os.environ.get("CRATE_SORT_HOME", Path.home() / ".crate-sort")))
    roots: tuple[Path, ...] = field(default_factory=default_roots)
    slsk_db: Path = Path.home() / ".slsk-search" / "state.db"
    discogs_token: Path = Path.home() / ".config" / "discogs" / "token"
    web_root: Path = Path(__file__).parent / "web"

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
