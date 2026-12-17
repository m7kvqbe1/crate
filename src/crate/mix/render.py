import tempfile
import threading
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from dataclasses import dataclass
from functools import cached_property, reduce
from pathlib import Path
from typing import IO, TYPE_CHECKING

import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import resample_poly

from crate import downloads, models
from crate.mix import audio, dsp, lanes, qa, stretch
from crate.mix.model import (
    BEATS_PER_BAR,
    QA_RATE,
    SAMPLE_RATE,
    Control,
    Kind,
    Lane,
    Placement,
    Rendered,
    RenderOptions,
    Timeline,
    Window,
)

if TYPE_CHECKING:
    from torch.nn import Module

VOCAL_MODEL = "htdemucs_ft-vocals-04573f0d.safetensors"
VOCAL_MODEL_URL = (
    "https://huggingface.co/adefossez/HTDemucs-ft/resolve/d74ac89c3a1e874fc78f152555cf4d8533f06cd4/04573f0d.safetensors"
)
MIX_FILE = "mix.mp3"
CHANNELS = 2
ROLL_BARS = 1
GATE_SECONDS = 0.005
CUT_GATE_SECONDS = 0.01
CONTEXT_BARS = 8
ECHO_REPEATS = 12
ECHO_MUTE_BEATS = 12.0
ECHO_FADE_BEATS = 1.0
STEM_PROBE = 512
STEM_MARGIN_SECONDS = 1.0
STEM_OVERLAP = 0.25
MASTER_CHUNK = 10 * SAMPLE_RATE
LOUDNESS_TOLERANCE = 0.5
PEAK_TOLERANCE = 0.3
RENDERING = (0.30, 0.85)
MASTERING = (0.85, 0.92)
BANDS: tuple[Control, Control, Control] = ("low", "mid", "high")
SWEEPS: tuple[dsp.FilterKind, dsp.FilterKind] = ("highpass", "lowpass")
GATE_SHAPE = (0.0, 1.0, 1.0, 0.0)
RIDE_ALLOWANCE_DB = 1.0
RIDE_LIMIT_DB = 9.0
RIDE_BARS = 3

Progress = Callable[[str, float], None]
Decoder = Callable[[str], np.ndarray]
Separate = Callable[[np.ndarray], np.ndarray]
Gain = np.ndarray | float
Parts = dict[int, tuple[np.ndarray, np.ndarray]]
Knots = tuple[np.ndarray, np.ndarray]
NO_RIDE: Knots = (np.zeros(1), np.zeros(1))
Stretched = tuple[np.ndarray, stretch.Predict]
Stretcher = Callable[[np.ndarray, float | np.ndarray, float, bool], Stretched]


@dataclass(frozen=True)
class Played:
    start: int
    dry: np.ndarray
    wet: np.ndarray


@dataclass(frozen=True)
class Span:
    index: int
    start: int
    stop: int
    beats: tuple[float, ...]
    origin: float
    swap: float
    end: float
    kicks: tuple[bool, ...] | None = None
    basslines: tuple[tuple[bool, ...], tuple[bool, ...]] | None = None


def quiet(stage: str, share: float) -> None:
    return None


def ensure_vocal_model(
    models_dir: Path, url: str | None = None, sha256: str | None = None, report: downloads.Report = downloads.quiet
) -> Path:
    target = models_dir / VOCAL_MODEL
    if target.exists():
        return target
    return downloads.fetch(url or VOCAL_MODEL_URL, target, sha256 or models.CHECKSUMS[VOCAL_MODEL], report)


class Separator:
    def __init__(self, models_dir: Path, device: str | None = None) -> None:
        self.models_dir = models_dir
        self.device = device
        self.lock = threading.Lock()

    @cached_property
    def model(self) -> "Module":
        from demucs.hf import load_safetensors_model

        return load_safetensors_model(ensure_vocal_model(self.models_dir)).eval()

    def __call__(self, stereo: np.ndarray) -> np.ndarray:
        import torch
        from demucs.apply import apply_model

        with self.lock:
            device = self.device or ("mps" if torch.backends.mps.is_available() else "cpu")
            mix = torch.from_numpy(np.ascontiguousarray(stereo, dtype=np.float32))[None]
            stems = apply_model(self.model, mix, device=device, shifts=0, split=True, overlap=STEM_OVERLAP)
            return np.ascontiguousarray(stems[0, self.model.sources.index("vocals")].numpy(), dtype=np.float32)


def excerpt(signal: np.ndarray, first: int, stop: int) -> np.ndarray:
    n = signal.shape[-1]
    low, high = min(max(first, 0), n), min(max(stop, 0), n)
    before = min(max(-first, 0), stop - first)
    body = signal[..., low:high] if high > low else signal[..., :0]
    after = stop - first - before - body.shape[-1]
    return np.concatenate(
        [np.zeros((*signal.shape[:-1], before), np.float32), body, np.zeros((*signal.shape[:-1], after), np.float32)], axis=-1
    ).astype(np.float32, copy=False)


def padded(signal: np.ndarray, samples: int) -> np.ndarray:
    return np.concatenate([signal, np.zeros((*signal.shape[:-1], samples), np.float32)], axis=-1) if samples else signal


def share(stage: tuple[float, float], fraction: float) -> float:
    return float(np.interp(fraction, (0.0, 1.0), stage))


def source_window(placement: Placement) -> tuple[int, int]:
    grid = placement.deck.analysis.grid
    first = round(grid.bar_time(placement.first_bar - ROLL_BARS) * SAMPLE_RATE)
    return first, round(grid.bar_time(placement.last_bar + ROLL_BARS) * SAMPLE_RATE)


def master_beats(placement: Placement, first: int, samples: np.ndarray) -> np.ndarray:
    source = placement.deck.analysis.grid.beats((first + np.asarray(samples, dtype=np.float64)) / SAMPLE_RATE)
    return source + placement.start_beat - BEATS_PER_BAR * placement.first_bar


def wants_stems(placement: Placement) -> bool:
    lane = lanes.find(placement.lanes, "vocal")
    return lane is not None and any(point.value < 1 for point in lane.points)


def unvoiced(window: np.ndarray, placement: Placement, first: int, separate: Separate) -> np.ndarray:
    lane = lanes.find(placement.lanes, "vocal")
    n = window.shape[-1]
    probes = np.arange(0, n + STEM_PROBE, STEM_PROBE)
    removed = np.flatnonzero(lanes.evaluate(lane, "vocal", master_beats(placement, first, probes)) < 1)
    if not removed.size:
        return window
    margin = round(STEM_MARGIN_SECONDS * SAMPLE_RATE)
    low = max(int(probes[removed[0]]) - STEM_PROBE - margin, 0)
    high = min(int(probes[removed[-1]]) + STEM_PROBE + margin, n)
    span = np.ascontiguousarray(window[:, low:high])
    kept = dsp.envelope(lane, "vocal", master_beats(placement, first, np.arange(low, high)))
    return np.concatenate([window[:, :low], span - (1 - kept) * separate(span), window[:, high:]], axis=-1)


def tempo_map(placement: Placement, timeline: Timeline, first: int, samples: int, high_quality: bool) -> float | np.ndarray:
    grid = placement.deck.analysis.grid
    beats = np.arange(BEATS_PER_BAR * (placement.first_bar - ROLL_BARS), BEATS_PER_BAR * (placement.last_bar + ROLL_BARS))
    master = np.clip(
        placement.start_beat + beats - BEATS_PER_BAR * placement.first_bar, placement.start_beat, placement.end_beat - 1
    )
    steady = grid.bar_zero + np.append(beats, beats[-1] + 1) * grid.period
    lengths = grid.period + np.diff(grid.offset(steady))
    factors = lengths / np.asarray(timeline.beat_seconds, dtype=np.float64)[master]
    if np.ptp(factors) == 0:
        return float(factors[0])
    positions = np.round(grid.times(beats) * SAMPLE_RATE).astype(np.int64) - first
    return stretch.beat_staircase(samples, positions + stretch.LEAD[high_quality], factors)


def kinds(timeline: Timeline, index: int) -> tuple[Kind | None, Kind | None]:
    found = timeline.transitions
    return (found[index - 1].kind if index > 0 else None), (found[index].kind if index < len(found) else None)


def ramp(kind: Kind | None) -> float:
    return (CUT_GATE_SECONDS if kind == "cut" else GATE_SECONDS) * SAMPLE_RATE


def gate(timeline: Timeline, index: int, start: int, samples: int) -> np.ndarray:
    placement = timeline.placements[index]
    opens, closes = (timeline.clock[beat] * SAMPLE_RATE - start for beat in (placement.start_beat, placement.end_beat))
    rise, fall = (ramp(kind) for kind in kinds(timeline, index))
    knots = (opens - rise, opens, max(closes - fall, opens), closes)
    edges = np.clip(np.ceil(knots), 0, samples).astype(np.int64)
    rising, falling = (
        np.interp(np.arange(low, high, dtype=np.float64), knots, GATE_SHAPE).astype(np.float32)
        for low, high in (edges[:2], edges[2:])
    )
    before, after = np.zeros(edges[0], np.float32), np.zeros(samples - edges[3], np.float32)
    return np.concatenate([before, rising, np.ones(edges[2] - edges[1], np.float32), falling, after])


def beat_positions(timeline: Timeline, start: int, samples: int) -> np.ndarray:
    beats = np.asarray(timeline.clock, dtype=np.float64) * SAMPLE_RATE
    return np.interp(np.arange(start, start + samples, dtype=np.float64), beats, np.arange(len(beats), dtype=np.float64))


def level(lane: Lane | None, control: Control, positions: np.ndarray) -> Gain:
    return 1.0 if lane is None else dsp.smooth(lanes.gain(dsp.envelope(lane, control, positions)))


def fader(lane: Lane | None, positions: np.ndarray) -> Gain:
    return 1.0 if lane is None else dsp.smooth(dsp.envelope(lane, "fader", positions))


def filtered(signal: np.ndarray, found: dict[str, Lane], positions: np.ndarray) -> np.ndarray:
    present = [kind for kind in SWEEPS if kind in found]
    return reduce(lambda done, kind: dsp.swept(done, dsp.envelope(found[kind], kind, positions), kind), present, signal)


def echo_delay(placement: Placement) -> int:
    return round(60.0 / placement.deck.tempo * SAMPLE_RATE)


def echo_origin(timeline: Timeline, index: int) -> int:
    return timeline.origins[index] if index < len(timeline.origins) else timeline.placements[index].end_beat


def echoed(send: np.ndarray, delay: int, positions: np.ndarray, origin: int) -> np.ndarray:
    tail = dsp.echo(send, delay, repeats=ECHO_REPEATS)[..., : send.shape[-1]]
    mute = np.interp(positions, [origin + ECHO_MUTE_BEATS, origin + ECHO_MUTE_BEATS + ECHO_FADE_BEATS], [1.0, 0.0])
    return tail * mute.astype(np.float32)


def equalised(signal: np.ndarray, found: dict[str, Lane], positions: np.ndarray) -> np.ndarray:
    bands = dsp.isolate(signal, *(level(found.get(band), band, positions) for band in BANDS))
    return filtered(bands, found, positions) * level(found.get("trim"), "trim", positions)


def trimmed(stretched: np.ndarray, start: int, timeline: Timeline, index: int) -> np.ndarray:
    found = {lane.control: lane for lane in timeline.placements[index].lanes}
    if "trim" not in found:
        return stretched
    return (stretched * level(found["trim"], "trim", beat_positions(timeline, start, stretched.shape[-1]))).astype(np.float32, copy=False)


def processed(stretched: np.ndarray, start: int, timeline: Timeline, index: int) -> np.ndarray:
    placement = timeline.placements[index]
    found = {lane.control: lane for lane in placement.lanes}
    delay = echo_delay(placement)
    signal = padded(stretched, ECHO_REPEATS * delay if "echo" in found else 0)
    positions = beat_positions(timeline, start, signal.shape[-1])
    trimmed = equalised(signal, found, positions)
    faded = trimmed * fader(found.get("fader"), positions) * gate(timeline, index, start, signal.shape[-1])
    if "echo" not in found:
        return faded
    send = trimmed * dsp.envelope(found["echo"], "echo", positions)
    return faded + echoed(send, delay, positions, echo_origin(timeline, index))


def serialised(inner: Stretcher) -> Stretcher:
    lock = threading.Lock()

    def stretched(signal: np.ndarray, factor: float | np.ndarray, semitones: float, high_quality: bool) -> Stretched:
        with lock:
            return inner(signal, factor, semitones, high_quality)

    return stretched


def play(
    timeline: Timeline,
    index: int,
    options: RenderOptions,
    source: np.ndarray,
    separate: Separate | None = None,
    stretcher: Stretcher = stretch.stretch,
) -> Played:
    placement = timeline.placements[index]
    deck = placement.deck
    grid = deck.analysis.grid
    first, stop = source_window(placement)
    window = excerpt(source, first, stop) * np.float32(10 ** (deck.gain_db / 20))
    voiced = (
        unvoiced(window, placement, first, separate)
        if separate is not None and options.stems and wants_stems(placement)
        else window
    )
    factor = tempo_map(placement, timeline, first, voiced.shape[-1], options.high_quality)
    stretched, predict = stretcher(voiced, factor, float(deck.shift), options.high_quality)
    anchor = float(predict(np.float64(grid.bar_time(placement.first_bar) * SAMPLE_RATE - first)))
    start = round(timeline.clock[placement.start_beat] * SAMPLE_RATE - anchor - dsp.lag() * SAMPLE_RATE)
    return Played(start, trimmed(stretched, start, timeline, index), processed(stretched, start, timeline, index))


def source_beats(placement: Placement, beats: np.ndarray) -> np.ndarray:
    return beats - placement.start_beat + BEATS_PER_BAR * placement.first_bar


def playing(placement: Placement, beats: np.ndarray) -> np.ndarray:
    return (beats >= placement.start_beat) & (beats < placement.end_beat)


def kicking(placement: Placement, beats: np.ndarray) -> np.ndarray:
    return playing(placement, beats) & placement.deck.analysis.grid.kicked(source_beats(placement, beats))


def bassline(placement: Placement, beats: np.ndarray) -> tuple[bool, ...]:
    bars = np.floor_divide(source_beats(placement, beats), BEATS_PER_BAR)
    return tuple((playing(placement, beats) & placement.deck.analysis.structure.basses(bars)).tolist())


def basslines(timeline: Timeline, index: int, first: int, last: int) -> tuple[tuple[bool, ...], tuple[bool, ...]]:
    beats = np.arange(first, last + 1)
    return bassline(timeline.placements[index], beats), bassline(timeline.placements[index + 1], beats)


def shared_kicks(timeline: Timeline, index: int, first: int, last: int) -> tuple[bool, ...] | None:
    pair = timeline.placements[index : index + 2]
    if not all(placement.deck.analysis.grid.kicks for placement in pair):
        return None
    beats = np.arange(first, last + 1)
    return tuple(np.logical_and(*(kicking(placement, beats) for placement in pair)).tolist())


def spans(timeline: Timeline) -> tuple[Span, ...]:
    clock = timeline.clock
    total = len(timeline.beat_seconds)
    context = CONTEXT_BARS * BEATS_PER_BAR

    def span(index: int, origin: int) -> Span:
        transition = timeline.transitions[index]
        end = min(origin + BEATS_PER_BAR * transition.overlap_bars, total)
        swap = min(origin + BEATS_PER_BAR * transition.swap_bar, total)
        first, last = max(origin - context, 0), min(end + context, total)
        return Span(
            index + 1,
            round(clock[first] * SAMPLE_RATE),
            round(clock[last] * SAMPLE_RATE),
            tuple(clock[first : last + 1].tolist()),
            float(clock[origin]),
            float(clock[swap]),
            float(clock[end]),
            shared_kicks(timeline, index, first, last),
            basslines(timeline, index, first, last),
        )

    return tuple(span(index, origin) for index, origin in enumerate(timeline.origins))


def downsampled(stereo: np.ndarray) -> np.ndarray:
    return resample_poly(audio.mono(stereo), QA_RATE, SAMPLE_RATE).astype(np.float32)


def heard(signal: np.ndarray, start: int, span: Span) -> np.ndarray:
    return downsampled(excerpt(signal, span.start - start, span.stop - start))


def parts(played: Played, index: int, found: tuple[Span, ...]) -> Parts:
    return {
        span.index: (heard(played.dry, played.start, span), heard(played.wet, played.start, span))
        for span in found
        if index in (span.index - 1, span.index)
    }


def overlap_add(mix: np.ndarray, signal: np.ndarray, start: int) -> None:
    low, high = max(start, 0), min(start + signal.shape[-1], mix.shape[-1])
    if high > low:
        mix[:, low:high] += signal[:, low - start : high - start]


def collected(futures: dict[Future[Parts], int], progress: Progress) -> Iterator[tuple[int, Parts]]:
    for done, future in enumerate(as_completed(futures), 1):
        result = future.result()
        progress(f"rendering {done}/{len(futures)}", share(RENDERING, done / len(futures)))
        yield futures[future], result


def rendered_decks(
    timeline: Timeline,
    options: RenderOptions,
    decoder: Decoder,
    separate: Separate | None,
    mix: np.ndarray,
    progress: Progress,
) -> dict[int, Parts]:
    lock = threading.Lock()
    found = spans(timeline)
    stretcher = serialised(stretch.stretch) if options.high_quality else stretch.stretch

    def work(index: int) -> Parts:
        source = decoder(timeline.placements[index].deck.choice.path)
        played = play(timeline, index, options, source, separate, stretcher)
        with lock:
            overlap_add(mix, played.wet, played.start)
        return parts(played, index, found)

    count = len(timeline.placements)
    progress(f"rendering 0/{count}", RENDERING[0])
    with ThreadPoolExecutor(max_workers=max(options.workers, 1)) as pool:
        futures = {pool.submit(work, index): index for index in range(count)}
        try:
            return dict(collected(futures, progress))
        except BaseException:
            pool.shutdown(wait=True, cancel_futures=True)
            raise


def excess(outgoing: tuple[np.ndarray, np.ndarray], incoming: tuple[np.ndarray, np.ndarray], edges: np.ndarray) -> np.ndarray:
    both, early, late = (qa.bar_levels(signal, QA_RATE, edges) for signal in (outgoing[1] + incoming[1], outgoing[0], incoming[0]))
    return qa.decibels(both) - qa.decibels(np.maximum(early, late))


def ride(span: Span, outgoing: tuple[np.ndarray, np.ndarray], incoming: tuple[np.ndarray, np.ndarray]) -> Knots:
    start = span.start / SAMPLE_RATE
    beats = np.asarray(span.beats, dtype=np.float64) - start
    edges = qa.bar_edges(beats, span.origin - start, span.end - start)
    if len(edges) < 2:
        return NO_RIDE
    cut = -np.clip(excess(outgoing, incoming, edges) - RIDE_ALLOWANCE_DB, 0.0, RIDE_LIMIT_DB)
    smooth = uniform_filter1d(minimum_filter1d(cut, RIDE_BARS, mode="nearest"), RIDE_BARS, mode="nearest")
    beat = float(np.median(np.diff(beats)))
    times = np.concatenate([[edges[0] - beat, edges[0]], (edges[:-1] + edges[1:]) / 2, [edges[-1], edges[-1] + beat]])
    return times, np.concatenate([[0.0, smooth[0]], smooth, [smooth[-1], 0.0]])


def ride_gain(knots: Knots, times: np.ndarray) -> np.ndarray:
    return np.power(10.0, np.interp(times, *knots, left=0.0, right=0.0) / 20).astype(np.float32)


def ride_mix(mix: np.ndarray, span: Span, knots: Knots) -> None:
    if not np.any(knots[1]):
        return
    first = max(span.start + round(knots[0][0] * SAMPLE_RATE), 0)
    stop = min(span.start + round(knots[0][-1] * SAMPLE_RATE), mix.shape[-1])
    mix[:, first:stop] *= ride_gain(knots, (np.arange(first, stop) - span.start) / SAMPLE_RATE)


def ridden(found: dict[int, Parts], ridden_spans: tuple[Span, ...], mix: np.ndarray) -> dict[int, Parts]:
    knots = {span.index: ride(span, found[span.index - 1][span.index], found[span.index][span.index]) for span in ridden_spans}
    for span in ridden_spans:
        ride_mix(mix, span, knots[span.index])
    return {
        deck: {index: (dry, wet * ride_gain(knots[index], np.arange(len(wet)) / QA_RATE)) for index, (dry, wet) in parts.items()}
        for deck, parts in found.items()
    }


def chunks(signal: np.ndarray) -> Iterator[np.ndarray]:
    return (signal[:, start : start + MASTER_CHUNK] for start in range(0, signal.shape[-1], MASTER_CHUNK))


def limited(mix: np.ndarray, gain_db: float, ceiling_db: float) -> Iterator[np.ndarray]:
    limiter = dsp.Limiter(ceiling_db)
    scale = np.float32(10 ** (gain_db / 20))
    yield from (limiter(chunk * scale) for chunk in chunks(mix))
    yield limiter.flush()


def store(buffer: np.ndarray, pieces: Iterable[np.ndarray]) -> int:
    def write(written: int, chunk: np.ndarray) -> int:
        kept = chunk[:, : buffer.shape[-1] - written]
        buffer[:, written : written + kept.shape[-1]] = kept
        return written + kept.shape[-1]

    return reduce(write, pieces, 0)


def limit(mix: np.ndarray, master: np.ndarray, gain_db: float, ceiling_db: float) -> float:
    store(master, limited(mix, gain_db, ceiling_db))
    return audio.integrated_lufs(master)


def reload(path: Path, master: np.ndarray) -> None:
    heard = store(master, audio.stream(str(path)))
    master[:, heard:] = 0.0


def mastered(mix: np.ndarray, master: np.ndarray, options: RenderOptions) -> float:
    gain = options.target_lufs - audio.integrated_lufs(mix)
    first = limit(mix, master, gain, options.ceiling_db)
    if abs(first - options.target_lufs) <= LOUDNESS_TOLERANCE:
        return gain
    corrected = gain + options.target_lufs - first
    limit(mix, master, corrected, options.ceiling_db)
    return corrected


def encoded(path: Path, master: np.ndarray) -> float:
    audio.write_mp3(path, chunks(master))
    reload(path, master)
    return audio.true_peak_db(master)


def peaked(path: Path, mix: np.ndarray, master: np.ndarray, gain_db: float, ceiling_db: float) -> float:
    peak = encoded(path, master)
    if peak <= ceiling_db + PEAK_TOLERANCE:
        return peak
    limit(mix, master, gain_db, 2 * ceiling_db - peak)
    return encoded(path, master)


def window(span: Span, found: dict[int, Parts], master: np.ndarray) -> Window:
    outgoing_dry, outgoing = found[span.index - 1][span.index]
    incoming_dry, incoming = found[span.index][span.index]
    return Window(
        span.index,
        span.start / SAMPLE_RATE,
        QA_RATE,
        span.beats,
        span.origin,
        span.swap,
        span.end,
        audio.true_peak_db(master[:, span.start : span.stop]),
        outgoing_dry,
        incoming_dry,
        outgoing,
        incoming,
        downsampled(master[:, span.start : span.stop]),
        span.kicks,
        span.basslines,
    )


def scratch(file: IO[bytes], total: int) -> np.ndarray:
    return np.memmap(file, dtype=np.float32, mode="w+", shape=(CHANNELS, total))


def separator(timeline: Timeline, options: RenderOptions, models_dir: Path, progress: Progress = quiet) -> Separator | None:
    if not options.stems or not any(wants_stems(placement) for placement in timeline.placements):
        return None
    ensure_vocal_model(models_dir, report=downloads.reporting(progress, "the vocal model", RENDERING[0]))
    return Separator(models_dir)


def render(
    timeline: Timeline,
    options: RenderOptions,
    folder: Path,
    models_dir: Path,
    progress: Progress | None = None,
    decoder: Decoder = audio.decode,
) -> Rendered:
    report = progress or quiet
    folder.mkdir(parents=True, exist_ok=True)
    total = round(timeline.seconds * SAMPLE_RATE)
    with ExitStack() as files:
        mix, master = (scratch(files.enter_context(tempfile.TemporaryFile(dir=folder)), total) for _ in range(2))
        decks = rendered_decks(timeline, options, decoder, separator(timeline, options, models_dir, report), mix, report)
        found = ridden(decks, spans(timeline), mix)
        report("levelling", MASTERING[0])
        gain = mastered(mix, master, options)
        report("encoding", share(MASTERING, 0.4))
        peak = peaked(folder / MIX_FILE, mix, master, gain, options.ceiling_db)
        report("measuring", share(MASTERING, 0.8))
        lufs = audio.integrated_lufs(master)
        windows = tuple(window(span, found, master) for span in spans(timeline))
        report("mastered", MASTERING[1])
        return Rendered(folder / MIX_FILE, total / SAMPLE_RATE, round(lufs, 2), round(peak, 2), windows)
