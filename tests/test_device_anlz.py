import struct
from pathlib import Path

import pytest

from crate_sort.device import anlz, paths
from crate_sort.device.model import Beat, DeviceAnalysis, Waveforms

FILE_PATH = "/Contents/Daft Punk/Homework/Da Funk.mp3"
WAVEFORMS = Waveforms(preview=bytes([0xA2]) * 400, tiny=bytes([7]) * 100, detail=bytes(range(32)) * 10)
BEATS = (Beat(1, 12000, 25), Beat(2, 12000, 525), Beat(3, 12050, 1023))
ANALYSIS = DeviceAnalysis(FILE_PATH, BEATS, WAVEFORMS, frames=6601)
PATH_BYTES = 2 * (len(FILE_PATH) + 1)


def sections(data: bytes) -> list[tuple[bytes, int, int, bytes]]:
    found, at = [], 0x1C
    while at < len(data):
        head, size = struct.unpack_from(">II", data, at + 4)
        found.append((data[at : at + 4], head, size, data[at : at + size]))
        at += size
    return found


def headers(data: bytes) -> list[tuple[bytes, int, int]]:
    return [(fourcc, head, size) for fourcc, head, size, _ in sections(data)]


def section_bytes(data: bytes, fourcc: bytes, which: int = 0) -> bytes:
    return [raw for kind, _, _, raw in sections(data) if kind == fourcc][which]


@pytest.mark.parametrize("encode", [anlz.dat, anlz.ext])
def test_files_start_with_rekordbox_pmai_header(encode) -> None:
    data = encode(ANALYSIS)
    assert data[:4] == b"PMAI"
    assert struct.unpack_from(">6I", data, 4) == (0x1C, len(data), 1, 0x10000, 0x10000, 0)


def test_dat_holds_rekordbox_sections_in_order() -> None:
    assert headers(anlz.dat(ANALYSIS)) == [
        (b"PPTH", 16, 16 + PATH_BYTES),
        (b"PVBR", 16, 1620),
        (b"PQTZ", 24, 24 + 8 * len(BEATS)),
        (b"PWAV", 20, 420),
        (b"PWV2", 20, 120),
        (b"PCOB", 24, 24),
        (b"PCOB", 24, 24),
    ]


def test_ext_holds_rekordbox_sections_in_order() -> None:
    assert headers(anlz.ext(ANALYSIS)) == [
        (b"PPTH", 16, 16 + PATH_BYTES),
        (b"PWV3", 24, 24 + len(WAVEFORMS.detail)),
        (b"PCOB", 24, 24),
        (b"PCOB", 24, 24),
        (b"PCO2", 20, 20),
        (b"PCO2", 20, 20),
    ]


@pytest.mark.parametrize("encode", [anlz.dat, anlz.ext])
def test_path_is_the_utf16_file_path_with_a_terminator(encode) -> None:
    raw = section_bytes(encode(ANALYSIS), b"PPTH")
    assert struct.unpack_from(">I", raw, 12) == (PATH_BYTES,)
    assert raw[16:] == FILE_PATH.encode("utf-16-be") + b"\0\0"


def test_path_keeps_surrogate_pairs() -> None:
    raw = anlz.path_section("/Contents/A/🚀.mp3")
    assert raw[16:] == "/Contents/A/🚀.mp3\0".encode("utf-16-be")
    assert struct.unpack_from(">I", raw, 12) == (2 * 19,)


@pytest.mark.parametrize(("frames", "trailer"), [(6601, 7_604_352), (0, 0)])
def test_vbr_section_carries_the_frame_count_trailer(frames: int, trailer: int) -> None:
    raw = anlz.vbr_section(frames)
    assert struct.unpack_from(">I", raw, 12) == (0,)
    assert raw[16:1616] == bytes(1600)
    assert struct.unpack_from(">I", raw, 1616) == (trailer,)


def test_grid_section_lists_beats_big_endian() -> None:
    raw = anlz.grid_section(BEATS)
    assert struct.unpack_from(">3I", raw, 12) == (0, 0x00080000, 3)
    assert list(struct.iter_unpack(">HHI", raw[24:])) == [(1, 12000, 25), (2, 12000, 525), (3, 12050, 1023)]


def test_grid_section_without_beats_is_rekordbox_empty_grid() -> None:
    assert anlz.grid_section(()) == bytes.fromhex("5051545a 00000018 00000018 00000000 00080000 00000000")


@pytest.mark.parametrize(("fourcc", "columns"), [(b"PWAV", WAVEFORMS.preview), (b"PWV2", WAVEFORMS.tiny)])
def test_preview_sections_count_their_columns(fourcc: bytes, columns: bytes) -> None:
    raw = anlz.preview_section(fourcc, columns)
    assert struct.unpack_from(">II", raw, 12) == (len(columns), 0x00010000)
    assert raw[20:] == columns


def test_detail_section_has_one_byte_per_column_at_150_per_second() -> None:
    raw = anlz.detail_section(WAVEFORMS.detail)
    assert struct.unpack_from(">3I", raw, 12) == (1, 320, 0x00960000)
    assert raw[24:] == WAVEFORMS.detail


@pytest.mark.parametrize(
    ("encode", "fourcc", "which", "expected"),
    [
        (anlz.dat, b"PCOB", 0, "50434f42 00000018 00000018 00000001 00000000 ffffffff"),
        (anlz.dat, b"PCOB", 1, "50434f42 00000018 00000018 00000000 00000000 ffffffff"),
        (anlz.ext, b"PCOB", 0, "50434f42 00000018 00000018 00000001 00000000 ffffffff"),
        (anlz.ext, b"PCOB", 1, "50434f42 00000018 00000018 00000000 00000000 ffffffff"),
        (anlz.ext, b"PCO2", 0, "50434f32 00000014 00000014 00000001 00000000"),
        (anlz.ext, b"PCO2", 1, "50434f32 00000014 00000014 00000000 00000000"),
    ],
)
def test_cue_lists_are_rekordbox_empty_hot_then_memory_lists(encode, fourcc: bytes, which: int, expected: str) -> None:
    assert section_bytes(encode(ANALYSIS), fourcc, which) == bytes.fromhex(expected)


def test_writes_both_files_where_the_deck_looks_for_them(tmp_path: Path) -> None:
    dat_path, ext_path = anlz.write(tmp_path, ANALYSIS)
    assert dat_path == tmp_path / paths.analyze_path(FILE_PATH).lstrip("/")
    assert ext_path == dat_path.with_name("ANLZ0000.EXT")
    assert (dat_path.read_bytes(), ext_path.read_bytes()) == (anlz.dat(ANALYSIS), anlz.ext(ANALYSIS))
    assert sorted(item.name for item in dat_path.parent.iterdir()) == ["ANLZ0000.DAT", "ANLZ0000.EXT"]


def test_rewrites_files_in_place(tmp_path: Path) -> None:
    anlz.write(tmp_path, ANALYSIS)
    dat_path, _ = anlz.write(tmp_path, DeviceAnalysis(FILE_PATH, (), WAVEFORMS))
    assert headers(dat_path.read_bytes())[2] == (b"PQTZ", 24, 24)
