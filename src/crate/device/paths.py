import sqlite3
import struct
import unicodedata
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from functools import reduce
from itertools import count
from pathlib import PurePosixPath

CONTENTS = "/Contents"
USBANLZ = "/PIONEER/USBANLZ"
RECORD_FOLDER = "/PIONEER/.crate"
TEMP_PREFIX = ".crate-sort-"
MAX_NAME = 48
UNKNOWN_ARTIST = "UnknownArtist"
UNKNOWN_ALBUM = "UnknownAlbum"
UNTITLED = "Track"
RESERVED = frozenset('/\\:*?"<>|')
DEVICE_NAMES = frozenset({"CON", "PRN", "AUX", "NUL", *(f"{port}{number}" for port in ("COM", "LPT") for number in range(10))})
HASH_SLOTS = 200003
PREFIX_BITS = (0, 2, 6, 7, 9, 13, 16)
SPELLINGS = str.maketrans(
    {
        "ß": "ss",
        "Æ": "AE",
        "æ": "ae",
        "Ø": "O",
        "ø": "o",
        "Œ": "OE",
        "œ": "oe",
        "Đ": "D",
        "đ": "d",
        "Ð": "D",
        "ð": "d",
        "Þ": "Th",
        "þ": "th",
        "Ł": "L",
        "ł": "l",
        "ı": "i",
        "‘": "'",
        "’": "'",
        "“": "'",
        "”": "'",
        "–": "-",
        "—": "-",
    }
)


@dataclass(frozen=True)
class Source:
    path: str
    artist: str | None
    album: str | None
    extension: str


@dataclass(frozen=True)
class DeviceId:
    id: int
    added: float


def anlz_slot(file_path: str) -> int:
    encoded = file_path.encode("utf-16-le")
    units = struct.unpack(f"<{len(encoded) // 2}H", encoded)
    return reduce(lambda total, unit: ((total * 0x5BC9 + unit) * 0x93B5 + unit) & 0xFFFFFFFF, units, 0) % HASH_SLOTS


def anlz_folder(file_path: str) -> str:
    slot = anlz_slot(file_path)
    prefix = sum(((slot >> bit) & 1) << index for index, bit in enumerate(PREFIX_BITS))
    return f"P{prefix:03X}/{slot:08X}"


def analyze_path(file_path: str) -> str:
    return f"{USBANLZ}/{anlz_folder(file_path)}/ANLZ0000.DAT"


def ascii_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.translate(SPELLINGS))
    return "".join(char if char.isascii() else "_" for char in decomposed if not unicodedata.combining(char))


def fat_safe(text: str) -> str:
    return "".join("_" if char in RESERVED or char < " " or char == "\x7f" else char for char in ascii_text(text))


def fitted(text: str, limit: int) -> str:
    return text.strip(" .")[:limit].strip(" .")


def unreserved(name: str) -> str:
    base = name.split(".", 1)[0].rstrip(" ")
    return f"{base}_{name.removeprefix(base)}" if base.upper() in DEVICE_NAMES else name


def component(text: str | None, fallback: str, limit: int = MAX_NAME) -> str:
    return fitted(unreserved(fitted(fat_safe(text or ""), limit)), limit) or fallback


def file_name(stem: str, extension: str, number: int = 1) -> str:
    suffix = f" ({number})" if number > 1 else ""
    return component(stem, UNTITLED, MAX_NAME - len(extension) - len(suffix)) + suffix + extension


def candidates(directory: str, stem: str, extension: str) -> Iterator[str]:
    return (f"{directory}/{file_name(stem, extension, number)}" for number in count(1))


def plan(
    sources: Iterable[Source],
    taken: Iterable[str] = (),
    folders: Iterable[str] = (),
    spellings: Mapping[str, str] | None = None,
) -> dict[str, str]:
    known = dict(spellings or {})
    used = {path.lower() for path in taken}
    hashed = set(folders)
    planned: dict[str, str] = {}
    for source in sources:
        artist = known.setdefault(*keyed(f"{CONTENTS}/{component(source.artist, UNKNOWN_ARTIST)}"))
        album = known.setdefault(*keyed(f"{artist}/{component(source.album, UNKNOWN_ALBUM)}"))
        options = (known.get(path.lower(), path) for path in candidates(album, PurePosixPath(source.path).stem, source.extension))
        path = next(path for path in options if path.lower() not in used and anlz_folder(path) not in hashed)
        used.add(path.lower())
        hashed.add(anlz_folder(path))
        planned[source.path] = path
    return planned


def keyed(path: str) -> tuple[str, str]:
    return path.lower(), path


def device_ids(connection: sqlite3.Connection, kind: str, keys: Iterable[str], now: float) -> dict[str, DeviceId]:
    wanted = list(dict.fromkeys(keys))
    connection.execute("BEGIN IMMEDIATE")
    with connection:
        known = stored(connection, kind)
        start = max((device.id for device in known.values()), default=0)
        fresh = [key for key in wanted if key not in known]
        connection.executemany(
            "INSERT INTO device_ids (kind, key, id, added) VALUES (?, ?, ?, ?)",
            [(kind, key, start + offset, now) for offset, key in enumerate(fresh, 1)],
        )
    assigned = {**known, **{key: DeviceId(start + offset, now) for offset, key in enumerate(fresh, 1)}}
    return {key: assigned[key] for key in wanted}


def stored(connection: sqlite3.Connection, kind: str) -> dict[str, DeviceId]:
    rows = connection.execute("SELECT key, id, added FROM device_ids WHERE kind = ?", (kind,))
    return {row["key"]: DeviceId(row["id"], row["added"]) for row in rows}
