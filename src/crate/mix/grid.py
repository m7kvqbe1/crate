import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import reduce
from pathlib import Path

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt, sosfiltfilt
from scipy.special import expit

from crate import downloads, models
from crate.mix.audio import MAX_SECONDS
from crate.mix.keys import fold_bpm
from crate.mix.model import BEATS_PER_BAR, CLEAR_DOWNBEAT, KICK_BLOCK_BEATS, QA_RATE, Grid
from crate.mix.onsets import ON_BEAT, PEAK_PERCENTILE, nearest, onset_envelope

CHECKPOINT = models.BEATS
FPS = 50
MIN_BEATS = 16
TOLERANCE = 0.15
REGULAR_SHARE = 0.5
SEARCH = 0.04
FINE_SEARCH = 0.0005
COARSE_STEPS = 2001
FINE_STEPS = 1001
REFITS = 3
STEADY_RMS_MS = 15.0
STEADY_INLIERS = 0.6
EARLIEST = -0.05
LOGIT_FRAMES = 2
LOW_HZ = 150.0
RISE_DB = 6.0
RISES = 12
RISE_WEIGHT = 0.5
BLOCK = 1 << 20
SEGMENT_BEATS = 32
MIN_SEGMENTS = 4
MAX_SHIFT = 0.04
MAX_DRIFT = 5e-4
SPREAD_FLOOR = 0.002
OUTLIER_SPREADS = 3.0
KICK_HZ = 150.0
KICK_STEP = 4
KICK_BEFORE = 0.04
KICK_AFTER = 0.12
KICK_SEARCH = 0.03
KICK_LEAD = KICK_BEFORE + 2 * KICK_SEARCH
KICK_TAIL = KICK_AFTER + 2 * KICK_SEARCH
MIN_CORRELATION = 0.85
ROUGH_CORRELATION = 0.5
MIN_TRUSTED_BLOCKS = 4
MEDIAN_BLOCKS = 3
MIN_WANDER = 0.0015
JUMP = 0.003
WARP_TOLERANCE = 0.0003
HOLD = 0.25
FOLLOW_SECONDS = 8.0
SMOOTHING = 0.3
FOLLOW_MS = 20.0
FOLLOW_INLIERS = 0.9
CHECK_CORRELATION = 0.8
CHECK_SHARE = 0.25
MIN_CHECKED = 8
CHECKED_MS = 20.0
CHECK_PERCENTILE = 95

Detector = Callable[[np.ndarray, int], tuple[np.ndarray, np.ndarray]]


@dataclass(frozen=True)
class Line:
    origin: float
    period: float

    def time(self, index: np.ndarray) -> np.ndarray:
        return self.origin + np.asarray(index, dtype=np.float64) * self.period

    def position(self, times: np.ndarray) -> np.ndarray:
        return (np.asarray(times, dtype=np.float64) - self.origin) / self.period

    def residual(self, times: np.ndarray) -> np.ndarray:
        return times - self.time(np.rint(self.position(times)))

    def inliers(self, times: np.ndarray) -> np.ndarray:
        return np.abs(self.residual(times)) <= TOLERANCE * self.period


def checkpoint_url() -> str:
    from beat_this.inference import CHECKPOINT_URL

    return f"{CHECKPOINT_URL}/final0.ckpt"


def ensure_checkpoint(
    models_dir: Path, url: str | None = None, sha256: str | None = None, report: downloads.Report = downloads.quiet
) -> Path:
    target = models_dir / CHECKPOINT
    if target.exists():
        return target
    return downloads.fetch(url or checkpoint_url(), target, sha256 or models.CHECKSUMS[CHECKPOINT], report)


class Tracker:
    def __init__(self, models_dir: Path, device: str | None = None, report: downloads.Report = downloads.quiet) -> None:
        import torch
        from beat_this.inference import Audio2Frames
        from beat_this.model.postprocessor import Postprocessor

        chosen = device or ("mps" if torch.backends.mps.is_available() else "cpu")
        self.frames = Audio2Frames(checkpoint_path=str(ensure_checkpoint(models_dir, report=report)), device=chosen, float16=False)
        self.peaks = Postprocessor(type="minimal")

    def __call__(self, mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
        if np.ndim(mono) != 1:
            raise ValueError(f"Beat This! needs mono audio, got shape {np.shape(mono)}")
        signal = np.ascontiguousarray(np.asarray(mono, dtype=np.float32)[: rate * MAX_SECONDS])
        beat_logits, downbeat_logits = self.frames(signal, rate)
        beats, _ = self.peaks(beat_logits, downbeat_logits)
        return np.asarray(beats, dtype=np.float64), downbeat_logits.float().cpu().numpy().astype(np.float64)


def analyse(mono: np.ndarray, rate: int, tracker: Detector) -> Grid | None:
    beats, downbeat_logits = tracker(mono, rate)
    return fit(beats, downbeat_logits, len(mono) / rate, low_band(mono, rate))


@dataclass(frozen=True)
class Offsets:
    centres: np.ndarray
    seconds: np.ndarray
    weights: np.ndarray


def beat_marks(grid: Grid, duration: float) -> np.ndarray:
    first = math.ceil(-grid.bar_zero / grid.period)
    last = math.floor((duration - grid.bar_zero) / grid.period)
    return grid.bar_zero + np.arange(first, last + 1) * grid.period


def segment_offsets(times: np.ndarray, strength: np.ndarray, grid: Grid, duration: float) -> Offsets:
    marks = beat_marks(grid, duration)
    if len(marks) < 2:
        return Offsets(np.zeros(0), np.zeros(0), np.zeros(0))
    index = nearest(times, marks)
    phase = (times - marks[index]) / grid.period
    near = np.abs(phase) <= ON_BEAT
    labels = index // SEGMENT_BEATS
    count = (len(marks) - 1) // SEGMENT_BEATS + 1

    def measure(label: int) -> tuple[float, float, float]:
        chosen = near & (labels == label)
        values = strength[chosen]
        weights = np.maximum(values - np.percentile(values, PEAK_PERCENTILE), 0.0) if values.size else values
        resultant = complex(np.sum(weights * np.exp(2j * np.pi * phase[chosen])))
        centre = float(np.mean(marks[label * SEGMENT_BEATS : (label + 1) * SEGMENT_BEATS]))
        return centre, math.atan2(resultant.imag, resultant.real) / (2 * math.pi) * grid.period, abs(resultant)

    rows = np.array([measure(label) for label in range(count)], dtype=np.float64).reshape(-1, 3)
    full = np.diff(np.minimum(np.arange(count + 1) * SEGMENT_BEATS, len(marks))) >= SEGMENT_BEATS // 2
    return Offsets(rows[full, 0], rows[full, 1], rows[full, 2])


def weighted_line(offsets: Offsets, keep: np.ndarray) -> tuple[float, float]:
    slope, intercept = np.polyfit(offsets.centres[keep], offsets.seconds[keep], 1, w=np.sqrt(offsets.weights[keep]))
    return float(slope), float(intercept)


def offset_line(offsets: Offsets) -> tuple[float, float] | None:
    keep = offsets.weights > 0
    if keep.sum() < MIN_SEGMENTS:
        return None
    slope, intercept = weighted_line(offsets, keep)
    residual = np.abs(offsets.seconds - (intercept + slope * offsets.centres))
    spread = max(1.4826 * float(np.median(residual[keep])), SPREAD_FLOOR)
    inliers = keep & (residual <= OUTLIER_SPREADS * spread)
    return weighted_line(offsets, inliers) if inliers.sum() >= MIN_SEGMENTS else (slope, intercept)


def straightened(grid: Grid, signal: np.ndarray) -> Grid:
    duration = len(signal) / QA_RATE
    times, strength = onset_envelope(signal, QA_RATE)
    found = offset_line(segment_offsets(times, strength, grid, duration))
    if found is None:
        return grid
    slope, intercept = found
    middle = duration / 2
    bpm = grid.bpm / (1 + slope)
    if abs(slope) > MAX_DRIFT or abs(intercept + slope * middle) > MAX_SHIFT or fold_bpm(bpm) != bpm:
        return grid
    return replace(grid, bpm=bpm, bar_zero=grid.bar_zero * (1 + slope) + intercept)


@dataclass(frozen=True)
class Lags:
    blocks: np.ndarray
    seconds: np.ndarray
    correlation: np.ndarray


def kick_band(signal: np.ndarray, rate: int) -> np.ndarray:
    low = sosfiltfilt(butter(4, KICK_HZ, "lowpass", fs=rate, output="sos"), np.asarray(signal, dtype=np.float64))
    return low[::KICK_STEP]


def beat_windows(low: np.ndarray, rate: float, times: np.ndarray) -> np.ndarray:
    span = round(KICK_SEARCH * rate)
    width = round((KICK_BEFORE + KICK_AFTER) * rate) + 2 * span
    starts = np.round((times - KICK_BEFORE) * rate).astype(np.int64) - span
    return low[starts[:, None] + np.arange(width)]


def block_lags(windows: np.ndarray, blocks: np.ndarray, reference: np.ndarray, rate: float) -> Lags:
    span = round(KICK_SEARCH * rate)
    width = windows.shape[1] - 2 * span
    core = reference[span : span + width]
    labels = np.unique(blocks)
    means = np.stack([windows[blocks == label].mean(axis=0) for label in labels])
    scores = fftconvolve(means, core[None, ::-1], mode="valid", axes=1)
    power = np.cumsum(np.pad(means**2, ((0, 0), (1, 0))), axis=1)
    energy = np.sqrt(np.maximum(power[:, width:] - power[:, : 2 * span + 1], 0.0)) * np.linalg.norm(core)
    correlation = scores / np.maximum(energy, 1e-12)
    best = np.argmax(correlation, axis=1)
    rows = np.arange(len(labels))
    inner = np.clip(best, 1, 2 * span - 1)
    left, middle, right = (correlation[rows, inner + step] for step in (-1, 0, 1))
    bend = left - 2 * middle + right
    peaked = (best == inner) & (bend < 0)
    nudge = np.where(peaked, 0.5 * (left - right) / np.where(peaked, bend, -1.0), 0.0)
    return Lags(labels, (best + nudge - span) / rate, np.where(peaked, correlation[rows, best], 0.0))


def kick_lags(signal: np.ndarray, rate: int, grid: Grid) -> Lags:
    low = kick_band(signal, rate)
    fine = rate / KICK_STEP
    beats = np.arange(math.ceil(grid.beat(KICK_LEAD)), math.floor(grid.beat((len(low) - 2) / fine - KICK_TAIL)) + 1)
    if len(beats) < KICK_BLOCK_BEATS * MIN_TRUSTED_BLOCKS:
        return Lags(np.zeros(0, dtype=np.int64), np.zeros(0), np.zeros(0))
    return realigned_lags(low, fine, grid.times(beats), beats // KICK_BLOCK_BEATS)


def realigned_lags(low: np.ndarray, fine: float, times: np.ndarray, blocks: np.ndarray) -> Lags:
    windows = beat_windows(low, fine, times)
    rough = block_lags(windows, blocks, windows.mean(axis=0), fine)
    owner = np.searchsorted(rough.blocks, blocks)
    alike = rough.correlation[owner] >= ROUGH_CORRELATION
    if not alike.any():
        return rough
    reference = beat_windows(low, fine, times[alike] + rough.seconds[owner][alike]).mean(axis=0)
    return block_lags(windows, blocks, reference, fine)


def warp_knots(grid: Grid, blocks: np.ndarray, shifts: np.ndarray) -> np.ndarray:
    starts = blocks * KICK_BLOCK_BEATS
    jumps = np.flatnonzero(np.abs(np.diff(shifts)) >= JUMP)
    points = np.concatenate(
        [
            np.column_stack([grid.times(starts + (KICK_BLOCK_BEATS - 1) / 2), shifts]),
            np.column_stack([grid.times(starts[jumps] + KICK_BLOCK_BEATS - 1 + HOLD), shifts[jumps]]),
            np.column_stack([grid.times(starts[jumps + 1] - HOLD), shifts[jumps + 1]]),
        ]
    )
    return points[np.argsort(points[:, 0], kind="stable")]


def simplified(points: np.ndarray, tolerance: float) -> np.ndarray:
    if len(points) < 3:
        return points
    misses = np.abs(points[:, 1] - np.interp(points[:, 0], points[[0, -1], 0], points[[0, -1], 1]))
    worst = int(np.argmax(misses))
    if misses[worst] <= tolerance:
        return points[[0, -1]]
    return np.concatenate([simplified(points[: worst + 1], tolerance)[:-1], simplified(points[worst:], tolerance)])


def kick_timed(grid: Grid, signal: np.ndarray) -> Grid:
    lags = kick_lags(signal, QA_RATE, grid)
    trusted = lags.correlation >= MIN_CORRELATION
    if int(trusted.sum()) < MIN_TRUSTED_BLOCKS:
        return grid
    kicked = replace(grid, kicks=tuple(int(block) for block in lags.blocks[trusted]))
    smoothed = median_filter(lags.seconds[trusted], size=MEDIAN_BLOCKS, mode="nearest")
    shifts = smoothed - float(np.mean(smoothed))
    if float(np.max(np.abs(shifts))) < MIN_WANDER:
        return kicked
    points = simplified(warp_knots(grid, lags.blocks[trusted], shifts), WARP_TOLERANCE)
    return replace(kicked, warp=tuple((float(time), float(shift)) for time, shift in points))


def qa_signal(mono: np.ndarray, rate: int) -> np.ndarray:
    return resample_poly(np.asarray(mono, dtype=np.float32), QA_RATE, rate) if rate != QA_RATE else mono


def refine(grid: Grid, mono: np.ndarray, rate: int) -> Grid:
    return timed(grid, qa_signal(mono, rate))


def timed(grid: Grid, signal: np.ndarray) -> Grid:
    return kick_timed(straightened(replace(grid, warp=(), kicks=(), anchors=()), signal), signal)


@dataclass(frozen=True)
class Followed:
    anchors: tuple[tuple[float, float], ...]
    residual_ms: float
    inliers: float


def found(mono: np.ndarray, rate: int, tracker: Detector) -> Grid | None:
    beats, logits = tracker(mono, rate)
    duration = len(mono) / rate
    fitted = fit(beats, logits, duration, low_band(mono, rate))
    if fitted is None:
        return None
    signal = qa_signal(mono, rate)
    straight = timed(fitted, signal)
    if straight.settled(duration).steady:
        return straight
    return chosen(straight, followed(cleaned(beats, duration), np.asarray(logits, dtype=np.float64)), signal)


def chosen(straight: Grid, follow: Followed | None, signal: np.ndarray) -> Grid:
    lined = replace(straight, anchors=((0.0, straight.bar_zero), (1.0, straight.bar_zero + straight.period)))
    anchored = replace(straight, warp=(), kicks=(), anchors=follow.anchors) if follow else None
    candidates = [lined, *([kick_timed(anchored, signal), anchored] if anchored else [])]
    low = kick_band(signal, QA_RATE)
    scored = [(spread, candidate) for candidate in candidates if (spread := checked(candidate, low)) is not None]
    if scored:
        spread, best = min(scored, key=lambda pair: pair[0])
        return best if spread <= CHECKED_MS else straight
    trusted = follow is not None and follow.residual_ms <= FOLLOW_MS and follow.inliers >= FOLLOW_INLIERS
    return anchored if trusted and anchored else straight


def checked(grid: Grid, low: np.ndarray) -> float | None:
    fine = QA_RATE / KICK_STEP
    beats = np.arange(math.ceil(grid.beat(KICK_LEAD)), math.floor(grid.beat((len(low) - 2) / fine - KICK_TAIL)) + 1)
    if len(beats) < BEATS_PER_BAR * MIN_CHECKED:
        return None
    lags = realigned_lags(low, fine, grid.times(beats), beats // BEATS_PER_BAR)
    clear = lags.correlation >= CHECK_CORRELATION
    if clear.sum() < MIN_CHECKED or clear.mean() < CHECK_SHARE:
        return None
    return float(np.percentile(np.abs(lags.seconds[clear] - np.median(lags.seconds[clear])), CHECK_PERCENTILE) * 1000)


def followed(times: np.ndarray, logits: np.ndarray) -> Followed | None:
    if len(times) < MIN_BEATS:
        return None
    line = tracked(times)
    beat_line = folded(times, line, logits)
    if beat_line.period > line.period * (1 + SEARCH):
        return None
    index, kept = numbered(times, beat_line)
    if len(index) < MIN_BEATS:
        return None
    knots = knotted(index)
    inliers = reduce(lambda chosen, _: near_curve(index, kept, knots, chosen, beat_line.period), range(REFITS), np.ones(len(index), dtype=bool))
    values = smoothed(index, kept, knots, inliers)
    residual_ms = float(np.sqrt(np.mean((kept - np.interp(index, knots, values))[inliers] ** 2)) * 1000)
    first = int(index.min())
    beats = np.arange(first, int(index.max()) + 1)
    phase, _ = downbeat(voted(beats - first, np.rint(np.interp(beats, knots, values) * FPS).astype(int), logits))
    zero = first + phase
    return Followed(tuple((float(knot - zero), float(value)) for knot, value in zip(knots, values)), residual_ms, float(inliers.mean()))


def numbered(times: np.ndarray, line: Line) -> tuple[np.ndarray, np.ndarray]:
    position = counted(times, line.period)
    turns = np.exp(2j * np.pi * (position - np.rint(position)))
    near = (np.abs(times[:, None] - times[None, :]) <= FOLLOW_SECONDS).astype(np.float64)
    drift = np.unwrap(np.angle(near @ turns)) / (2 * np.pi)
    index = np.rint(position - drift)
    miss = np.abs(position - drift - index)
    keep = miss <= TOLERANCE
    order = np.lexsort((miss[keep], index[keep]))
    first = np.concatenate([[True], np.diff(index[keep][order]) > 0])
    chosen = np.sort(order[first])
    return index[keep][chosen], times[keep][chosen]


def counted(times: np.ndarray, period: float) -> np.ndarray:
    gaps = np.diff(times)
    middles = (times[1:] + times[:-1]) / 2
    steps = np.maximum(np.rint(gaps / period), 1.0)
    single = gaps / steps
    whole = np.abs(gaps / (steps * period) - 1.0) <= 2 * TOLERANCE
    near = (np.abs(middles[:, None] - middles[None, whole]) <= FOLLOW_SECONDS) if whole.any() else np.zeros((len(gaps), 0), bool)
    local = np.array([np.median(single[whole][row]) if row.any() else period for row in near])
    return np.concatenate([[0.0], np.cumsum(gaps / local)])


def knotted(index: np.ndarray) -> np.ndarray:
    start = math.floor(index.min() / KICK_BLOCK_BEATS) * KICK_BLOCK_BEATS
    return np.arange(start, index.max() + KICK_BLOCK_BEATS, KICK_BLOCK_BEATS, dtype=np.float64)


def smoothed(index: np.ndarray, times: np.ndarray, knots: np.ndarray, chosen: np.ndarray) -> np.ndarray:
    basis = np.clip(1.0 - np.abs(index[chosen, None] - knots[None, :]) / KICK_BLOCK_BEATS, 0.0, None)
    bends = SMOOTHING * np.diff(np.eye(len(knots)), n=2, axis=0)
    target = np.concatenate([times[chosen], np.zeros(len(bends))])
    return np.linalg.lstsq(np.vstack([basis, bends]), target, rcond=None)[0]


def near_curve(index: np.ndarray, times: np.ndarray, knots: np.ndarray, chosen: np.ndarray, period: float) -> np.ndarray:
    values = smoothed(index, times, knots, chosen)
    close = np.abs(times - np.interp(index, knots, values)) <= TOLERANCE * period
    return close if close.sum() >= MIN_BEATS else chosen


def low_band(mono: np.ndarray, rate: int) -> np.ndarray:
    block = rate // FPS
    usable = min(len(mono), rate * MAX_SECONDS) // block * block
    low = sosfilt(butter(4, LOW_HZ, btype="lowpass", fs=rate, output="sos"), np.asarray(mono[:usable], dtype=np.float32))
    return np.square(low, dtype=np.float64).reshape(-1, block).mean(axis=1)


def fit(beats: np.ndarray, downbeat_logits: np.ndarray, duration: float, low_power: np.ndarray | None = None) -> Grid | None:
    times = cleaned(beats, duration)
    if len(times) < MIN_BEATS:
        return None
    line = tracked(times)
    inliers = line.inliers(times)
    if inliers.sum() < MIN_BEATS or regularity(times, line.period) < REGULAR_SHARE:
        return None
    residual_ms = float(np.sqrt(np.mean(line.residual(times[inliers]) ** 2)) * 1000)
    steady = residual_ms <= STEADY_RMS_MS and float(inliers.mean()) >= STEADY_INLIERS
    logits = np.asarray(downbeat_logits, dtype=np.float64)
    beat_line = folded(times, line, logits)
    first, last = span(times, beat_line)
    bass = RISE_WEIGHT * rises(beat_line, first, low_power) if low_power is not None else 0.0
    phase, confidence = downbeat(vote(beat_line, first, last, logits) + bass)
    return Grid(60.0 / beat_line.period, float(beat_line.time(first + phase)), steady, residual_ms, confidence)


def cleaned(beats: np.ndarray, duration: float) -> np.ndarray:
    times = np.unique(np.asarray(beats, dtype=np.float64))
    return times[np.isfinite(times) & (times >= 0) & ((times <= duration) | (duration <= 0))]


def tracked(times: np.ndarray) -> Line:
    coarse = searched(times, robust_period(times), SEARCH, COARSE_STEPS)
    return refit(times, half_phase(times, searched(times, coarse, FINE_SEARCH, FINE_STEPS)))


def robust_period(times: np.ndarray) -> float:
    intervals = np.diff(times)
    median = float(np.median(intervals))
    close = intervals[np.abs(intervals / median - 1) < TOLERANCE]
    return float(close.mean()) if len(close) else median


def searched(times: np.ndarray, centre: float, span: float, steps: int) -> float:
    periods = centre * np.linspace(1 - span, 1 + span, steps)
    return float(periods[int(np.argmax(coherence(times, periods / 2)))])


def coherence(times: np.ndarray, periods: np.ndarray) -> np.ndarray:
    blocks = np.array_split(periods, max(1, len(periods) * len(times) // BLOCK))
    return np.concatenate([np.abs(np.exp(2j * np.pi * times[None, :] / block[:, None]).mean(axis=1)) for block in blocks])


def half_phase(times: np.ndarray, period: float) -> Line:
    half = period / 2
    origin = float(np.angle(np.exp(2j * np.pi * times / half).mean())) / (2 * np.pi) * half
    return max((Line(origin, period), Line(origin + half, period)), key=lambda line: int(line.inliers(times).sum()))


def refit(times: np.ndarray, line: Line) -> Line:
    return reduce(lambda current, _: refined(times, current), range(REFITS), line)


def refined(times: np.ndarray, line: Line) -> Line:
    inliers = line.inliers(times)
    index = np.rint(line.position(times[inliers]))
    if len(np.unique(index)) < 2:
        return line
    period, origin = np.polyfit(index, times[inliers], 1)
    return Line(float(origin), float(period))


def regularity(times: np.ndarray, period: float) -> float:
    return float(np.mean(np.abs(np.diff(times) / period - 1) <= TOLERANCE))


def folded(times: np.ndarray, line: Line, logits: np.ndarray) -> Line:
    factor = fold_bpm(60.0 / line.period) * line.period / 60.0
    if factor >= 1:
        return Line(line.origin, line.period / round(factor))
    slower = round(1 / factor)
    candidates = [Line(line.origin + offset * line.period, line.period * slower) for offset in range(slower)]
    return refit(times, max(candidates, key=lambda candidate: float(vote(candidate, *span(times, candidate), logits).max())))


def span(times: np.ndarray, line: Line) -> tuple[int, int]:
    position = line.position(times)
    fraction = position - np.floor(position)
    consistent = (np.minimum(fraction, 1 - fraction) <= TOLERANCE) | (np.abs(fraction - 0.5) <= TOLERANCE)
    index = np.floor(position[consistent] + TOLERANCE)
    earliest = int(np.ceil(line.position(np.array(EARLIEST))))
    return max(int(index.min()), earliest), int(index.max())


def vote(line: Line, first: int, last: int, logits: np.ndarray) -> np.ndarray:
    index = np.arange(first, last + 1)
    return voted(index - first, np.rint(line.time(index) * FPS).astype(int), logits)


def voted(counted: np.ndarray, frames: np.ndarray, logits: np.ndarray) -> np.ndarray:
    inside = (frames >= 0) & (frames < len(logits))
    window = frames[inside][None, :] + np.arange(-LOGIT_FRAMES, LOGIT_FRAMES + 1)[:, None]
    peaks = logits[np.clip(window, 0, len(logits) - 1)].max(axis=0)
    phases = counted[inside] % BEATS_PER_BAR
    counts = np.bincount(phases, minlength=BEATS_PER_BAR)
    return np.bincount(phases, weights=expit(peaks), minlength=BEATS_PER_BAR) / np.maximum(counts, 1)


def rises(line: Line, first: int, low_power: np.ndarray) -> np.ndarray:
    index = np.arange(int(np.ceil(line.position(np.array(0.0)))), int(np.floor(line.position(np.array(len(low_power) / FPS)))))
    if len(index) < 2:
        return np.zeros(BEATS_PER_BAR)
    edges = np.clip(np.rint(line.time(np.append(index, index[-1] + 1)) * FPS).astype(int), 0, len(low_power))
    totals = np.diff(np.concatenate([[0.0], np.cumsum(low_power)])[edges])
    level = 10 * np.log10(np.maximum(totals / np.maximum(np.diff(edges), 1), 1e-12))
    jumps = np.diff(level)
    big = np.flatnonzero(jumps > RISE_DB)
    tallest = big[np.argsort(jumps[big])[::-1][:RISES]]
    counts = np.bincount((index[tallest + 1] - first) % BEATS_PER_BAR, minlength=BEATS_PER_BAR).astype(np.float64)
    return counts / counts.sum() if counts.sum() else counts


def downbeat(scores: np.ndarray) -> tuple[int, float]:
    order = np.argsort(-scores, kind="stable")
    top, runner = int(order[0]), int(order[1])
    confidence = float((scores[top] - scores[runner]) / scores[top]) if scores[top] > 0 else 0.0
    half_bar_tie = confidence < CLEAR_DOWNBEAT and runner == 0 and top == BEATS_PER_BAR // 2
    return (0 if half_bar_tie else top), confidence
