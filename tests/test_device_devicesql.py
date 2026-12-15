import struct

import pytest

from crate_sort.device import devicesql
from crate_sort.device.devicesql import PAGE_SIZE, Heap


def u16(data: bytes, at: int) -> int:
    return struct.unpack_from("<H", data, at)[0]


def u32(data: bytes, at: int) -> int:
    return struct.unpack_from("<I", data, at)[0]


@pytest.mark.parametrize(
    ("text", "encoded"),
    [
        ("", b"\x03"),
        ("foo", b"\x09foo"),
        ("a" * 126, b"\xff" + b"a" * 126),
        ("a" * 127, b"\x40\x83\x00\x00" + b"a" * 127),
        ("Café", b"\x90\x0c\x00\x00" + "Café".encode("utf-16-le")),
        ("￺GENRE￻", bytes.fromhex("90120000faff470045004e0052004500fbff")),
    ],
)
def test_encodes_short_long_and_utf16_strings(text: str, encoded: bytes) -> None:
    assert devicesql.string(text) == encoded


def test_aligns_long_strings_to_four_bytes() -> None:
    offsets, body = devicesql.strings_at(6, ["ab", "Café", ""])
    assert offsets == [6, 12, 24]
    assert body == b"\x07ab" + bytes(3) + devicesql.string("Café") + b"\x03"


def test_pads_named_rows_to_four_bytes() -> None:
    assert devicesql.named_row(struct.pack("<I", 7), "House") == b"\x07\x00\x00\x00\x0dHouse" + bytes(2)


def heap(count: int, size: int = 8) -> Heap:
    return devicesql.every_row([bytes([slot]) * size for slot in range(count)])


def test_accounts_for_rows_and_their_footer() -> None:
    page = devicesql.data_page(14, 6, 42, 2, heap(17))
    assert len(page) == PAGE_SIZE
    assert (u32(page, 0x04), u32(page, 0x08), u32(page, 0x0C), u32(page, 0x10)) == (14, 6, 42, 2)
    assert (u32(page, 0x18) & 0x1FFF, u32(page, 0x18) >> 13 & 0x7FF, page[0x1B]) == (17, 17, 0x24)
    assert (u16(page, 0x1C), u16(page, 0x1E)) == (PAGE_SIZE - 0x28 - 17 * 8 - (2 * 4 + 17 * 2), 17 * 8)
    assert (u16(page, 0x20), u16(page, 0x22)) == (17, 0)
    assert [u16(page, PAGE_SIZE - 6 - 2 * row) for row in range(16)] == [8 * row for row in range(16)]
    assert (u16(page, PAGE_SIZE - 4), u16(page, PAGE_SIZE - 2)) == (0xFFFF, 0xFFFF)
    second = PAGE_SIZE - 0x24
    assert (u16(page, second - 6), u16(page, second - 4), u16(page, second - 2)) == (128, 1, 1)
    assert page[0x28 + 8 * 16 : 0x28 + 8 * 17] == bytes([16]) * 8


def test_marks_only_the_last_row_as_the_transaction() -> None:
    page = devicesql.data_page(2, 0, 43, 2, devicesql.last_row([bytes(4)] * 18))
    assert (u16(page, 0x20), u16(page, 0x22)) == (1, 17)
    assert (u16(page, PAGE_SIZE - 2), u16(page, PAGE_SIZE - 0x24 - 2)) == (0, 0b10)


def test_flags_pages_with_deleted_rows() -> None:
    ring = Heap((bytes(4), bytes(4)), (False, True), (True, True))
    page = devicesql.data_page(40, 19, 41, 2, ring)
    assert (page[0x1B], u32(page, 0x18) & 0x1FFF, u32(page, 0x18) >> 13 & 0x7FF) == (0x34, 2, 1)
    assert (u16(page, 0x20), u16(page, 0x22)) == (2, 0)


@pytest.mark.parametrize(
    ("count", "size", "pages"),
    [(300, 4, [255, 45]), (40, 200, [20, 20]), (3, 100, [3])],
)
def test_moves_rows_that_do_not_fit_onto_the_next_page(count: int, size: int, pages: list[int]) -> None:
    built = devicesql.paginate(list(range(count)), lambda item, slot: struct.pack("<HH", item, slot).ljust(size, b"\0"))
    assert [len(page) for page in built] == pages
    assert all(struct.unpack_from("<H", row, 2)[0] == slot for page in built for slot, row in enumerate(page))
    assert [struct.unpack_from("<H", row)[0] for page in built for row in page] == list(range(count))


def test_allocates_index_pages_first_pages_overflow_and_candidates() -> None:
    counts = [3, 0, 1, *[0] * 16, 2]
    pages, candidates, end = devicesql.allocate(counts)
    assert pages[0] == [2, 41, 42]
    assert pages[2] == [6]
    assert pages[19] == [40, 43]
    assert pages[1] == []
    assert (candidates[0], candidates[2], candidates[19]) == (44, 45, 46)
    assert candidates[1] == 4
    assert end == 44


def test_lays_out_an_empty_database() -> None:
    data = devicesql.database([[] for _ in range(20)])
    assert len(data) == 41 * PAGE_SIZE
    assert [u32(data, at) for at in range(0, 0x1C, 4)] == [0, PAGE_SIZE, 20, 41, 5, 2, 0]
    assert struct.unpack_from("<4I", data, 0x1C + 16 * 5) == (5, 12, 11, 11)
    index = data[11 * PAGE_SIZE : 12 * PAGE_SIZE]
    assert (u32(index, 0x0C), index[0x1B], u32(index, 0x28), u32(index, 0x2C)) == (12, 0x64, 11, 0x03FFFFFF)
    assert not any(data[12 * PAGE_SIZE : 13 * PAGE_SIZE])


def test_chains_each_table_to_its_own_candidate() -> None:
    tables: list[list[Heap]] = [[] for _ in range(20)]
    tables[0] = [heap(10), heap(10)]
    tables[19] = [Heap((bytes(4), bytes(4)), (False, True), (True, True))]
    data = devicesql.database(tables)
    header = [struct.unpack_from("<4I", data, 0x1C + 16 * table) for table in range(20)]
    assert header[0] == (0, 42, 1, 41)
    assert header[19] == (19, 43, 39, 40)
    assert [u32(data, page * PAGE_SIZE + 0x0C) for page in (1, 2, 41)] == [2, 41, 42]
    assert u32(data, 0x0C) == 44
    sequences = [u32(data, page * PAGE_SIZE + 0x10) for page in range(1, len(data) // PAGE_SIZE)]
    assert u32(data, 0x14) == max(sequences) + 1
    ring_index = data[39 * PAGE_SIZE : 40 * PAGE_SIZE]
    assert (u16(ring_index, 0x26), u16(ring_index, 0x38), u32(ring_index, 0x3C), u32(ring_index, 0x40)) == (1, 1, 40 << 3, 0x1FFFFFF8)
    tracks_index = data[PAGE_SIZE : 2 * PAGE_SIZE]
    assert (u16(tracks_index, 0x38), u32(tracks_index, 0x3C)) == (0, 0x1FFFFFF8)
