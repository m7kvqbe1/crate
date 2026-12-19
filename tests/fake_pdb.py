import struct
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import IntEnum
from pathlib import PurePosixPath
from typing import Literal

import fake_devicesql as devicesql
from fake_devicesql import Heap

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
    content_id: int = 0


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


class Table(IntEnum):
    TRACKS = 0
    GENRES = 1
    ARTISTS = 2
    ALBUMS = 3
    LABELS = 4
    KEYS = 5
    COLOURS = 6
    PLAYLIST_TREE = 7
    PLAYLIST_ENTRIES = 8
    ARTWORK = 13
    COLUMNS = 16
    MENU = 17
    SORT = 18
    PROPERTY = 19


COLOURS = ((1, "Pink"), (2, "Red"), (3, "Orange"), (4, "Yellow"), (5, "Green"), (6, "Aqua"), (7, "Blue"), (8, "Purple"))
COLUMNS = (
    (1, 0x80, "GENRE"),
    (2, 0x81, "ARTIST"),
    (3, 0x82, "ALBUM"),
    (4, 0x83, "TRACK"),
    (5, 0x85, "BPM"),
    (6, 0x86, "RATING"),
    (7, 0x87, "YEAR"),
    (8, 0x88, "REMIXER"),
    (9, 0x89, "LABEL"),
    (10, 0x8A, "ORIGINAL ARTIST"),
    (11, 0x8B, "KEY"),
    (12, 0x8D, "CUE"),
    (13, 0x8E, "COLOR"),
    (14, 0x92, "TIME"),
    (15, 0x93, "BITRATE"),
    (16, 0x94, "FILE NAME"),
    (17, 0x84, "PLAYLIST"),
    (18, 0x98, "HOT CUE BANK"),
    (19, 0x95, "HISTORY"),
    (20, 0x91, "SEARCH"),
    (21, 0x96, "COMMENTS"),
    (22, 0x8C, "DATE ADDED"),
    (23, 0x97, "DJ PLAY COUNT"),
    (24, 0x90, "FOLDER"),
    (25, 0xA1, "DEFAULT"),
    (26, 0xA2, "ALPHABET"),
    (27, 0xAA, "MATCHING"),
)
MENU = (
    (1, 1, 0x63, 1, 0),
    (5, 6, 5, 1, 0),
    (6, 7, 0x63, 1, 0),
    (7, 8, 0x63, 1, 0),
    (8, 9, 0x63, 1, 0),
    (9, 10, 0x63, 1, 0),
    (10, 11, 0x63, 1, 0),
    (13, 15, 0x63, 1, 0),
    (14, 19, 4, 1, 0),
    (15, 20, 6, 1, 0),
    (16, 21, 0x63, 1, 0),
    (18, 23, 0x63, 1, 0),
    (2, 2, 2, 0, 1),
    (3, 3, 3, 0, 2),
    (4, 4, 1, 0, 3),
    (11, 12, 0x63, 0, 4),
    (17, 5, 0x63, 0, 5),
    (19, 22, 0x63, 0, 6),
    (20, 18, 0x63, 0, 7),
    (27, 26, 0x63, 2, 8),
    (24, 17, 0x63, 0, 9),
    (22, 27, 0x63, 0, 10),
)
SORTS = (
    (1, 6, 1, 0, 0),
    (21, 7, 1, 0, 0),
    (14, 8, 1, 0, 0),
    (8, 9, 1, 0, 0),
    (9, 10, 1, 0, 0),
    (10, 11, 1, 0, 0),
    (15, 13, 1, 0, 0),
    (13, 15, 1, 0, 0),
    (23, 16, 1, 0, 0),
    (22, 17, 1, 0, 0),
    (25, 0, 0, 1, 0),
    (26, 1, 0, 2, 0),
    (2, 2, 0, 3, 0),
    (3, 3, 0, 4, 0),
    (5, 4, 0, 5, 0),
    (6, 5, 0, 6, 0),
    (11, 12, 0, 7, 0),
)
KEY_NAMES = (*(f"{number}A" for number in range(1, 13)), *(f"{number}B" for number in range(1, 13)))
FILE_TYPES = {"MP3": 1, "WAV": 11, "AIFF": 12}
EVERY_ROW = frozenset({Table.COLOURS, Table.PLAYLIST_TREE, Table.COLUMNS, Table.MENU, Table.SORT})
MASTER_DB_ID = zlib.crc32(b"crate-sort")
TRACK_HEAD = 0x88
TRACK_TAIL = 52
MIN_TRACK_ROW = 224
NAME_TAIL = 6
RING_SLOTS = 96
RING_ROW = 40
ARTWORK_ID = 1
ARTWORK_PATH = "/PIONEER/Artwork/00001/a1.jpg"


def track_strings(track: DeviceTrack) -> list[str]:
    filled = {
        2: "1",
        3: "1",
        7: "ON",
        10: track.added,
        14: track.analyze_path,
        15: track.exported,
        16: track.comment,
        17: track.title,
        19: PurePosixPath(track.audio.path).name,
        20: track.audio.path,
    }
    return [filled.get(slot, "") for slot in range(21)]


def track_row(track: DeviceTrack, slot: int) -> bytes:
    audio = track.audio
    offsets, body = devicesql.strings_at(TRACK_HEAD, track_strings(track))
    fixed = struct.pack(
        "<HHI17I6HBBHH21H",
        0x24,
        slot * 0x20,
        0x000C0700,
        audio.sample_rate,
        0,
        audio.size,
        track.content_id or track.id,
        MASTER_DB_ID,
        track.artwork_id,
        track.key_id,
        0,
        0,
        0,
        audio.bitrate,
        0,
        track.tempo,
        track.genre_id,
        track.album_id,
        track.artist_id,
        track.id,
        0,
        0,
        track.year,
        audio.sample_depth,
        min(round(audio.duration), 0xFFFF),
        0x29,
        track.colour,
        0,
        FILE_TYPES[audio.file_type],
        3,
        *offsets,
    )
    size = max(devicesql.padded(TRACK_HEAD + len(body) + TRACK_TAIL), MIN_TRACK_ROW)
    return devicesql.pad(fixed + body, size)


def near_named(prefix: bytes, name: str) -> bytes:
    encoded = devicesql.string(name)
    gap = bytes(-(len(prefix) + 1) % 4) if devicesql.is_long(encoded) else b""
    offset = len(prefix) + 1 + len(gap)
    return devicesql.pad(prefix + bytes([offset]) + gap + encoded, devicesql.padded(offset + len(encoded) + NAME_TAIL))


def artist_row(artist: Named, slot: int) -> bytes:
    return near_named(struct.pack("<HHIB", 0x60, slot * 0x20, artist.id, 0x03), artist.name)


def album_row(album: Album, slot: int) -> bytes:
    return near_named(struct.pack("<HH4IB", 0x80, slot * 0x20, 0, album.artist_id, album.id, 0, 0x03), album.name)


def named_id_row(item: Named, slot: int) -> bytes:
    return devicesql.named_row(struct.pack("<I", item.id), item.name)


def key_row(key: Named, slot: int) -> bytes:
    return devicesql.named_row(struct.pack("<II", key.id, key.id), key.name)


def colour_row(colour: tuple[int, str], slot: int) -> bytes:
    number, name = colour
    return devicesql.named_row(struct.pack("<IBHB", 0, number, number, 0), name)


def column_row(column: tuple[int, int, str], slot: int) -> bytes:
    number, code, name = column
    return devicesql.named_row(struct.pack("<HH", number, code), f"￺{name}￻")


def setting_row(setting: tuple[int, int, int, int, int], slot: int) -> bytes:
    return struct.pack("<HHBBH", *setting)


def sort_orders(playlists: Sequence[DevicePlaylist]) -> list[int]:
    return [sum(other.parent_id == playlist.parent_id for other in playlists[:index]) for index, playlist in enumerate(playlists)]


def tree_row(entry: tuple[DevicePlaylist, int], slot: int) -> bytes:
    playlist, order = entry
    return devicesql.named_row(struct.pack("<5I", playlist.parent_id, 0, order, playlist.id, int(playlist.is_folder)), playlist.name)


def entry_row(entry: tuple[int, int, int], slot: int) -> bytes:
    return struct.pack("<3I", *entry)


def entries(playlists: Sequence[DevicePlaylist]) -> list[tuple[int, int, int]]:
    return [(index, track, playlist.id) for playlist in playlists for index, track in enumerate(playlist.tracks, 1)]


def ring_row(row_id: int, slot: int, day: str) -> bytes:
    fixed = struct.pack("<HHII", 0x0280, slot * 0x20, row_id, 0)
    return devicesql.pad(fixed + devicesql.short_string(day) + bytes([0x19, 0x1E]) + devicesql.short_string("1000") + b"\x03", RING_ROW)


def newest(slot: int, count: int) -> int:
    latest = count if count % 2 == slot else count - 1
    return latest if latest >= RING_SLOTS else slot


def ring_ids(count: int) -> tuple[int, ...]:
    return tuple(range(count + 1)) if count < RING_SLOTS else (newest(0, count), newest(1, count), *range(2, RING_SLOTS))


def ring(count: int, day: str) -> Heap:
    ids = ring_ids(count)
    live = ids.index(count)
    marked = {live, ids.index(count - 1)} if count else {live}
    return Heap(
        tuple(ring_row(row_id, slot, day) for slot, row_id in enumerate(ids)),
        tuple(slot == live for slot in range(len(ids))),
        tuple(slot in marked for slot in range(len(ids))),
    )


def table_rows(library: Library) -> dict[Table, list[tuple[bytes, ...]]]:
    paginate = devicesql.paginate
    return {
        Table.TRACKS: paginate(library.tracks, track_row),
        Table.GENRES: paginate(library.genres, named_id_row),
        Table.ARTISTS: paginate(library.artists, artist_row),
        Table.ALBUMS: paginate(library.albums, album_row),
        Table.LABELS: paginate(library.labels, named_id_row),
        Table.KEYS: paginate(library.keys, key_row),
        Table.COLOURS: paginate(COLOURS, colour_row),
        Table.PLAYLIST_TREE: paginate(list(zip(library.playlists, sort_orders(library.playlists))), tree_row),
        Table.PLAYLIST_ENTRIES: paginate(entries(library.playlists), entry_row),
        Table.ARTWORK: paginate(library.artwork, named_id_row),
        Table.COLUMNS: paginate(COLUMNS, column_row),
        Table.MENU: paginate(MENU, setting_row),
        Table.SORT: paginate(SORTS, setting_row),
    }


def shape(table: Table) -> Callable[[Sequence[bytes]], Heap]:
    return devicesql.every_row if table in EVERY_ROW else devicesql.last_row


def export(library: Library) -> bytes:
    heaps = {table: [shape(table)(page) for page in pages] for table, pages in table_rows(library).items()}
    heaps[Table.PROPERTY] = [ring(len(library.tracks), library.date)]
    return devicesql.database([heaps.get(table, []) for table in range(devicesql.TABLE_COUNT)])
