from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import mutagen
from mutagen.aiff import AIFF
from mutagen.flac import FLAC
from mutagen.id3 import ID3
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4Tags
from mutagen.wave import WAVE

FIELDS = (
    "artist",
    "title",
    "album",
    "albumartist",
    "label",
    "catalognumber",
    "year",
    "tracknumber",
    "position",
    "genre",
    "discogs_release_id",
    "discogs_url",
)
FREEFORM = "----:com.apple.iTunes:"

Values = list[str] | None
Tags = ID3 | MP4Tags | mutagen.Tags


@dataclass(frozen=True)
class Codec:
    name: str
    keys: dict[str, tuple[str, ...]]
    get: Callable[[Tags, str], Values]
    disc: str


@dataclass(frozen=True)
class Opened:
    audio: mutagen.FileType
    codec: Codec


def id3_get(tags: Tags, key: str) -> Values:
    frames = tags.getall(key) if isinstance(tags, ID3) else []
    values = [str(text) for frame in frames for text in ([frame.url] if key == "WOAS" else frame.text)]
    return values or None


def vorbis_get(tags: Tags, key: str) -> Values:
    return list(tags[key]) if key in tags else None


def mp4_text(value: object) -> str:
    if isinstance(value, tuple):
        number, total = value
        return f"{number}/{total}" if total else str(number)
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def mp4_get(tags: Tags, key: str) -> Values:
    return [mp4_text(value) for value in tags[key]] if key in tags else None


ID3_KEYS = {
    "artist": ("TPE1",),
    "title": ("TIT2",),
    "album": ("TALB",),
    "albumartist": ("TPE2",),
    "label": ("TPUB",),
    "catalognumber": ("TXXX:CATALOGNUMBER",),
    "year": ("TDRC",),
    "tracknumber": ("TRCK",),
    "position": ("TXXX:DISCOGS_POSITION",),
    "genre": ("TCON",),
    "discogs_release_id": ("TXXX:DISCOGS_RELEASE_ID",),
    "discogs_url": ("WOAS",),
}
VORBIS_KEYS = {
    "artist": ("ARTIST",),
    "title": ("TITLE",),
    "album": ("ALBUM",),
    "albumartist": ("ALBUMARTIST",),
    "label": ("LABEL", "ORGANIZATION"),
    "catalognumber": ("CATALOGNUMBER",),
    "year": ("DATE",),
    "tracknumber": ("TRACKNUMBER",),
    "position": ("DISCOGS_POSITION",),
    "genre": ("GENRE",),
    "discogs_release_id": ("DISCOGS_RELEASE_ID",),
    "discogs_url": ("WWWAUDIOSOURCE",),
}
MP4_KEYS = {
    "artist": ("©ART",),
    "title": ("©nam",),
    "album": ("©alb",),
    "albumartist": ("aART",),
    "label": (f"{FREEFORM}LABEL",),
    "catalognumber": (f"{FREEFORM}CATALOGNUMBER",),
    "year": ("©day",),
    "tracknumber": ("trkn",),
    "position": (f"{FREEFORM}DISCOGS_POSITION",),
    "genre": ("©gen",),
    "discogs_release_id": (f"{FREEFORM}DISCOGS_RELEASE_ID",),
    "discogs_url": (f"{FREEFORM}WWWAUDIOSOURCE",),
}
ID3_CODEC = Codec("id3", ID3_KEYS, id3_get, "TPOS")
CODECS: dict[type, Codec] = {
    MP3: ID3_CODEC,
    AIFF: ID3_CODEC,
    WAVE: ID3_CODEC,
    FLAC: Codec("vorbis", VORBIS_KEYS, vorbis_get, "DISCNUMBER"),
    MP4: Codec("mp4", MP4_KEYS, mp4_get, "disk"),
}


def opened(path: Path) -> Opened | None:
    try:
        audio = mutagen.File(path)
    except Exception:
        return None
    codec = CODECS.get(type(audio))
    return Opened(audio, codec) if codec else None


def raw(found: Opened) -> dict[str, Values]:
    tags = found.audio.tags
    keys = [key for field in FIELDS for key in found.codec.keys[field]]
    return {key: found.codec.get(tags, key) if tags is not None else None for key in keys}


def current(found: Opened) -> dict[str, str | None]:
    values = raw(found)
    return {
        field: next(("; ".join(values[key]) for key in found.codec.keys[field] if values[key]), None) for field in FIELDS
    }


def disc(found: Opened) -> str | None:
    values = found.codec.get(found.audio.tags, found.codec.disc) if found.audio.tags is not None else None
    return values[0] if values else None


def seconds(found: Opened) -> float | None:
    return getattr(found.audio.info, "length", None)
