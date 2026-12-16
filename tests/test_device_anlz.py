import math
import struct
import subprocess
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import audio_files
import numpy as np
import pytest

from crate import db
from crate.config import Config
from crate.device import anlz, anlzverify, media, paths, timeline
from crate.device.model import Beat, DeviceAnalysis, Waveforms
from crate.mix import analysis as mix_analysis
from crate.mix.model import Analysis, Grid, Structure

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


def grid(bpm: float = 125.0, bar_zero: float = 0.1, **changes) -> Grid:
    return replace(Grid(bpm=bpm, bar_zero=bar_zero, steady=True, residual_ms=4.0, downbeat_confidence=0.9), **changes)


def rows(beats: tuple[Beat, ...]) -> list[tuple[int, int, int]]:
    return [(beat.number, beat.tempo, beat.time) for beat in beats]


@pytest.mark.parametrize(
    "untrusted",
    [None, grid(steady=False), grid(downbeat_confidence=0.2)],
    ids=["no grid", "unsteady", "unclear downbeat"],
)
def test_untrusted_grids_give_no_beats(untrusted: Grid | None) -> None:
    assert anlz.beats(untrusted, 30.0) == ()


def test_beats_count_bars_from_bar_zero() -> None:
    assert rows(anlz.beats(grid(), 2.0)) == [(1, 12500, 100), (2, 12500, 580), (3, 12500, 1060), (4, 12500, 1540)]


def test_beats_before_bar_zero_count_back_through_the_bar() -> None:
    assert rows(anlz.beats(grid(bar_zero=1.06), 1.6)) == [(3, 12500, 100), (4, 12500, 580), (1, 12500, 1060), (2, 12500, 1540)]


@pytest.mark.parametrize(("duration", "count"), [(1.54, 3), (1.5401, 4), (1.0, 2)])
def test_beats_stop_before_the_end_of_the_track(duration: float, count: int) -> None:
    assert len(anlz.beats(grid(), duration)) == count


def test_lead_moves_beats_onto_the_deck_timeline() -> None:
    lead = 2257 / 44100
    assert rows(anlz.beats(grid(bar_zero=-0.03), 1.0, lead)) == [(1, 12500, 21), (2, 12500, 501), (3, 12500, 981)]


def test_beats_round_to_the_nearest_millisecond() -> None:
    assert [beat.time for beat in anlz.beats(grid(bpm=128.0, bar_zero=0.0255), 1.5)] == [26, 494, 963, 1432]
    assert {beat.tempo for beat in anlz.beats(grid(bpm=123.456), 20.0)} == {12346}


@pytest.mark.parametrize(("bpm", "expected"), [(125.0, 12500), (123.456, 12346), (127.996, 12800), (89.994, 8999)])
def test_tempo_is_the_grid_bpm_in_hundredths(bpm: float, expected: int) -> None:
    assert anlz.tempo(grid(bpm=bpm)) == expected


def test_warped_grids_move_their_beats_but_keep_the_tempo() -> None:
    found = anlz.beats(grid(bpm=120.0, bar_zero=0.0, warp=((0.0, 0.0), (10.0, 0.02))), 13.0)
    assert [beat.time for beat in found[:3]] == [0, 501, 1002]
    assert [beat.time for beat in found[24:]] == [12020, 12520]
    assert {beat.tempo for beat in found} == {12000}


def test_beats_pass_the_grid_checks() -> None:
    analysis = DeviceAnalysis(FILE_PATH, anlz.beats(grid(bar_zero=0.731), 300.0, 0.0512), WAVEFORMS, frames=11268)
    assert len(analysis.beats) == 625
    assert anlzverify.problems(anlz.dat(analysis), anlz.ext(analysis), FILE_PATH) == []


CLICK_RATE = 44100
CLICK_FIRST = 22220
CLICK_PEAK = 20
CLICK_STEP = 21168
CLICK_COUNT = 12
CLICK_SECONDS = 6
CLICK_GRID = grid(bar_zero=(CLICK_FIRST + CLICK_PEAK) / CLICK_RATE)


def click_track() -> np.ndarray:
    size = 2 * CLICK_PEAK + 1
    burst = 0.8 * np.hanning(size) * np.cos(2 * np.pi * 3000 * (np.arange(size) - CLICK_PEAK) / CLICK_RATE)
    signal = np.zeros(CLICK_SECONDS * CLICK_RATE, dtype=np.float32)
    for start in CLICK_FIRST + CLICK_STEP * np.arange(CLICK_COUNT):
        signal[start : start + size] = burst
    return signal


def clicks(*args: str) -> audio_files.Recipe:
    def make(path: Path) -> Path:
        stereo = np.repeat(click_track()[:, None], 2, axis=1)
        raw = ("-f", "f32le", "-ar", str(CLICK_RATE), "-ac", "2", "-i", "-")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *raw, *args, str(path)], input=stereo.tobytes(), check=True)
        return path

    return make


CLICK_RECIPES: dict[str, audio_files.Recipe] = {
    "clicks.wav": clicks("-c:a", "pcm_s16le"),
    "clicks.aiff": clicks("-c:a", "pcm_s16be", "-f", "aiff"),
    "clicks_lavc.mp3": clicks(*audio_files.CBR),
    "clicks_lame.mp3": audio_files.lame_style(clicks(*audio_files.CBR)),
}
PLACED = ("cbr_lame.mp3", "cbr_lavc.mp3", "noxing.mp3", "wav16_44.wav", "aiff24_48.aiff")


@pytest.fixture(scope="module")
def click_files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    folder = tmp_path_factory.mktemp("clicks")
    return {name: recipe(folder / name) for name, recipe in CLICK_RECIPES.items()}


@pytest.fixture(scope="module")
def placed_files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    folder = tmp_path_factory.mktemp("placed")
    return {name: audio_files.RECIPES[name](folder / name) for name in PLACED}


@pytest.mark.parametrize(
    ("name", "lead", "played"),
    [("cbr_lame.mp3", 529 + 576 + 1152, 1), ("cbr_lavc.mp3", 529 + 576, 0), ("noxing.mp3", 0, 0)],
)
def test_mp3s_sit_after_the_offset_and_run_to_the_end_of_their_frames(
    placed_files: dict[str, Path], name: str, lead: int, played: int
) -> None:
    header = timeline.parse(placed_files[name])
    place = anlz.placement(media.probe(placed_files[name]))
    assert (place.rate, place.lead, place.length) == (44100, lead, (header.frames + played) * 1152)
    assert (place.seconds, place.lead_seconds) == (place.length / 44100, lead / 44100)


@pytest.mark.parametrize(("name", "rate"), [("wav16_44.wav", 44100), ("aiff24_48.aiff", 48000)])
def test_pcm_files_start_at_zero_and_run_for_every_sample(placed_files: dict[str, Path], name: str, rate: int) -> None:
    place = anlz.placement(media.probe(placed_files[name]))
    assert (place.rate, place.lead, place.length) == (rate, 0, len(audio_files.decode(placed_files[name], rate)))


@pytest.mark.parametrize("name", CLICK_RECIPES)
def test_waveforms_and_beats_share_the_deck_timeline(click_files: dict[str, Path], tmp_path: Path, name: str) -> None:
    probe = media.probe(click_files[name])
    place = anlz.placement(probe)
    found = anlz.analyse(click_files[name], f"/Contents/Clicks/{name}", probe, CLICK_GRID)
    heights = np.frombuffer(found.waveforms.detail, dtype=np.uint8) & 0x1F
    columns = (CLICK_FIRST + CLICK_PEAK + CLICK_STEP * np.arange(CLICK_COUNT) + place.lead) * 150 // CLICK_RATE
    assert len(heights) == math.ceil(place.length * 150 / CLICK_RATE)
    assert [column - 3 + int(np.argmax(heights[column - 3 : column + 4])) for column in columns] == list(columns)
    deck = [CLICK_GRID.time(beat) + place.lead_seconds for beat in range(-1, CLICK_COUNT + 1)]
    assert [beat.time for beat in found.beats] == [math.floor(time * 1000 + 0.5) for time in deck if time < place.seconds]
    assert [beat.number for beat in found.beats[:6]] == [4, 1, 2, 3, 4, 1]
    assert found.frames == probe.frames
    dat_path, ext_path = anlz.write(tmp_path, found)
    assert anlzverify.problems(dat_path.read_bytes(), ext_path.read_bytes(), found.path) == []


def test_unmixable_grids_leave_an_empty_grid_but_keep_the_waveforms(click_files: dict[str, Path]) -> None:
    probe = media.probe(click_files["clicks.wav"])
    found = anlz.analyse(click_files["clicks.wav"], "/Contents/Clicks/clicks.wav", probe, replace(CLICK_GRID, steady=False))
    assert found.beats == ()
    assert len(found.waveforms.detail) == CLICK_SECONDS * 150


def stored(path: str, found: Grid) -> Analysis:
    bars = 32
    shape = Structure(bars, 8, 8, 24, 24, 0, (), (0.0,) * bars, (0.0,) * bars, (0.0,) * bars, (-9.0,) * bars, (0.0,) * bars)
    return Analysis(path, 240.0, found, shape, -9.0, -0.5)


def test_takes_grids_only_from_current_stored_analyses(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    with closing(db.connect(config.database_path)) as connection:
        mix_analysis.store(connection, "/music/a.mp3", 0.0, stored("/music/a.mp3", grid(bpm=124.0)))
        mix_analysis.store(connection, "/music/b.mp3", 0.0, "ValueError: no beat grid found")
        mix_analysis.store(connection, "/music/c.mp3", 7.0, stored("/music/c.mp3", grid()))
    found = anlz.stored_grids(config, ["/music/a.mp3", "/music/b.mp3", "/music/c.mp3", "/music/d.mp3"])
    assert found == {"/music/a.mp3": grid(bpm=124.0)}


@pytest.mark.parametrize(
    ("version", "kept"),
    [
        pytest.param(3, True, id="analysed before the mix structure last changed"),
        pytest.param(2, False, id="analysed before the grid last changed"),
        pytest.param(mix_analysis.ANALYSIS_VERSION + 1, False, id="analysed by a newer version"),
    ],
)
def test_keeps_grids_from_analyses_whose_grid_is_still_current(tmp_path: Path, version: int, kept: bool) -> None:
    config = Config(home=tmp_path, roots=())
    with closing(db.connect(config.database_path)) as connection:
        mix_analysis.store(connection, "/music/a.mp3", 0.0, stored("/music/a.mp3", grid(bpm=124.0)))
        connection.execute("UPDATE mix_analysis SET version = ?", (version,))
        connection.commit()
    assert anlz.stored_grids(config, ["/music/a.mp3"]) == ({"/music/a.mp3": grid(bpm=124.0)} if kept else {})
