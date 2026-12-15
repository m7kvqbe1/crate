import hashlib
import json
import struct
import subprocess
from pathlib import Path

import pytest

from crate_sort.device import devicesql, pdb
from crate_sort.device.model import Album, DeviceAudio, DevicePlaylist, DeviceTrack, Library, Named
from crate_sort.device.pdb import Table

PAGE = devicesql.PAGE_SIZE
REKORDBOX_EMPTY_EXPORT_PAGES = {
    1: "d92a867a552adb90714190a815aeda679d6ffba9",
    13: "b09e95d11a7f0aa3f4cff64c957da80e383cb3cf",
    14: "b6c3453cc2e586392c8193e3178cfe06c65b0ba0",
    33: "e3ba3e5a8e5e8b18faea80ac57257c0a8ccc821b",
    34: "90563b3d0a2c124a93acadb9acc381814667519c",
    35: "108683c587ca4f0ab66bf77dfc588515e47ec843",
    36: "f845e333b4fe3fd6b8ab938f705df9caa3133ed5",
    37: "4c2e802a04475511f49ecac4f3b20b5da23da0ae",
    38: "c852c226828892c91df9f75a336644999ce8d09a",
    39: "733f372798d8642e5a6eca9fcc8f878b8d7f9d52",
    40: "f7c63768ebfcbe6f1c7bc34e1b6881cd5e18d6e0",
}
AUDIO = DeviceAudio("/Contents/Royksopp/Melody A.M/Royksopp - Eple.aiff", "AIFF", 44100, 16, 1411, 220.4, 38_000_000)
TRACK = DeviceTrack(
    id=7,
    title="Eplé",
    audio=AUDIO,
    artist_id=3,
    album_id=4,
    genre_id=5,
    key_id=20,
    artwork_id=1,
    tempo=12150,
    year=2001,
    colour=3,
    comment="E8 · vocal",
    added="2020-05-01",
    exported="2026-12-15",
    analyze_path="/PIONEER/USBANLZ/P05A/00012345/ANLZ0000.DAT",
)


def text_at(row: bytes, at: int) -> str:
    kind = row[at]
    if kind & 1:
        return row[at + 1 : at + (kind >> 1)].decode("ascii")
    length = struct.unpack_from("<H", row, at + 1)[0]
    return row[at + 4 : at + length].decode("utf-16-le" if kind == 0x90 else "ascii")


def digest(page: bytes) -> str:
    return hashlib.sha1(page).hexdigest()


@pytest.mark.parametrize(
    ("table", "index", "next_page", "sequence"),
    [(Table.COLOURS, 14, 42, 2), (Table.COLUMNS, 34, 43, 3), (Table.MENU, 36, 44, 4), (Table.SORT, 38, 45, 5)],
)
def test_writes_the_fixed_tables_byte_for_byte_as_rekordbox_does(table: Table, index: int, next_page: int, sequence: int) -> None:
    rows = pdb.table_rows(Library(date="2022-02-02"))[table]
    page = devicesql.data_page(index, table, next_page, sequence, pdb.shape(table)(rows[0]))
    assert digest(page) == REKORDBOX_EMPTY_EXPORT_PAGES[index]


def test_writes_the_empty_property_ring_as_rekordbox_does() -> None:
    page = devicesql.data_page(40, Table.PROPERTY, 41, 1, pdb.ring(0, "2022-02-02"))
    assert digest(page) == REKORDBOX_EMPTY_EXPORT_PAGES[40]


@pytest.mark.parametrize(
    ("index", "table", "next_page", "first"),
    [(1, 0, 2, devicesql.NO_PAGE), (13, 6, 14, 14), (33, 16, 34, 34), (35, 17, 36, 36), (37, 18, 38, 38), (39, 19, 40, 40)],
)
def test_writes_index_pages_as_rekordbox_does(index: int, table: int, next_page: int, first: int) -> None:
    assert digest(devicesql.index_page(index, table, next_page, first, [])) == REKORDBOX_EMPTY_EXPORT_PAGES[index]


@pytest.mark.parametrize(
    ("count", "slots", "live", "marked"),
    [
        (0, 1, 0, [0]),
        (1, 2, 1, [0, 1]),
        (6, 7, 6, [5, 6]),
        (95, 96, 95, [94, 95]),
        (96, 96, 0, [0, 95]),
        (97, 96, 1, [0, 1]),
        (3886, 96, 0, [0, 1]),
    ],
)
def test_keeps_the_track_count_in_a_ring_of_property_rows(count: int, slots: int, live: int, marked: list[int]) -> None:
    heap = pdb.ring(count, "2026-12-15")
    ids = [struct.unpack_from("<I", row, 4)[0] for row in heap.rows]
    assert len(heap.rows) == slots
    assert ids[live] == count
    assert ids[2:] == list(range(2, slots))
    assert [slot for slot, flag in enumerate(heap.present) if flag] == [live]
    assert [slot for slot, flag in enumerate(heap.transaction) if flag] == marked
    assert [struct.unpack_from("<H", row, 2)[0] for row in heap.rows] == [slot * 0x20 for slot in range(slots)]
    assert heap.flags == (0x24 if count == 0 else 0x34)
    assert len(devicesql.data_page(40, Table.PROPERTY, 41, 2, heap)) == PAGE


def test_writes_track_rows_with_rekordbox_constants() -> None:
    row = pdb.track_row(TRACK, 5)
    assert struct.unpack_from("<HHII", row) == (0x24, 5 * 0x20, 0x000C0700, 44100)
    assert struct.unpack_from("<I", row, 0x10)[0] == 38_000_000
    assert struct.unpack_from("<6I", row, 0x1C) == (1, 20, 0, 0, 0, 1411)
    assert struct.unpack_from("<5I", row, 0x38) == (12150, 5, 4, 3, 7)
    assert struct.unpack_from("<6HBBHH", row, 0x4C) == (0, 0, 2001, 16, 220, 0x29, 3, 0, 12, 3)


def test_points_every_track_string_slot_at_a_real_string() -> None:
    row = pdb.track_row(TRACK, 0)
    offsets = struct.unpack_from("<21H", row, 0x5E)
    assert [text_at(row, offset) for offset in offsets] == [
        "",
        "",
        "1",
        "1",
        "",
        "",
        "",
        "ON",
        "",
        "",
        "2020-05-01",
        "",
        "",
        "",
        "/PIONEER/USBANLZ/P05A/00012345/ANLZ0000.DAT",
        "2026-12-15",
        "E8 · vocal",
        "Eplé",
        "",
        "Royksopp - Eple.aiff",
        "/Contents/Royksopp/Melody A.M/Royksopp - Eple.aiff",
    ]
    assert all(offset % 4 == 0 for offset in offsets if row[offset] in (0x40, 0x90))


def test_pads_track_rows_past_the_shortest_a_player_accepts() -> None:
    row = pdb.track_row(DeviceTrack(1, "A", DeviceAudio("/Contents/A/B/a.mp3", "MP3", 44100, 16, 320, 1.0, 10)), 0)
    assert len(row) >= 221
    assert len(row) % 4 == 0


@pytest.mark.parametrize(("name", "offset"), [("Daft Punk", 0x0A), ("Röyksopp", 0x0C), ("x" * 127, 0x0C)])
def test_points_artist_rows_at_aligned_names(name: str, offset: int) -> None:
    row = pdb.artist_row(Named(9, name), 3)
    assert struct.unpack_from("<HHIBB", row) == (0x60, 3 * 0x20, 9, 0x03, offset)
    assert text_at(row, offset) == name
    assert len(row) == devicesql.padded(offset + len(devicesql.string(name)) + 6)


@pytest.mark.parametrize(("name", "offset"), [("Homework", 0x16), ("Melodí", 0x18)])
def test_points_album_rows_at_aligned_names(name: str, offset: int) -> None:
    row = pdb.album_row(Album(4, name, artist_id=3), 2)
    assert struct.unpack_from("<HH4IBB", row) == (0x80, 2 * 0x20, 0, 3, 4, 0, 0x03, offset)
    assert text_at(row, offset) == name


def test_names_keys_in_camelot_notation() -> None:
    assert pdb.KEY_NAMES == ("1A", "2A", "3A", "4A", "5A", "6A", "7A", "8A", "9A", "10A", "11A", "12A", *(f"{n}B" for n in range(1, 13)))
    row = pdb.key_row(Named(20, "8B"), 0)
    assert struct.unpack_from("<II", row) == (20, 20)
    assert text_at(row, 8) == "8B"


PLAYLISTS = (
    DevicePlaylist(1, 0, "Crate Sort", True),
    DevicePlaylist(2, 1, "Crates", True),
    DevicePlaylist(3, 2, "Acid", True),
    DevicePlaylist(4, 3, "Acid · 128", False, (7, 8)),
    DevicePlaylist(5, 1, "Mix", True),
    DevicePlaylist(6, 5, "120–123 BPM", False, (8,)),
)


def test_orders_playlists_among_their_siblings() -> None:
    assert pdb.sort_orders(PLAYLISTS) == [0, 0, 0, 0, 1, 0]
    row = pdb.tree_row((PLAYLISTS[3], 0), 0)
    assert struct.unpack_from("<5I", row) == (3, 0, 0, 4, 0)
    assert text_at(row, 20) == "Acid · 128"


def test_numbers_playlist_entries_from_one() -> None:
    assert pdb.entries(PLAYLISTS) == [(1, 7, 4), (2, 8, 4), (1, 8, 6)]


def numbered(count: int) -> tuple[DeviceTrack, ...]:
    return tuple(
        DeviceTrack(
            number, f"Tune {number}", DeviceAudio(f"/Contents/A/B/Tune {number}.mp3", "MP3", 44100, 16, 320, 300.0, 9_000_000), key_id=1
        )
        for number in range(1, count + 1)
    )


def test_spreads_tracks_over_pages_restarting_their_slots() -> None:
    pages = pdb.table_rows(Library(date="2026-12-15", tracks=numbered(30)))[Table.TRACKS]
    assert len(pages) > 1
    assert [struct.unpack_from("<H", page[0], 2)[0] for page in pages] == [0] * len(pages)
    assert [struct.unpack_from("<I", row, 0x48)[0] for page in pages for row in page] == list(range(1, 31))


def test_exports_every_table_from_plain_inputs() -> None:
    library = Library(
        date="2026-12-15",
        tracks=numbered(2),
        artists=(Named(1, "A"),),
        albums=(Album(1, "B", 1),),
        genres=(Named(1, "House"),),
        keys=tuple(Named(number, name) for number, name in enumerate(pdb.KEY_NAMES, 1)),
        artwork=(Named(pdb.ARTWORK_ID, pdb.ARTWORK_PATH),),
        playlists=PLAYLISTS,
    )
    data = pdb.export(library)
    pointers = [struct.unpack_from("<4I", data, 0x1C + 16 * table) for table in range(20)]
    filled = [table for table, (_, _, first, last) in enumerate(pointers) if first != last]
    assert filled == [0, 1, 2, 3, 5, 6, 7, 8, 13, 16, 17, 18, 19]
    ring = data[40 * PAGE : 41 * PAGE]
    assert (ring[0x1B], struct.unpack_from("<I", ring, 0x28 + 2 * 40 + 4)[0]) == (0x34, 2)


def test_writes_artwork_at_both_sizes(tmp_path: Path) -> None:
    written = pdb.write_artwork(tmp_path)
    assert written == [tmp_path / "PIONEER/Artwork/00001/a1.jpg", tmp_path / "PIONEER/Artwork/00001/a1_m.jpg"]
    probe = ["ffprobe", "-v", "error", "-show_entries", "stream=width,height,codec_name", "-of", "json"]
    sizes = [json.loads(subprocess.run([*probe, str(path)], check=True, capture_output=True).stdout)["streams"][0] for path in written]
    assert sizes == [{"codec_name": "mjpeg", "width": 80, "height": 80}, {"codec_name": "mjpeg", "width": 240, "height": 240}]
