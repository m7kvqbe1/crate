import math
import os
import struct
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from crate_sort.config import Config
from crate_sort.device import media, paths, timeline, waveform
from crate_sort.device.model import Beat, DeviceAnalysis
from crate_sort.mix import analysis as mix_analysis
from crate_sort.mix.model import BEATS_PER_BAR, Grid

MAGIC = b"PMAI"
FILE_HEAD = 0x1C
FILE_TAIL = struct.pack(">4I", 1, 0x10000, 0x10000, 0)
SECTION_HEAD = 12
GRID_MARK = 0x00080000
PREVIEW_MARK = 0x00010000
DETAIL_MARK = 0x00960000
DETAIL_ENTRY_BYTES = 1
NO_MEMORY_CUES = 0xFFFFFFFF
HOT_CUES, MEMORY_CUES = 1, 0
CUE_LISTS = (HOT_CUES, MEMORY_CUES)
EXT = ".EXT"
MILLISECONDS = 1000
TEMPO_SCALE = 100


def section(fourcc: bytes, head: bytes, body: bytes = b"") -> bytes:
    size = SECTION_HEAD + len(head)
    return fourcc + struct.pack(">II", size, size + len(body)) + head + body


def path_section(path: str) -> bytes:
    encoded = (path + "\0").encode("utf-16-be")
    return section(b"PPTH", struct.pack(">I", len(encoded)), encoded)


def vbr_section(frames: int) -> bytes:
    return section(b"PVBR", struct.pack(">I", 0), timeline.pvbr(frames))


def grid_section(beats: Sequence[Beat]) -> bytes:
    body = b"".join(struct.pack(">HHI", beat.number, beat.tempo, beat.time) for beat in beats)
    return section(b"PQTZ", struct.pack(">3I", 0, GRID_MARK, len(beats)), body)


def preview_section(fourcc: bytes, columns: bytes) -> bytes:
    return section(fourcc, struct.pack(">II", len(columns), PREVIEW_MARK), columns)


def detail_section(columns: bytes) -> bytes:
    return section(b"PWV3", struct.pack(">3I", DETAIL_ENTRY_BYTES, len(columns), DETAIL_MARK), columns)


def cue_section(kind: int) -> bytes:
    return section(b"PCOB", struct.pack(">IHHI", kind, 0, 0, NO_MEMORY_CUES))


def extended_cue_section(kind: int) -> bytes:
    return section(b"PCO2", struct.pack(">IHH", kind, 0, 0))


def anlz_file(sections: Sequence[bytes]) -> bytes:
    body = b"".join(sections)
    return MAGIC + struct.pack(">II", FILE_HEAD, FILE_HEAD + len(body)) + FILE_TAIL + body


def dat(analysis: DeviceAnalysis) -> bytes:
    return anlz_file(
        [
            path_section(analysis.path),
            vbr_section(analysis.frames),
            grid_section(analysis.beats),
            preview_section(b"PWAV", analysis.waveforms.preview),
            preview_section(b"PWV2", analysis.waveforms.tiny),
            *map(cue_section, CUE_LISTS),
        ]
    )


def ext(analysis: DeviceAnalysis) -> bytes:
    return anlz_file(
        [
            path_section(analysis.path),
            detail_section(analysis.waveforms.detail),
            *map(cue_section, CUE_LISTS),
            *map(extended_cue_section, CUE_LISTS),
        ]
    )


def locations(root: Path, file_path: str) -> tuple[Path, Path]:
    found = root / paths.analyze_path(file_path).lstrip("/")
    return found, found.with_suffix(EXT)


def replace_file(target: Path, data: bytes) -> None:
    handle, staged = tempfile.mkstemp(dir=target.parent, prefix=".", suffix=target.suffix)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        os.replace(staged, target)
    finally:
        Path(staged).unlink(missing_ok=True)


def write(root: Path, analysis: DeviceAnalysis) -> tuple[Path, Path]:
    dat_path, ext_path = locations(root, analysis.path)
    dat_path.parent.mkdir(parents=True, exist_ok=True)
    replace_file(dat_path, dat(analysis))
    replace_file(ext_path, ext(analysis))
    return dat_path, ext_path


def beat_numbers(index: np.ndarray) -> np.ndarray:
    return index % BEATS_PER_BAR + 1


def rounded(values: np.ndarray) -> np.ndarray:
    return np.floor(values + 0.5).astype(np.int64)


def tempo(grid: Grid) -> int:
    return math.floor(grid.bpm * TEMPO_SCALE + 0.5)


def beats(grid: Grid | None, duration: float, lead: float = 0.0) -> tuple[Beat, ...]:
    if grid is None or not grid.mixable:
        return ()
    index = np.arange(math.floor(grid.beat(-lead)) - 1, math.ceil(grid.beat(duration - lead)) + 2)
    times = grid.times(index) + lead
    kept = (times >= 0) & (times < duration)
    return tuple(
        Beat(int(number), tempo(grid), int(time)) for number, time in zip(beat_numbers(index[kept]), rounded(times[kept] * MILLISECONDS))
    )


@dataclass(frozen=True)
class Placement:
    rate: int
    lead: int
    length: int

    @property
    def seconds(self) -> float:
        return self.length / self.rate

    @property
    def lead_seconds(self) -> float:
        return self.lead / self.rate


def mp3_placement(header: timeline.Mp3Header) -> Placement:
    return Placement(header.sample_rate, timeline.offset(header).samples, timeline.length(header))


def pcm_placement(probe: media.Probe) -> Placement:
    return Placement(probe.sample_rate, 0, round(probe.duration * probe.sample_rate))


def placement(probe: media.Probe) -> Placement:
    return mp3_placement(probe.header) if probe.header else pcm_placement(probe)


def analyse(path: Path, file_path: str, probe: media.Probe, grid: Grid | None) -> DeviceAnalysis:
    place = placement(probe)
    shapes = waveform.analyse(path, place.rate, place.lead, place.length)
    return DeviceAnalysis(file_path, beats(grid, place.seconds, place.lead_seconds), shapes, probe.frames)


def stored_grids(config: Config, tracks: Iterable[str]) -> dict[str, Grid]:
    return {track: found.grid for track, found in mix_analysis.known(config, tracks).items() if found is not None}
