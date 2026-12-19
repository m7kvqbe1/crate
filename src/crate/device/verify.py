import struct
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import reduce

PAGE_SIZE = 4096
TABLES = 20
HEAP = 0x28
GROUP = 0x24
INDEX_BIT = 0x40
NO_PAGE = 0x03FFFFFF
EDITED = 0x1FFF
MAX_ROWS = 255
MIN_TRACK_ROW = 221
TRACKS, GENRES, ARTISTS, ALBUMS, LABELS, KEYS, COLOURS, PLAYLIST_TREE, PLAYLIST_ENTRIES = range(9)
ARTWORK, COLUMNS, PROPERTY = 13, 16, 19
SHIFTED = (TRACKS, ARTISTS, ALBUMS)
NAME_AT: dict[int, Callable[[bytes, int], int]] = {
    GENRES: lambda data, row: row + 4,
    ARTISTS: lambda data, row: row + (data[row + 9] if u16(data, row) == 0x60 else u16(data, row + 0x0A)),
    ALBUMS: lambda data, row: row + (data[row + 0x15] if u16(data, row) == 0x80 else u16(data, row + 0x16)),
    LABELS: lambda data, row: row + 4,
    KEYS: lambda data, row: row + 8,
    COLOURS: lambda data, row: row + 8,
    PLAYLIST_TREE: lambda data, row: row + 20,
    ARTWORK: lambda data, row: row + 4,
    COLUMNS: lambda data, row: row + 4,
}
LONG_CODECS = {0x40: "ascii", 0x90: "utf-16-le"}


@dataclass(frozen=True)
class Pointer:
    table: int
    candidate: int
    first: int
    last: int


@dataclass(frozen=True)
class Row:
    page: int
    slot: int
    start: int
    size: int
    present: bool


@dataclass(frozen=True)
class TrackRow:
    id: int
    title: str
    file_path: str
    analyze_path: str
    artist_id: int
    album_id: int
    genre_id: int
    key_id: int
    artwork_id: int
    file_type: int
    size: int
    tempo: int
    sample_rate: int = 0
    bitrate: int = 0
    duration: int = 0
    content_id: int = 0


@dataclass(frozen=True)
class TreeRow:
    id: int
    parent_id: int
    sort_order: int
    is_folder: bool
    name: str


def u16(data: bytes, at: int) -> int:
    return struct.unpack_from("<H", data, at)[0]


def u32(data: bytes, at: int) -> int:
    return struct.unpack_from("<I", data, at)[0]


def pages(data: bytes) -> int:
    return len(data) // PAGE_SIZE


def pointers(data: bytes) -> list[Pointer]:
    return [Pointer(*struct.unpack_from("<4I", data, 0x1C + 16 * table)) for table in range(TABLES)]


def chain(data: bytes, pointer: Pointer) -> list[int]:
    walked = [pointer.first]
    while walked[-1] != pointer.last and walked[-1] < pages(data) and len(walked) <= pages(data):
        walked.append(u32(data, walked[-1] * PAGE_SIZE + 0x0C))
    return walked


def is_index(data: bytes, page: int) -> bool:
    return bool(data[page * PAGE_SIZE + 0x1B] & INDEX_BIT)


def data_pages(data: bytes, pointer: Pointer) -> list[int]:
    return [page for page in chain(data, pointer) if page < pages(data) and not is_index(data, page)]


def group_base(page: int, slot: int) -> int:
    return (page + 1) * PAGE_SIZE - GROUP * (slot // 16)


def rows(data: bytes, page: int) -> list[Row]:
    base = page * PAGE_SIZE
    count = u32(data, base + 0x18) & 0x1FFF
    offsets = [u16(data, group_base(page, slot) - 6 - 2 * (slot % 16)) for slot in range(count)]
    present = [u16(data, group_base(page, slot) - 4) >> (slot % 16) & 1 for slot in range(count)]
    ends = sorted({*offsets, u16(data, base + 0x1E)})
    return [
        Row(page, slot, base + HEAP + offset, min((end for end in ends if end > offset), default=offset) - offset, bool(flag))
        for slot, (offset, flag) in enumerate(zip(offsets, present))
    ]


def table_rows(data: bytes, table: int) -> list[Row]:
    return [row for page in data_pages(data, pointers(data)[table]) for row in rows(data, page) if row.present]


def string_at(data: bytes, at: int) -> str:
    kind = data[at]
    if kind & 1:
        return data[at + 1 : at + (kind >> 1)].decode("ascii")
    return data[at + 4 : at + u16(data, at + 1)].decode(LONG_CODECS[kind])


def string_end(data: bytes, at: int) -> int:
    kind = data[at]
    return at + (kind >> 1 if kind & 1 else u16(data, at + 1))


def string_problem(data: bytes, at: int, row: Row) -> str | None:
    kind = data[at] if at < len(data) else 0
    if not kind & 1 and kind not in LONG_CODECS:
        return f"bad string kind {kind:#x}"
    if not kind & 1 and at % 4:
        return f"long string at {at:#x} is not 4-byte aligned"
    if not kind & 1 and u16(data, at + 1) < 4:
        return f"long string at {at:#x} is shorter than its header"
    end = string_end(data, at)
    if not (row.start <= at < end <= row.start + row.size) or (kind & 1 and end == at):
        return f"string at {at:#x} runs outside its row"
    return None


def track_offsets(data: bytes, row: Row) -> tuple[int, ...]:
    return tuple(row.start + offset for offset in struct.unpack_from("<21H", data, row.start + 0x5E))


def string_starts(data: bytes, table: int, row: Row) -> tuple[int, ...]:
    if table == TRACKS:
        return track_offsets(data, row)
    return (NAME_AT[table](data, row.start),) if table in NAME_AT else ()


def anlz_folder(file_path: str) -> str:
    units = (unit for (unit,) in struct.iter_unpack("<H", file_path.encode("utf-16-le")))
    slot = reduce(lambda total, unit: (total * 0x34F5501D + unit * 0x93B6) % 2**32, units, 0) % 200003
    prefix = sum((slot >> bit & 1) << place for place, bit in enumerate((0, 2, 6, 7, 9, 13, 16)))
    return f"P{prefix:03X}/{slot:08X}"


def track(data: bytes, row: Row) -> TrackRow:
    strings = [string_at(data, at) for at in track_offsets(data, row)]
    values = struct.unpack_from("<8I", data, row.start + 0x1C)
    return TrackRow(
        id=u32(data, row.start + 0x48),
        title=strings[17],
        file_path=strings[20],
        analyze_path=strings[14],
        artist_id=u32(data, row.start + 0x44),
        album_id=u32(data, row.start + 0x40),
        genre_id=u32(data, row.start + 0x3C),
        key_id=values[1],
        artwork_id=values[0],
        file_type=u16(data, row.start + 0x5A),
        size=u32(data, row.start + 0x10),
        tempo=u32(data, row.start + 0x38),
        sample_rate=u32(data, row.start + 0x08),
        bitrate=u32(data, row.start + 0x30),
        duration=u16(data, row.start + 0x54),
        content_id=u32(data, row.start + 0x14),
    )


def tracks(data: bytes) -> list[TrackRow]:
    return [track(data, row) for row in table_rows(data, TRACKS)]


def names(data: bytes, table: int) -> dict[int, str]:
    id_at = {ARTISTS: 4, ALBUMS: 12}.get(table, 0)
    return {u32(data, row.start + id_at): string_at(data, NAME_AT[table](data, row.start)) for row in table_rows(data, table)}


def playlist_tree(data: bytes) -> list[TreeRow]:
    return [
        TreeRow(id_, parent, order, bool(folder), string_at(data, row.start + 20))
        for row in table_rows(data, PLAYLIST_TREE)
        for parent, _, order, id_, folder in [struct.unpack_from("<5I", data, row.start)]
    ]


def playlist_entries(data: bytes) -> list[tuple[int, int, int]]:
    return [struct.unpack_from("<3I", data, row.start) for row in table_rows(data, PLAYLIST_ENTRIES)]


def header_problems(data: bytes) -> list[str]:
    if len(data) % PAGE_SIZE or not data:
        return ["file length is not a whole number of pages"]
    words = struct.unpack_from("<7I", data)
    found = pointers(data)
    expected = {
        "page size is not 4096": words[1] == PAGE_SIZE,
        "there are not 20 tables": words[2] == TABLES,
        "tables are out of order": [pointer.table for pointer in found] == list(range(len(found))),
        "next unused page is not one past the last candidate": words[3] == max(pointer.candidate for pointer in found) + 1,
    }
    return [problem for problem, holds in expected.items() if not holds]


def chain_problems(data: bytes) -> list[str]:
    found = pointers(data)
    walks = {pointer.table: chain(data, pointer) for pointer in found}
    chained = {page for walk in walks.values() for page in walk}
    candidates = [pointer.candidate for pointer in found]
    return [
        *(
            f"table {table} never reaches its last page"
            for table, walk in walks.items()
            if walk[-1] != found[table].last or walk[-1] >= pages(data)
        ),
        *(f"table {table} visits a page twice" for table, walk in walks.items() if len(set(walk)) != len(walk)),
        *(
            f"table {pointer.table} ends at {next_page(data, pointer)} instead of its candidate {pointer.candidate}"
            for pointer in found
            if next_page(data, pointer) != pointer.candidate
        ),
        *(f"table {pointer.table} shares candidate {pointer.candidate}" for pointer in found if candidates.count(pointer.candidate) > 1),
        *(f"candidate {pointer.candidate} of table {pointer.table} is in a chain" for pointer in found if pointer.candidate in chained),
        *(
            f"candidate {pointer.candidate} of table {pointer.table} is not empty"
            for pointer in found
            if pointer.candidate < pages(data) and any(page_bytes(data, pointer.candidate))
        ),
        *(page_problem for pointer in found for page_problem in walk_problems(data, pointer, walks[pointer.table])),
    ]


def next_page(data: bytes, pointer: Pointer) -> int:
    return u32(data, pointer.last * PAGE_SIZE + 0x0C) if pointer.last < pages(data) else -1


def page_bytes(data: bytes, page: int) -> bytes:
    return data[page * PAGE_SIZE : (page + 1) * PAGE_SIZE]


def walk_problems(data: bytes, pointer: Pointer, walk: list[int]) -> Iterator[str]:
    inside = [page for page in walk if page < pages(data)]
    yield from (
        f"page {page} of table {pointer.table} says it is page {u32(data, page * PAGE_SIZE + 4)}"
        for page in inside
        if u32(data, page * PAGE_SIZE + 4) != page
    )
    yield from (
        f"page {page} of table {pointer.table} has type {u32(data, page * PAGE_SIZE + 8)}"
        for page in inside
        if u32(data, page * PAGE_SIZE + 8) != pointer.table
    )
    if inside and not is_index(data, inside[0]):
        yield f"table {pointer.table} does not start with an index page"
    first = next((page for page in inside[1:]), NO_PAGE)
    if inside and is_index(data, inside[0]) and u32(data, inside[0] * PAGE_SIZE + 0x2C) != first:
        yield f"index page of table {pointer.table} does not name its first data page {first}"


def sequence_problems(data: bytes) -> list[str]:
    top = u32(data, 0x14)
    chained = {page for pointer in pointers(data) for page in chain(data, pointer) if page < pages(data)}
    return [
        f"page {page} has sequence {u32(data, page * PAGE_SIZE + 0x10)}, not below the header's {top}"
        for page in sorted(chained)
        if u32(data, page * PAGE_SIZE + 0x10) >= top
    ]


def heap_problems(data: bytes, page: int, strict: bool) -> Iterator[str]:
    base = page * PAGE_SIZE
    found = rows(data, page)
    used, free = u16(data, base + 0x1E), u16(data, base + 0x1C)
    groups = -(-len(found) // 16)
    transaction = [slot for slot in range(len(found)) if u16(data, group_base(page, slot) - 2) >> (slot % 16) & 1]
    words = (u16(data, base + 0x20), u16(data, base + 0x22))
    if free != PAGE_SIZE - HEAP - used - 4 * groups - 2 * len(found):
        yield f"page {page} says {free} bytes are free"
    if u32(data, base + 0x18) >> 13 & 0x7FF != sum(row.present for row in found):
        yield f"page {page} miscounts its rows"
    if any((row.start - base) % 4 or row.start - base - HEAP >= used for row in found):
        yield f"page {page} has a row outside its heap or off a 4-byte boundary"
    if words != (len(transaction), min(transaction, default=0)) and (strict or words != (EDITED, EDITED)):
        yield f"page {page} has transaction words {words} for slots {transaction}"
    if strict and len(found) > MAX_ROWS:
        yield f"page {page} holds {len(found)} rows"
    if strict and data[base + 0x1B] != (0x24 if all(row.present for row in found) else 0x34):
        yield f"page {page} has flags {data[base + 0x1B]:#x}"


def page_problems(data: bytes, strict: bool) -> list[str]:
    return [problem for pointer in pointers(data) for page in data_pages(data, pointer) for problem in heap_problems(data, page, strict)]


def row_problems(data: bytes) -> list[str]:
    return [
        f"table {table} page {row.page} slot {row.slot}: {problem}"
        for table in range(TABLES)
        for row in table_rows(data, table)
        for problem in single_row_problems(data, table, row)
    ]


def single_row_problems(data: bytes, table: int, row: Row) -> Iterator[str]:
    if table in SHIFTED and u16(data, row.start + 2) != row.slot * 0x20:
        yield f"index shift {u16(data, row.start + 2):#x} should be {row.slot * 0x20:#x}"
    if table == TRACKS and row.size < MIN_TRACK_ROW:
        yield f"track row is {row.size} bytes"
    starts = string_starts(data, table, row)
    found = [problem for at in starts if (problem := string_problem(data, at, row))]
    yield from found
    if table == TRACKS and not found:
        yield from analysis_problems(track(data, row))


def analysis_problems(found: TrackRow) -> Iterator[str]:
    if found.analyze_path and found.analyze_path.split("/")[3:5] != anlz_folder(found.file_path).split("/"):
        yield f"analyze_path {found.analyze_path} does not match the folder for {found.file_path}"


def property_problems(data: bytes) -> list[str]:
    live = table_rows(data, PROPERTY)
    count = len(table_rows(data, TRACKS))
    ids = [u32(data, row.start + 4) for row in live]
    return [] if ids == [count] else [f"table 19 holds {ids} but there are {count} tracks"]


def strict_problems(data: bytes) -> list[str]:
    found = pointers(data)
    has_tracks = bool(table_rows(data, TRACKS))
    empty = [table for table in (KEYS, ARTWORK) if has_tracks and not table_rows(data, table)]
    return [
        *(f"table {table} is empty while there are tracks" for table in empty),
        *(
            f"index page of table {pointer.table} lists {listed} not {deleted}"
            for pointer in found
            for listed, deleted in [index_entries(data, pointer)]
            if listed != deleted
        ),
    ]


def index_entries(data: bytes, pointer: Pointer) -> tuple[list[int], list[int]]:
    index = pointer.first * PAGE_SIZE
    listed = [u32(data, index + 0x3C + 4 * entry) >> 3 for entry in range(u16(data, index + 0x38))]
    deleted = [page for page in data_pages(data, pointer) if data[page * PAGE_SIZE + 0x1B] == 0x34]
    return listed, deleted


def problems(data: bytes, strict: bool = True) -> list[str]:
    try:
        return checked(data, strict)
    except (struct.error, IndexError, KeyError, UnicodeDecodeError) as error:
        return [f"unreadable: {error!r}"]


def checked(data: bytes, strict: bool) -> list[str]:
    found = header_problems(data)
    if found:
        return found
    linked = chain_problems(data) + sequence_problems(data)
    if any("never reaches" in problem or "twice" in problem for problem in linked):
        return linked
    return [
        *linked,
        *page_problems(data, strict),
        *row_problems(data),
        *property_problems(data),
        *(strict_problems(data) if strict else []),
    ]
