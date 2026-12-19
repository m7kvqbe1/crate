import struct
from collections.abc import Callable
from dataclasses import replace

import fake_devicesql as devicesql
import fake_pdb
import pytest
from fake_pdb import Album, DeviceAudio, DevicePlaylist, DeviceTrack, Library, Named

from crate.device import verify

PAGE = devicesql.PAGE_SIZE
DATE = "2026-12-15"


def device_track(number: int, title: str, artist: str) -> DeviceTrack:
    path = f"/Contents/{artist}/Album/{title}.mp3"
    return DeviceTrack(
        id=number,
        title=title,
        audio=DeviceAudio(path, "MP3", 44100, 16, 320, 300.0, 9_000_000 + number),
        artist_id=1 if artist == "Royksopp" else 2,
        album_id=1,
        genre_id=1,
        key_id=number,
        artwork_id=fake_pdb.ARTWORK_ID,
        tempo=12000,
        comment="E8 · vocal",
        added=DATE,
        exported=DATE,
        analyze_path=f"/PIONEER/USBANLZ/{verify.anlz_folder(path)}/ANLZ0000.DAT",
    )


TRACKS = (device_track(1, "Café", "Royksopp"), device_track(2, "Da Funk", "Daft Punk"), device_track(3, "Intro", "Daft Punk"))
LIBRARY = Library(
    date=DATE,
    tracks=TRACKS,
    artists=(Named(1, "Röyksopp"), Named(2, "Daft Punk")),
    albums=(Album(1, "Homework", 2),),
    genres=(Named(1, "House"),),
    keys=tuple(Named(number, name) for number, name in enumerate(fake_pdb.KEY_NAMES, 1)),
    artwork=(Named(fake_pdb.ARTWORK_ID, fake_pdb.ARTWORK_PATH),),
    playlists=(
        DevicePlaylist(1, 0, "Crate", True),
        DevicePlaylist(2, 1, "Mix", True),
        DevicePlaylist(3, 2, "120–123 BPM", False, (3, 1, 2)),
    ),
)


@pytest.fixture(scope="module")
def data() -> bytes:
    return fake_pdb.export(LIBRARY)


def patched(data: bytes, at: int, layout: str, *values: int) -> bytes:
    buffer = bytearray(data)
    struct.pack_into(layout, buffer, at, *values)
    return bytes(buffer)


def page_replaced(data: bytes, page: int, content: bytes) -> bytes:
    return data[: page * PAGE] + content + data[(page + 1) * PAGE :]


def header_word(data: bytes, table: int, field: int) -> int:
    return struct.unpack_from("<I", data, 0x1C + 16 * table + 4 * field)[0]


def unaligned_title(data: bytes) -> bytes:
    row = verify.rows(data, 2)[0]
    slot_at = row.start + 0x5E + 2 * 17
    title_at = row.start + struct.unpack_from("<H", data, slot_at)[0]
    moved = row.size - 14
    buffer = bytearray(patched(data, slot_at, "<H", moved))
    buffer[row.start + moved : row.start + moved + 12] = data[title_at : title_at + 12]
    return bytes(buffer)


def short_track_row(data: bytes) -> bytes:
    tiny = DeviceTrack(1, "A", DeviceAudio("/Contents/A/B/a.mp3", "MP3", 44100, 16, 320, 1.0, 10))
    row = fake_pdb.track_row(tiny, 0)
    strings_end = verify.string_end(row, struct.unpack_from("<H", row, 0x5E + 2 * 20)[0])
    rows = [row[: devicesql.padded(strings_end)], *(fake_pdb.track_row(track, slot) for slot, track in enumerate(TRACKS[1:], 1))]
    candidate = header_word(data, 0, 1)
    return page_replaced(data, 2, devicesql.data_page(2, 0, candidate, 2, devicesql.last_row(rows)))


def shifted_rows(data: bytes) -> bytes:
    rows = [fake_pdb.track_row(track, 5) for track in TRACKS]
    return page_replaced(data, 2, devicesql.data_page(2, 0, header_word(data, 0, 1), 2, devicesql.last_row(rows)))


def template_ring(data: bytes) -> bytes:
    return page_replaced(data, 40, devicesql.data_page(40, 19, header_word(data, 19, 1), 2, fake_pdb.ring(0, DATE)))


def missing_track_count(data: bytes) -> bytes:
    return page_replaced(data, 40, devicesql.data_page(40, 19, header_word(data, 19, 1), 2, fake_pdb.ring(2, DATE)))


def misplaced_analysis(data: bytes) -> bytes:
    wrong = replace(TRACKS[0], analyze_path=TRACKS[1].analyze_path)
    return fake_pdb.export(replace(LIBRARY, tracks=(wrong, *TRACKS[1:])))


def sequence_of(data: bytes, page: int) -> int:
    return struct.unpack_from("<I", data, page * PAGE + 0x10)[0]


MUTATIONS: dict[str, tuple[Callable[[bytes], bytes], str]] = {
    "unaligned UTF-16 string": (unaligned_title, "is not 4-byte aligned"),
    "chain that never reaches its candidate": (lambda data: patched(data, 2 * PAGE + 0x0C, "<I", 3), "ends at 3 instead of its candidate"),
    "header naming another candidate": (
        lambda data: patched(data, 0x1C + 4, "<I", header_word(data, 0, 1) + 7),
        "instead of its candidate",
    ),
    "chain that loops": (lambda data: patched(data, PAGE + 0x0C, "<I", 1), "never reaches its last page"),
    "shared candidate": (lambda data: patched(data, 0x1C + 16 + 4, "<I", header_word(data, 0, 1)), "shares candidate"),
    "candidate inside a chain": (lambda data: patched(data, 0x1C + 16 * 4 + 4, "<I", 2), "is in a chain"),
    "header sequence equal to a page's": (lambda data: patched(data, 0x14, "<I", sequence_of(data, 2)), "not below the header's"),
    "template-only table 19": (template_ring, "table 19 holds [0] but there are 3 tracks"),
    "table 19 behind the track count": (missing_track_count, "table 19 holds [2] but there are 3 tracks"),
    "short track row": (short_track_row, "track row is"),
    "index shift not slot times 0x20": (shifted_rows, "index shift"),
    "wrong free size": (lambda data: patched(data, 2 * PAGE + 0x1C, "<H", 100), "bytes are free"),
    "wrong transaction count": (lambda data: patched(data, 2 * PAGE + 0x20, "<H", 2), "transaction words"),
    "analysis folder for another file": (misplaced_analysis, "does not match the folder"),
    "next unused page too low": (lambda data: patched(data, 0x0C, "<I", 41), "next unused page"),
}


def test_passes_a_fresh_export(data: bytes) -> None:
    assert verify.problems(data) == []


def test_passes_an_empty_export() -> None:
    assert verify.problems(fake_pdb.export(Library(date=DATE))) == []


def test_passes_a_wrapped_property_ring_over_several_track_pages() -> None:
    tracks = tuple(device_track(number, f"Tune {number}", "Daft Punk") for number in range(1, 151))
    data = fake_pdb.export(replace(LIBRARY, tracks=tracks, playlists=()))
    assert verify.problems(data) == []
    assert [track.id for track in verify.tracks(data)] == list(range(1, 151))


@pytest.mark.parametrize("mutation", MUTATIONS)
def test_catches_broken_copies(data: bytes, mutation: str) -> None:
    breaking, expected = MUTATIONS[mutation]
    found = verify.problems(breaking(data))
    assert any(expected in problem for problem in found), found


def test_insists_on_keys_and_artwork_when_there_are_tracks() -> None:
    data = fake_pdb.export(replace(LIBRARY, keys=(), artwork=()))
    assert verify.problems(data, strict=False) == []
    assert verify.problems(data) == ["table 5 is empty while there are tracks", "table 13 is empty while there are tracks"]


def test_reports_unreadable_files_instead_of_failing() -> None:
    assert verify.problems(b"\x00" * 100) == ["file length is not a whole number of pages"]
    assert verify.problems(bytes(PAGE)) == [
        "page size is not 4096",
        "there are not 20 tables",
        "tables are out of order",
        "next unused page is not one past the last candidate",
    ]


def test_reads_back_what_was_written(data: bytes) -> None:
    assert [(track.id, track.title, track.file_path, track.artist_id, track.key_id, track.file_type) for track in verify.tracks(data)] == [
        (1, "Café", "/Contents/Royksopp/Album/Café.mp3", 1, 1, 1),
        (2, "Da Funk", "/Contents/Daft Punk/Album/Da Funk.mp3", 2, 2, 1),
        (3, "Intro", "/Contents/Daft Punk/Album/Intro.mp3", 2, 3, 1),
    ]
    assert verify.names(data, verify.ARTISTS) == {1: "Röyksopp", 2: "Daft Punk"}
    assert verify.names(data, verify.ALBUMS) == {1: "Homework"}
    assert verify.names(data, verify.KEYS)[8] == "8A"
    assert verify.names(data, verify.ARTWORK) == {1: fake_pdb.ARTWORK_PATH}
    assert [(row.id, row.parent_id, row.sort_order, row.is_folder, row.name) for row in verify.playlist_tree(data)] == [
        (1, 0, 0, True, "Crate"),
        (2, 1, 0, True, "Mix"),
        (3, 2, 0, False, "120–123 BPM"),
    ]
    assert verify.playlist_entries(data) == [(1, 3, 3), (2, 1, 3), (3, 2, 3)]


@pytest.mark.parametrize(
    ("file_path", "folder"),
    [("/Contents/ARTISTTEST1/ALBUMTEST1/TITLETEST1.mp3", "P051/0001D603"), ("/Contents/Artist/🚀.flac", "P074/00012258")],
)
def test_hashes_analysis_folders_on_its_own(file_path: str, folder: str) -> None:
    assert verify.anlz_folder(file_path) == folder
