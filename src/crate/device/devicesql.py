import struct
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import accumulate

PAGE_SIZE = 4096
TABLE_COUNT = 20
HEAP_START = 0x28
GROUP_ROWS = 16
MAX_ROWS = 255
INDEX_SLOTS = 1004
NO_PAGE = 0x03FFFFFF
EMPTY_ENTRY = 0x1FFFFFF8
NO_TRANSACTION = 0x1FFF
INDEX_MARK = 0x03EC
FIRST_OVERFLOW_PAGE = 41
HEADER_MARK = 5
DATA_FLAGS = 0x24
DELETED_FLAGS = 0x34
INDEX_FLAGS = 0x64
SHORT_LIMIT = 126
LONG_ASCII = 0x40
LONG_UTF16 = 0x90
PAGE_HEAD = "<7I6H"


@dataclass(frozen=True)
class Heap:
    rows: tuple[bytes, ...]
    present: tuple[bool, ...]
    transaction: tuple[bool, ...]

    @property
    def flags(self) -> int:
        return DATA_FLAGS if all(self.present) else DELETED_FLAGS


def short_string(text: str) -> bytes:
    data = text.encode("ascii")
    return bytes([(len(data) + 1) << 1 | 1]) + data


def long_string(kind: int, data: bytes) -> bytes:
    return struct.pack("<BHB", kind, len(data) + 4, 0) + data


def string(text: str) -> bytes:
    if not text.isascii():
        return long_string(LONG_UTF16, text.encode("utf-16-le"))
    return short_string(text) if len(text) <= SHORT_LIMIT else long_string(LONG_ASCII, text.encode("ascii"))


def is_long(encoded: bytes) -> bool:
    return not encoded[0] & 1


def padded(size: int) -> int:
    return size + -size % 4


def strings_at(start: int, texts: Sequence[str]) -> tuple[list[int], bytes]:
    offsets: list[int] = []
    body = b""
    for text in texts:
        encoded = string(text)
        gap = bytes(-(start + len(body)) % 4) if is_long(encoded) else b""
        offsets.append(start + len(body) + len(gap))
        body += gap + encoded
    return offsets, body


def named_row(prefix: bytes, text: str) -> bytes:
    _, body = strings_at(len(prefix), [text])
    return pad(prefix + body, padded(len(prefix) + len(body)))


def pad(row: bytes, size: int) -> bytes:
    return row.ljust(size, b"\0")


def footer_size(rows: int) -> int:
    return 4 * -(-rows // GROUP_ROWS) + 2 * rows


def fits(rows: Sequence[bytes]) -> bool:
    return len(rows) <= MAX_ROWS and HEAP_START + sum(map(len, rows)) + footer_size(len(rows)) <= PAGE_SIZE


def paginate[T](items: Sequence[T], encode: Callable[[T, int], bytes]) -> list[tuple[bytes, ...]]:
    pages: list[list[bytes]] = []
    for item in items:
        row = encode(item, len(pages[-1])) if pages else b""
        if pages and fits([*pages[-1], row]):
            pages[-1].append(row)
        else:
            pages.append([encode(item, 0)])
    return [tuple(page) for page in pages]


def every_row(rows: Sequence[bytes]) -> Heap:
    return Heap(tuple(rows), (True,) * len(rows), (True,) * len(rows))


def last_row(rows: Sequence[bytes]) -> Heap:
    return Heap(tuple(rows), (True,) * len(rows), tuple(slot == len(rows) - 1 for slot in range(len(rows))))


def mask(flags: Sequence[bool]) -> int:
    return sum(1 << bit for bit, flag in enumerate(flags) if flag)


def group(offsets: Sequence[int], present: Sequence[bool], transaction: Sequence[bool]) -> bytes:
    return struct.pack(f"<{len(offsets)}H2H", *reversed(offsets), mask(present), mask(transaction))


def footer(offsets: Sequence[int], heap: Heap) -> bytes:
    starts = range(0, len(offsets), GROUP_ROWS)
    return b"".join(
        group(offsets[start : start + GROUP_ROWS], heap.present[start : start + GROUP_ROWS], heap.transaction[start : start + GROUP_ROWS])
        for start in reversed(starts)
    )


def data_page(index: int, table: int, next_page: int, sequence: int, heap: Heap) -> bytes:
    sizes = [len(row) for row in heap.rows]
    offsets = list(accumulate(sizes[:-1], initial=0))
    used = sum(sizes)
    free = PAGE_SIZE - HEAP_START - used - footer_size(len(sizes))
    marked = [slot for slot, flag in enumerate(heap.transaction) if flag]
    counts = len(sizes) | sum(heap.present) << 13 | heap.flags << 24
    head = struct.pack(PAGE_HEAD, 0, index, table, next_page, sequence, 0, counts, free, used, len(marked), min(marked, default=0), 0, 0)
    return head + b"".join(heap.rows) + bytes(free) + footer(offsets, heap)


def index_page(index: int, table: int, next_page: int, first_data: int, entries: Sequence[int]) -> bytes:
    head = struct.pack(
        PAGE_HEAD, 0, index, table, next_page, 1, 0, INDEX_FLAGS << 24, 0, 0, NO_TRANSACTION, NO_TRANSACTION, INDEX_MARK, len(entries)
    )
    meta = struct.pack("<4I2H", index, first_data, NO_PAGE, 0, len(entries), NO_TRANSACTION)
    slots = [page << 3 for page in entries] + [EMPTY_ENTRY] * (INDEX_SLOTS - len(entries))
    return pad(head + meta + struct.pack(f"<{INDEX_SLOTS}I", *slots), PAGE_SIZE)


def header_page(next_unused: int, sequence: int, pointers: Sequence[tuple[int, int, int, int]]) -> bytes:
    head = struct.pack("<7I", 0, PAGE_SIZE, len(pointers), next_unused, HEADER_MARK, sequence, 0)
    return pad(head + b"".join(struct.pack("<4I", *pointer) for pointer in pointers), PAGE_SIZE)


def allocate(counts: Sequence[int]) -> tuple[list[list[int]], list[int], int]:
    starts = list(accumulate((max(count - 1, 0) for count in counts), initial=FIRST_OVERFLOW_PAGE))
    pages = [[2 * table + 2, *range(starts[table], starts[table + 1])][:count] for table, count in enumerate(counts)]
    end = starts[-1]
    filled = [table for table, count in enumerate(counts) if count]
    fresh = {table: end + position for position, table in enumerate(filled)}
    candidates = [fresh.get(table, 2 * table + 2) for table in range(len(counts))]
    return pages, candidates, end


def table_pages(table: int, heaps: Sequence[Heap], numbers: Sequence[int], candidate: int, sequences: dict[int, int]) -> dict[int, bytes]:
    links = [*numbers[1:], candidate]
    data = {number: data_page(number, table, link, sequences[number], heap) for heap, number, link in zip(heaps, numbers, links)}
    entries = [number for number, heap in zip(numbers, heaps) if heap.flags == DELETED_FLAGS]
    first = numbers[0] if numbers else NO_PAGE
    index = index_page(2 * table + 1, table, numbers[0] if numbers else candidate, first, entries)
    return {2 * table + 1: index, **data}


def database(tables: Sequence[Sequence[Heap]]) -> bytes:
    pages, candidates, end = allocate([len(heaps) for heaps in tables])
    ordered = [number for numbers in pages for number in numbers]
    sequences = {number: position for position, number in enumerate(ordered, 2)}
    pointers = [(table, candidates[table], 2 * table + 1, (numbers or [2 * table + 1])[-1]) for table, numbers in enumerate(pages)]
    built = {
        0: header_page(max(candidates) + 1, len(ordered) + 2, pointers),
        **{
            number: page
            for table, heaps in enumerate(tables)
            for number, page in table_pages(table, heaps, pages[table], candidates[table], sequences).items()
        },
    }
    return b"".join(built.get(number, bytes(PAGE_SIZE)) for number in range(end))
