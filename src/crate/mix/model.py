import types
from dataclasses import dataclass, field, fields, is_dataclass, replace
from pathlib import Path
from typing import Literal, Union, get_args, get_origin, get_type_hints

import numpy as np

SAMPLE_RATE = 44100
QA_RATE = 22050
BEATS_PER_BAR = 4
KICK_BLOCK_BEATS = 4 * BEATS_PER_BAR
PHRASE_BARS = 8
KILL_DB = -80.0
FULL_DB = -3.0
BASSLINE_DB = -6.0
KICK_GAP_DB = 12.0
KICK_DB = -10.0
BREAKDOWN_DB = -6.0
CLEAR_DOWNBEAT = 0.5
LOOSE_RMS_MS = 20.0
KICKED_SHARE = 0.4
VOCAL_RISK = 0.5
OPEN_HIGHPASS = 20.0
OPEN_LOWPASS = 20000.0

Kind = Literal["blend", "long_blend", "drop_swap", "filter", "drum_blend", "echo_out", "cut"]
Control = Literal["fader", "trim", "low", "mid", "high", "highpass", "lowpass", "echo", "vocal"]
Curve = Literal["linear", "sine", "cosine", "log"]
Phase = Literal["warm-up", "build", "peak", "release"]
Arc = Literal["journey", "rise", "peak", "warm-up", "closing", "flat"]
SectionKind = Literal["breakdown", "break", "bass_drop"]
Verdict = Literal["good", "fair", "poor"]

KIND_LABELS: dict[str, str] = {
    "blend": "bass swap",
    "long_blend": "long EQ blend",
    "drop_swap": "drop swap",
    "filter": "filter handover",
    "drum_blend": "drum blend",
    "echo_out": "echo out",
    "cut": "cut",
}

Json = dict[str, "Json"] | list["Json"] | str | int | float | bool | None


def stretched(values: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    before = ys[0] + (values - xs[0]) * (ys[1] - ys[0]) / (xs[1] - xs[0])
    after = ys[-1] + (values - xs[-1]) * (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
    return np.where(values < xs[0], before, np.where(values > xs[-1], after, np.interp(values, xs, ys)))


@dataclass(frozen=True)
class Grid:
    bpm: float
    bar_zero: float
    steady: bool
    residual_ms: float
    downbeat_confidence: float
    warp: tuple[tuple[float, float], ...] = ()
    kicks: tuple[int, ...] = ()
    anchors: tuple[tuple[float, float], ...] = ()

    @property
    def period(self) -> float:
        return 60.0 / self.bpm

    @property
    def bar_seconds(self) -> float:
        return BEATS_PER_BAR * self.period

    @property
    def mixable(self) -> bool:
        return self.steady and self.downbeat_confidence >= CLEAR_DOWNBEAT

    @property
    def gridded(self) -> bool:
        return self.steady or bool(self.anchors)

    def settled(self, duration: float) -> "Grid":
        blocks = duration / (KICK_BLOCK_BEATS * self.period)
        kicked = blocks > 0 and len(self.kicks) >= KICKED_SHARE * blocks
        held = not self.anchors and self.residual_ms <= LOOSE_RMS_MS and kicked
        return replace(self, steady=self.steady or held)

    def base(self, beats: np.ndarray) -> np.ndarray:
        if not self.anchors:
            return self.bar_zero + beats * self.period
        numbers, seconds = np.asarray(self.anchors, dtype=np.float64).T
        return stretched(beats, numbers, seconds)

    def unbased(self, seconds: np.ndarray) -> np.ndarray:
        if not self.anchors:
            return (seconds - self.bar_zero) / self.period
        numbers, times = np.asarray(self.anchors, dtype=np.float64).T
        return stretched(seconds, times, numbers)

    def offset(self, seconds: np.ndarray) -> np.ndarray:
        if not self.warp:
            return np.zeros_like(seconds)
        centres, shifts = np.asarray(self.warp, dtype=np.float64).T
        return np.interp(seconds, centres, shifts)

    def times(self, beats: np.ndarray) -> np.ndarray:
        steady = self.base(np.asarray(beats, dtype=np.float64))
        return steady + self.offset(steady)

    def beats(self, seconds: np.ndarray) -> np.ndarray:
        moments = np.asarray(seconds, dtype=np.float64)
        return self.unbased(moments - self.offset(moments))

    def time(self, beat: float) -> float:
        return float(self.times(np.array([beat]))[0])

    def bar_time(self, bar: float) -> float:
        return self.time(bar * BEATS_PER_BAR)

    def beat(self, seconds: float) -> float:
        return float(self.beats(np.array([seconds]))[0])

    def kicked(self, beats: np.ndarray) -> np.ndarray:
        return np.isin(np.floor_divide(np.asarray(beats), KICK_BLOCK_BEATS), self.kicks)


@dataclass(frozen=True)
class Section:
    start: int
    end: int
    kind: SectionKind


@dataclass(frozen=True)
class Structure:
    bars: int
    intro_end: int
    arrangement_start: int
    arrangement_end: int
    outro_start: int
    phrase_offset: int
    sections: tuple[Section, ...]
    low: tuple[float, ...]
    mid: tuple[float, ...]
    high: tuple[float, ...]
    loudness: tuple[float, ...]
    vocal: tuple[float, ...]
    bassline: tuple[float, ...] = ()
    kick_gap: tuple[float, ...] = ()
    chroma: tuple[tuple[float, ...], ...] = ()
    bass_chroma: tuple[tuple[float, ...], ...] = ()

    def phrase_line(self, bar: int) -> bool:
        return (bar - self.phrase_offset) % PHRASE_BARS == 0

    def bass(self, bar: int) -> bool:
        return bool(self.basses(np.array([bar]))[0])

    def basses(self, bars: np.ndarray) -> np.ndarray:
        inside = (bars >= 0) & (bars < self.bars)
        index = np.clip(bars, 0, max(self.bars - 1, 0))
        low = np.asarray(self.low, dtype=np.float64)[index] >= FULL_DB if self.bars else np.zeros(len(bars), dtype=bool)
        if not self.bassline or not self.kick_gap:
            return inside & low
        level = np.asarray(self.bassline, dtype=np.float64)[index] >= BASSLINE_DB
        between = np.asarray(self.kick_gap, dtype=np.float64)[index] <= KICK_GAP_DB
        return inside & low & (level | between)


@dataclass(frozen=True)
class Analysis:
    path: str
    duration: float
    grid: Grid
    structure: Structure
    lufs: float
    peak_db: float


@dataclass(frozen=True)
class Choice:
    path: str
    artist: str | None
    title: str | None
    key: str | None
    bpm: float
    family: str | None
    energy: float
    target: float
    target_bpm: float
    phase: Phase
    reason: str
    seconds: float
    boost: bool = False


@dataclass(frozen=True)
class Deck:
    choice: Choice
    analysis: Analysis
    tempo: float
    shift: int
    gain_db: float

    @property
    def stretch(self) -> float:
        return self.tempo / self.analysis.grid.bpm


@dataclass(frozen=True)
class Point:
    beat: float
    value: float
    curve: Curve = "linear"


@dataclass(frozen=True)
class Lane:
    control: Control
    points: tuple[Point, ...]


@dataclass(frozen=True)
class Transition:
    kind: Kind
    exit_bar: int
    entry_bar: int
    overlap_bars: int
    gap_bars: int
    swap_bar: int
    outgoing: tuple[Lane, ...]
    incoming: tuple[Lane, ...]
    reasons: tuple[str, ...]
    cost: float

    @property
    def origin_bar(self) -> int:
        return self.exit_bar - self.overlap_bars

    @property
    def label(self) -> str:
        return KIND_LABELS[self.kind]


@dataclass(frozen=True)
class Placement:
    deck: Deck
    first_bar: int
    last_bar: int
    start_beat: int
    lanes: tuple[Lane, ...]

    @property
    def beats(self) -> int:
        return (self.last_bar - self.first_bar) * BEATS_PER_BAR

    @property
    def end_beat(self) -> int:
        return self.start_beat + self.beats


@dataclass(frozen=True)
class Timeline:
    placements: tuple[Placement, ...]
    transitions: tuple[Transition, ...]
    origins: tuple[int, ...]
    beat_seconds: tuple[float, ...]

    @property
    def clock(self) -> np.ndarray:
        return np.concatenate([[0.0], np.cumsum(np.asarray(self.beat_seconds, dtype=np.float64))])

    @property
    def seconds(self) -> float:
        return float(np.sum(self.beat_seconds))


@dataclass(frozen=True)
class RenderOptions:
    high_quality: bool = True
    stems: bool = True
    target_lufs: float = -14.0
    ceiling_db: float = -1.0
    workers: int = 3


@dataclass(frozen=True)
class Window:
    index: int
    start: float
    rate: int
    beats: tuple[float, ...]
    origin: float
    swap: float
    end: float
    peak_dbtp: float
    outgoing_dry: np.ndarray = field(repr=False, compare=False)
    incoming_dry: np.ndarray = field(repr=False, compare=False)
    outgoing: np.ndarray = field(repr=False, compare=False)
    incoming: np.ndarray = field(repr=False, compare=False)
    mix: np.ndarray = field(repr=False, compare=False)
    kicks: tuple[bool, ...] | None = field(default=None, repr=False, compare=False)
    basslines: tuple[tuple[bool, ...], tuple[bool, ...]] | None = field(default=None, repr=False, compare=False)


@dataclass(frozen=True)
class Rendered:
    path: Path
    seconds: float
    lufs: float
    peak_dbtp: float
    windows: tuple[Window, ...] = field(repr=False, compare=False)


@dataclass(frozen=True)
class TransitionCheck:
    index: int
    alignment_ms: float | None
    drift_ms: float | None
    double_bass_beats: int
    loudness_dev_lu: float
    peak_dbtp: float
    beat_rms_ms: float | None
    verdict: Verdict
    notes: tuple[str, ...]
    bass_hole_bars: int = 0
    heard_bars: int = 0
    key_clash: float | None = None


@dataclass(frozen=True)
class Report:
    seconds: float
    lufs: float
    peak_dbtp: float
    transitions: tuple[TransitionCheck, ...]
    verdict: Verdict


@dataclass(frozen=True)
class MixOptions:
    family: str | None = None
    minutes: float = 60.0
    arc: Arc = "journey"
    start: str | None = None
    run: str | None = None
    seed: int = 0
    name: str | None = None
    plan_only: bool = False
    preview: bool = False
    stems: bool = True
    loudness: float = -14.0
    save_run: bool = False


def encode(value: object) -> Json:
    if is_dataclass(value) and not isinstance(value, type):
        return {item.name: encode(getattr(value, item.name)) for item in fields(value) if item.repr}
    if isinstance(value, tuple | list):
        return [encode(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    return value


def decode[T](kind: type[T], data: Json) -> T:
    return convert(kind, data)


def convert(kind: object, data: Json) -> object:
    if is_dataclass(kind) and isinstance(kind, type) and isinstance(data, dict):
        hints = get_type_hints(kind)
        return kind(**{item.name: convert(hints[item.name], data[item.name]) for item in fields(kind) if item.name in data})
    if get_origin(kind) is tuple and isinstance(data, list):
        return tuple(convert(get_args(kind)[0], item) for item in data)
    if get_origin(kind) in (Union, types.UnionType):
        options = [option for option in get_args(kind) if option is not type(None)]
        return None if data is None else convert(options[0], data)
    if kind is float and isinstance(data, int | float):
        return float(data)
    if kind is Path and isinstance(data, str):
        return Path(data)
    return data
