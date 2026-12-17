from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import mutagen
from mutagen.aiff import AIFF
from mutagen.flac import FLAC
from mutagen.id3 import ID3, TXXX, WOAS, Frame
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4FreeForm, MP4Tags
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
    put: Callable[[Tags, str, Values], None]
    disc: str


@dataclass(frozen=True)
class Opened:
    audio: mutagen.FileType
    codec: Codec


def id3_get(tags: Tags, key: str) -> Values:
    frames = tags.getall(key) if isinstance(tags, ID3) else []
    values = [str(text) for frame in frames for text in ([frame.url] if key == "WOAS" else frame.text)]
    return values or None


def id3_frame(key: str, values: list[str]) -> Frame:
    kind, _, description = key.partition(":")
    builders: dict[str, Callable[[], Frame]] = {
        "TXXX": lambda: TXXX(encoding=3, desc=description, text=values),
        "WOAS": lambda: WOAS(url=values[0]),
    }
    return builders.get(kind, lambda: getattr(mutagen.id3, kind)(encoding=3, text=values))()


def id3_put(tags: Tags, key: str, values: Values) -> None:
    tags.delall(key)
    if values:
        tags.add(id3_frame(key, values))


def vorbis_put(tags: Tags, key: str, values: Values) -> None:
    if key in tags:
        del tags[key]
    if values:
        tags[key] = values


def mp4_value(key: str, value: str) -> object:
    if key == "trkn":
        number, _, total = value.partition("/")
        return (int(number), int(total or 0))
    return MP4FreeForm(value.encode("utf-8")) if key.startswith(FREEFORM) else value


def mp4_put(tags: Tags, key: str, values: Values) -> None:
    tags.pop(key, None)
    if values:
        tags[key] = [mp4_value(key, value) for value in values]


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
ID3_CODEC = Codec("id3", ID3_KEYS, id3_get, id3_put, "TPOS")
CODECS: dict[type, Codec] = {
    MP3: ID3_CODEC,
    AIFF: ID3_CODEC,
    WAVE: ID3_CODEC,
    FLAC: Codec("vorbis", VORBIS_KEYS, vorbis_get, vorbis_put, "DISCNUMBER"),
    MP4: Codec("mp4", MP4_KEYS, mp4_get, mp4_put, "disk"),
}


def opened(path: Path) -> Opened | None:
    try:
        audio = mutagen.File(path)
    except Exception:
        return None
    codec = CODECS.get(type(audio))
    return Opened(audio, codec) if codec else None


def keys(found: Opened, fields: list[str] | tuple[str, ...]) -> list[str]:
    return [key for field in fields for key in found.codec.keys[field]]


def raw(found: Opened, wanted: list[str]) -> dict[str, Values]:
    tags = found.audio.tags
    return {key: found.codec.get(tags, key) if tags is not None else None for key in wanted}


def current(found: Opened) -> dict[str, str | None]:
    values = raw(found, keys(found, FIELDS))
    return {
        field: next(("; ".join(values[key]) for key in found.codec.keys[field] if values[key]), None) for field in FIELDS
    }


def disc(found: Opened) -> str | None:
    values = found.codec.get(found.audio.tags, found.codec.disc) if found.audio.tags is not None else None
    return values[0] if values else None


def seconds(found: Opened) -> float | None:
    return getattr(found.audio.info, "length", None)


def put(found: Opened, values: dict[str, Values]) -> None:
    version = found.audio.tags.version if isinstance(found.audio.tags, ID3) else (2, 3, 0)
    if found.audio.tags is None:
        found.audio.add_tags()
    for key, value in values.items():
        found.codec.put(found.audio.tags, key, value)
    found.audio.save(**({"v2_version": 3 if version[1] == 3 else 4} if found.codec is ID3_CODEC else {}))
