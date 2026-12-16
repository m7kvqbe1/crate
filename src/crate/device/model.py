from dataclasses import dataclass
from typing import Literal

FileType = Literal["MP3", "WAV", "AIFF"]


@dataclass(frozen=True)
class DeviceAudio:
    path: str
    file_type: FileType
    sample_rate: int
    sample_depth: int
    bitrate: int
    duration: float
    size: int
    frames: int | None = None


@dataclass(frozen=True)
class Named:
    id: int
    name: str


@dataclass(frozen=True)
class Album:
    id: int
    name: str
    artist_id: int = 0


@dataclass(frozen=True)
class DeviceTrack:
    id: int
    title: str
    audio: DeviceAudio
    artist_id: int = 0
    album_id: int = 0
    genre_id: int = 0
    key_id: int = 0
    artwork_id: int = 0
    tempo: int = 0
    year: int = 0
    colour: int = 0
    comment: str = ""
    added: str = ""
    exported: str = ""
    analyze_path: str = ""


@dataclass(frozen=True)
class DevicePlaylist:
    id: int
    parent_id: int
    name: str
    is_folder: bool
    tracks: tuple[int, ...] = ()


@dataclass(frozen=True)
class Library:
    date: str
    tracks: tuple[DeviceTrack, ...] = ()
    artists: tuple[Named, ...] = ()
    albums: tuple[Album, ...] = ()
    genres: tuple[Named, ...] = ()
    labels: tuple[Named, ...] = ()
    keys: tuple[Named, ...] = ()
    artwork: tuple[Named, ...] = ()
    playlists: tuple[DevicePlaylist, ...] = ()


@dataclass(frozen=True)
class Beat:
    number: int
    tempo: int
    time: int


@dataclass(frozen=True)
class Waveforms:
    preview: bytes
    tiny: bytes
    detail: bytes


@dataclass(frozen=True)
class DeviceAnalysis:
    path: str
    beats: tuple[Beat, ...]
    waveforms: Waveforms
    frames: int = 0
