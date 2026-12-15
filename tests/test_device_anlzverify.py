import struct
from collections.abc import Callable
from dataclasses import replace

import pytest

from crate_sort.device import anlz, anlzverify
from crate_sort.device.model import Beat, DeviceAnalysis, Waveforms

FILE_PATH = "/Contents/Röyksopp/Melody AM/Eple.mp3"
WAVEFORMS = Waveforms(
    preview=bytes([0xA2, 0x19, 0x18]) * 133 + b"\x02", tiny=bytes(range(1, 16)) * 6 + b"\x01" * 10, detail=bytes(range(256)) * 3
)
BEATS = (Beat(3, 12450, 69), Beat(4, 12450, 551), Beat(1, 12460, 1033), Beat(2, 12460, 1515))
ANALYSIS = DeviceAnalysis(FILE_PATH, BEATS, WAVEFORMS, frames=11268)
REKORDBOX_EXTRAS = anlz.section(b"PQT2", bytes(44)) + anlz.section(b"PWV5", struct.pack(">3I", 2, 0, 0x00960305))


def files(analysis: DeviceAnalysis = ANALYSIS) -> tuple[bytes, bytes]:
    return anlz.dat(analysis), anlz.ext(analysis)


def appended(data: bytes, extra: bytes) -> bytes:
    body = data[0x1C:] + extra
    return data[:8] + struct.pack(">I", 0x1C + len(body)) + data[12:0x1C] + body


def section_at(data: bytes, fourcc: bytes, which: int = 0) -> int:
    at = -1
    for _ in range(which + 1):
        at = data.index(fourcc, at + 1)
    return at


def patched(data: bytes, at: int, layout: str, *values: int) -> bytes:
    buffer = bytearray(data)
    struct.pack_into(layout, buffer, at, *values)
    return bytes(buffer)


def swapped_cue_lists(data: bytes) -> bytes:
    first, second = section_at(data, b"PCOB"), section_at(data, b"PCOB", 1)
    return data[:first] + data[second : second + 24] + data[first : first + 24] + data[second + 24 :]


def with_waveforms(**changes: bytes) -> tuple[bytes, bytes]:
    return files(replace(ANALYSIS, waveforms=replace(WAVEFORMS, **changes)))


def with_beats(*beats: Beat) -> tuple[bytes, bytes]:
    return files(replace(ANALYSIS, beats=beats))


Mutation = Callable[[], tuple[bytes, bytes]]
MUTATIONS: dict[str, tuple[Mutation, str]] = {
    "PPTH naming another file": (lambda: files(replace(ANALYSIS, path="/Contents/A/B/other.mp3")), "PPTH is '/Contents/A/B/other.mp3'"),
    "DAT and EXT naming different files": (
        lambda: (anlz.dat(ANALYSIS), anlz.ext(replace(ANALYSIS, path="/x.mp3"))),
        "EXT: PPTH is '/x.mp3'",
    ),
    "file length that disagrees with the header": (lambda: (anlz.dat(ANALYSIS)[:-4], anlz.ext(ANALYSIS)), "DAT: header says"),
    "wrong magic": (lambda: (b"PMAX" + anlz.dat(ANALYSIS)[4:], anlz.ext(ANALYSIS)), "DAT: not a PMAI file"),
    "header words that are not rekordbox's": (lambda: (patched(anlz.dat(ANALYSIS), 12, ">I", 2), anlz.ext(ANALYSIS)), "header words"),
    "sections out of order": (lambda: (swapped_sections(anlz.dat(ANALYSIS)), anlz.ext(ANALYSIS)), "DAT: sections are"),
    "extra section in a strict check": (lambda: (anlz.dat(ANALYSIS), appended(anlz.ext(ANALYSIS), REKORDBOX_EXTRAS)), "EXT: sections are"),
    "section that overruns the file": (lambda: (patched(anlz.dat(ANALYSIS), 0x1C + 8, ">I", 10**6), anlz.ext(ANALYSIS)), "lengths"),
    "short PVBR": (
        lambda: (anlz.anlz_file([anlz.path_section(FILE_PATH), anlz.section(b"PVBR", bytes(4), bytes(1000))]), anlz.ext(ANALYSIS)),
        "PVBR is 1016 bytes",
    ),
    "grid count that disagrees with its beats": (
        lambda: (patched(anlz.dat(ANALYSIS), section_at(anlz.dat(ANALYSIS), b"PQTZ") + 20, ">I", 9), anlz.ext(ANALYSIS)),
        "PQTZ header",
    ),
    "beat number above 4": (lambda: with_beats(Beat(5, 12000, 10)), "outside 1-4"),
    "beats that skip a number": (lambda: with_beats(Beat(1, 12000, 10), Beat(3, 12000, 510)), "count 1-4 in turn"),
    "beat with no tempo": (lambda: with_beats(Beat(1, 0, 10)), "no tempo"),
    "beat times that fall back": (lambda: with_beats(Beat(1, 12000, 510), Beat(2, 12000, 10)), "do not rise"),
    "PWAV column below the floor": (lambda: with_waveforms(preview=b"\x01" * 400), "PWAV heights 1-1 fall outside 2-25"),
    "PWAV column above 25": (lambda: with_waveforms(preview=b"\x1a" * 400), "PWAV heights 26-26 fall outside 2-25"),
    "PWAV whiteness above 5": (lambda: with_waveforms(preview=b"\xc5" * 400), "PWAV whiteness reaches 6"),
    "PWAV with 399 columns": (lambda: with_waveforms(preview=b"\x05" * 399), "PWAV header (399"),
    "zero PWV2 column": (lambda: with_waveforms(tiny=b"\x00" + b"\x05" * 99), "PWV2 heights 0-5 fall outside 1-15"),
    "PWV2 column above 15": (lambda: with_waveforms(tiny=b"\x10" * 100), "PWV2 heights 16-16 fall outside 1-15"),
    "PWV2 with whiteness": (lambda: with_waveforms(tiny=b"\x25" * 100), "PWV2 whiteness reaches 1"),
    "empty PWV3": (lambda: with_waveforms(detail=b""), "PWV3 has no columns"),
    "PWV3 count that disagrees with its columns": (
        lambda: (anlz.dat(ANALYSIS), patched(anlz.ext(ANALYSIS), section_at(anlz.ext(ANALYSIS), b"PWV3") + 16, ">I", 5)),
        "PWV3 header",
    ),
    "memory cues before hot cues": (lambda: (swapped_cue_lists(anlz.dat(ANALYSIS)), anlz.ext(ANALYSIS)), "hot then memory"),
    "empty cue list without the memory marker": (
        lambda: (patched(anlz.dat(ANALYSIS), section_at(anlz.dat(ANALYSIS), b"PCOB") + 20, ">I", 0), anlz.ext(ANALYSIS)),
        "PCOB header",
    ),
}


def swapped_sections(data: bytes) -> bytes:
    pwav, pwv2 = section_at(data, b"PWAV"), section_at(data, b"PWV2")
    return data[:pwav] + data[pwv2 : pwv2 + 120] + data[pwav:pwv2] + data[pwv2 + 120 :]


def test_reads_back_what_was_written() -> None:
    dat, ext = (anlzverify.parse(data) for data in files())
    assert (anlzverify.path(dat), anlzverify.path(ext)) == (FILE_PATH, FILE_PATH)
    assert anlzverify.vbr(dat) == anlzverify.Vbr(tuple([0] * 400), 11268 * 1152)
    assert anlzverify.beats(dat) == [(3, 12450, 69), (4, 12450, 551), (1, 12460, 1033), (2, 12460, 1515)]
    assert anlzverify.columns(dat, "PWAV") == WAVEFORMS.preview
    assert anlzverify.columns(dat, "PWV2") == WAVEFORMS.tiny
    assert anlzverify.columns(ext, "PWV3") == WAVEFORMS.detail
    assert [section.kind for section in ext.sections] == ["PPTH", "PWV3", "PCOB", "PCOB", "PCO2", "PCO2"]


def test_splits_waveform_bytes_into_heights_and_whiteness() -> None:
    assert anlzverify.heights(b"\xa2\x1f\xff") == [2, 31, 31]
    assert anlzverify.whiteness(b"\xa2\x1f\xff") == [5, 0, 7]


def test_passes_fresh_files() -> None:
    assert anlzverify.problems(*files(), FILE_PATH) == []


def test_passes_an_empty_grid_and_a_pcm_vbr_section() -> None:
    assert anlzverify.problems(*files(replace(ANALYSIS, beats=(), frames=0)), FILE_PATH) == []


def test_insists_both_files_name_the_same_audio() -> None:
    assert anlzverify.problems(anlz.dat(ANALYSIS), anlz.ext(replace(ANALYSIS, path="/x.mp3"))) == ["DAT and EXT name different files"]


def test_accepts_rekordbox_extra_sections_when_not_strict() -> None:
    dat, ext = anlz.dat(ANALYSIS), appended(anlz.ext(ANALYSIS), REKORDBOX_EXTRAS)
    assert anlzverify.problems(dat, ext, FILE_PATH, strict=False) == []
    assert anlzverify.problems(dat, ext, FILE_PATH) != []


@pytest.mark.parametrize("mutation", MUTATIONS)
def test_catches_broken_files(mutation: str) -> None:
    breaking, expected = MUTATIONS[mutation]
    found = anlzverify.problems(*breaking(), FILE_PATH)
    assert any(expected in problem for problem in found), found


@pytest.mark.parametrize("data", [b"", b"PMAI", bytes(64), b"PMAI" + struct.pack(">II", 0x1C, 40) + bytes(32)])
def test_reports_unreadable_files_instead_of_failing(data: bytes) -> None:
    found = anlzverify.problems(data, anlz.ext(ANALYSIS), FILE_PATH)
    assert found and all(problem.startswith("DAT: ") for problem in found)
