from collections.abc import Callable
from dataclasses import astuple, dataclass

import numpy as np
from pyloudnorm import IIRfilter
from scipy.ndimage import median_filter
from scipy.signal import butter, lfilter, sosfiltfilt, stft

from crate_sort.mix.grid import KICK_LEAD, KICK_STEP, KICK_TAIL, MIN_CORRELATION, Lags, kick_band, realigned_lags
from crate_sort.mix.model import BEATS_PER_BAR, Rendered, Report, TransitionCheck, Verdict, Window
from crate_sort.mix.onsets import ON_BEAT, band_onsets, frame_times, nearest, onset_envelope, phase_offset, spacing

Tracker = Callable[[np.ndarray, int], tuple[np.ndarray, np.ndarray]]
Envelope = tuple[np.ndarray, np.ndarray]

MIN_KICKS = 8
CYCLE_BINS = 32
GROSS_GAP = 0.3
GROSS_LIMIT = 7 / 16
BAND_HOP = 64
MIN_SUPPORT = 8
CLEAR_SHARE = 0.2
CLEAR_PERCENTILE = 99
BASS_HZ = 180.0
BASS_RANGE_DB = 6.0
BASS_REFERENCE = 90
KICK_SHARE = 0.25
SHORT_TERM = 3.0
STEP = 0.1
CONTEXT_BARS = 4
PAIRING = 1 / 2
CUT_BEATS = 4 * BEATS_PER_BAR
KICK_HEARD = 0.7
BASSLINE_BAND = (30.0, 250.0)
OFF_BEAT = (0.4, 0.95)
HOLE_DB = 8.0
HOLE_BARS = 16
LEAD_BARS = 4
HEARD_DB = 12.0
HEARD_HZ = 200.0
CHROMA_SIZE = 4096
CHROMA_HOP = 1024
CHROMA_BAND = (100.0, 4000.0)
SUSTAIN_FRAMES = 9
STRIKE_BINS = 17
MIN_HEARD = 2
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
KEY_PROFILES = np.array([np.roll(shape, tonic) for shape in (MAJOR, MINOR) for tonic in range(12)])
PEAK_CEILING = -0.5
RANKS: dict[Verdict, int] = {"good": 0, "fair": 1, "poor": 2}


@dataclass(frozen=True)
class Limits:
    alignment_ms: float
    drift_ms: float
    double_bass_beats: float
    loudness_lu: float
    beat_rms_ms: float
    bass_hole_bars: float
    key_clash: float


LIMITS: dict[Verdict, Limits] = {
    "good": Limits(5.0, 5.0, 2, 1.5, 15.0, 2, 0.1),
    "fair": Limits(12.0, 10.0, 6, 3.0, 25.0, 6, 0.2),
}


def eighths(beats: np.ndarray) -> np.ndarray:
    return np.sort(np.concatenate([beats, (beats[:-1] + beats[1:]) / 2]))


def clear_floor(envelope: tuple[np.ndarray, np.ndarray]) -> float:
    strength = envelope[1]
    return CLEAR_SHARE * float(np.percentile(strength, CLEAR_PERCENTILE)) if len(strength) else 0.0


def supported(times: np.ndarray, marks: np.ndarray) -> bool:
    if len(marks) < 2 or not len(times):
        return False
    index = nearest(times, marks)
    near = np.abs(times - marks[index]) <= ON_BEAT * spacing(marks)[index]
    return len(np.unique(index[near])) >= MIN_SUPPORT


def locked(envelope: tuple[np.ndarray, np.ndarray], marks: np.ndarray, floor: float) -> float | None:
    times, strength = envelope
    if not supported(times[strength > floor], marks):
        return None
    seconds, focus = phase_offset(times, strength, marks)
    return seconds if focus > 0 else None


def beat_phase(envelope: tuple[np.ndarray, np.ndarray], beats: np.ndarray, floor: float) -> float | None:
    on_beat = locked(envelope, beats, floor)
    return on_beat if on_beat is not None else locked(envelope, eighths(beats), floor)


def kept_frames(times: np.ndarray, start: float, stop: float, beats: np.ndarray, kicks: np.ndarray | None) -> np.ndarray:
    inside = (times >= start) & (times < stop)
    if kicks is None or not inside.any():
        return inside
    return inside & kicks[nearest(times, beats)]


def framed(
    envelope: Envelope, start: float, stop: float, beats: np.ndarray, kicks: np.ndarray | None
) -> Envelope:
    times, strength = envelope
    kept = kept_frames(times, start, stop, beats, kicks)
    return times[kept], strength[kept]


def cycle_profiles(mono: np.ndarray, rate: int, beats: np.ndarray, kept: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
    rows = band_onsets(mono, rate, BAND_HOP)
    times = frame_times(rows.shape[1], BAND_HOP, rate)
    chosen = kept(times)
    if len(beats) < 2 or not chosen.any():
        return np.zeros((len(rows), CYCLE_BINS))
    index = nearest(times[chosen], beats)
    phase = (times[chosen] - beats[index]) / spacing(beats)[index]
    bins = np.floor((phase + 0.5) * CYCLE_BINS).astype(int) % CYCLE_BINS
    return np.array(
        [np.bincount(bins, weights=np.maximum(row - np.median(row), 0.0), minlength=CYCLE_BINS) for row in rows[:, chosen]]
    )


def gross_lag(early: np.ndarray, late: np.ndarray) -> float | None:
    first = early - early.mean(axis=1, keepdims=True)
    second = late - late.mean(axis=1, keepdims=True)
    norm = float(np.sqrt(np.sum(first**2) * np.sum(second**2)))
    if norm == 0:
        return None
    scores = np.array([float(np.sum(first * np.roll(second, -shift, axis=1))) for shift in range(CYCLE_BINS)]) / norm
    best = int(np.argmax(scores))
    lag = ((best + CYCLE_BINS // 2) % CYCLE_BINS - CYCLE_BINS // 2) / CYCLE_BINS
    clear = scores[best] - scores[0] >= GROSS_GAP
    return lag if clear and ON_BEAT < abs(lag) < GROSS_LIMIT else None


def alignment(
    outgoing_dry: np.ndarray,
    incoming_dry: np.ndarray,
    rate: int,
    beats: np.ndarray,
    origin: float,
    end: float,
    kicks: np.ndarray | None = None,
) -> tuple[float | None, float | None]:
    outgoing = onset_envelope(outgoing_dry, rate)
    incoming = onset_envelope(incoming_dry, rate)
    floors = clear_floor(outgoing), clear_floor(incoming)
    middle = (origin + end) / 2
    shared = (
        None
        if kicks is None
        else kicks & heard_kicks(outgoing_dry, rate, beats, origin) & heard_kicks(incoming_dry, rate, beats, origin)
    )

    def overlapping(times: np.ndarray) -> np.ndarray:
        return kept_frames(times, origin, end, beats, shared)

    lag = gross_lag(
        cycle_profiles(outgoing_dry, rate, beats, overlapping), cycle_profiles(incoming_dry, rate, beats, overlapping)
    )
    if lag is not None:
        return lag * bar_seconds(beats) / BEATS_PER_BAR * 1000, None

    def between(start: float, stop: float) -> float | None:
        if shared is not None and int(np.sum(shared & (beats >= start) & (beats < stop))) < MIN_KICKS:
            return None
        early = beat_phase(framed(outgoing, start, stop, beats, shared), beats, floors[0])
        late = beat_phase(framed(incoming, start, stop, beats, shared), beats, floors[1])
        return None if early is None or late is None else (late - early) * 1000

    whole, first, second = between(origin, end), between(origin, middle), between(middle, end)
    onset_drift = None if first is None or second is None else second - first
    kicked = None if shared is None else kick_drift((outgoing_dry, incoming_dry), rate, beats, shared, origin, end)
    return whole, (onset_drift if kicked is None else kicked)


def heard_kicks(dry: np.ndarray, rate: int, beats: np.ndarray, origin: float) -> np.ndarray:
    low = kick_band(dry, rate)
    fine = rate / KICK_STEP
    room = (beats >= KICK_LEAD) & (beats <= (len(low) - 2) / fine - KICK_TAIL)
    if not room.any():
        return room
    bars = (np.arange(len(beats)) - int(np.argmin(np.abs(beats - origin)))) // BEATS_PER_BAR
    lags = realigned_lags(low, fine, beats[room], bars[room])
    return room & np.isin(bars, lags.blocks[lags.correlation >= KICK_HEARD])


def half_drift(lags: Lags) -> float | None:
    if len(lags.blocks) < 2 or bool(np.any(lags.correlation < MIN_CORRELATION)):
        return None
    return float(lags.seconds[1] - lags.seconds[0])


def kick_drift(
    decks: tuple[np.ndarray, np.ndarray], rate: int, beats: np.ndarray, shared: np.ndarray, origin: float, end: float
) -> float | None:
    chosen = beats[shared & (beats >= origin) & (beats < end)]
    halves = (chosen >= (origin + end) / 2).astype(np.int64)
    if min(int(np.sum(halves == 0)), int(np.sum(halves == 1))) < MIN_KICKS:
        return None
    early, late = (half_drift(realigned_lags(kick_band(deck, rate), rate / KICK_STEP, chosen, halves)) for deck in decks)
    return None if early is None or late is None else (late - early) * 1000


def bass_levels(deck: np.ndarray, rate: int, marks: np.ndarray) -> np.ndarray:
    signal = np.asarray(deck, dtype=np.float64)
    if len(signal) < 64:
        return np.full(len(marks) - 1, np.nan)
    low = sosfiltfilt(butter(4, BASS_HZ, "lowpass", fs=rate, output="sos"), signal)
    energy = np.concatenate([[0.0], np.cumsum(low**2)])
    starts = np.clip(np.round((marks[:-1] + KICK_SHARE * np.diff(marks)) * rate).astype(int), 0, len(low))
    stops = np.clip(np.round(marks[1:] * rate).astype(int), 0, len(low))
    counts = stops - starts
    return np.where(counts > 0, 10 * np.log10((energy[stops] - energy[starts]) / np.maximum(counts, 1) + 1e-12), np.nan)


def reference(levels: np.ndarray, solo: np.ndarray) -> float:
    playing = levels[np.isfinite(levels)]
    chosen = levels[solo & np.isfinite(levels)]
    return float(np.percentile(chosen if len(chosen) else playing, BASS_REFERENCE)) if len(playing) else np.inf


def double_bass_beats(
    outgoing: np.ndarray,
    incoming: np.ndarray,
    rate: int,
    beats: np.ndarray,
    start: float,
    end: float,
    basslines: tuple[np.ndarray, np.ndarray] | None = None,
) -> int:
    marks = np.asarray(beats, dtype=np.float64)
    if len(marks) < 2 or end <= start:
        return 0
    lead = marks[:-1]
    first, second = bass_levels(outgoing, rate, marks), bass_levels(incoming, rate, marks)
    present = (first >= reference(first, lead < start) - BASS_RANGE_DB) & (
        second >= reference(second, lead >= end) - BASS_RANGE_DB
    )
    playing = np.ones(len(lead), dtype=bool) if basslines is None else basslines[0][:-1] & basslines[1][:-1]
    return int(np.sum(present & playing & (lead >= start) & (lead < end)))


def band_totals(signal: np.ndarray, rate: int, band: tuple[float, float]) -> np.ndarray:
    filtered = sosfiltfilt(butter(4, band, "bandpass", fs=rate, output="sos"), np.asarray(signal, dtype=np.float64))
    return np.concatenate([[0.0], np.cumsum(filtered**2)])


def portion_power(totals: np.ndarray, rate: int, beats: np.ndarray, portion: tuple[float, float]) -> np.ndarray:
    gaps = np.diff(beats)
    first, last = (np.clip(np.round((beats[:-1] + share * gaps) * rate).astype(int), 0, len(totals) - 1) for share in portion)
    return (totals[last] - totals[first]) / np.maximum(last - first, 1)


def bar_numbers(beats: np.ndarray, origin: float) -> np.ndarray:
    return (np.arange(len(beats) - 1) - int(np.argmin(np.abs(beats - origin)))) // BEATS_PER_BAR


def bar_means(values: np.ndarray, numbers: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    found, counts = np.unique(numbers, return_counts=True)
    whole = found[counts == BEATS_PER_BAR]
    return whole, np.array([float(np.mean(values[numbers == number])) for number in whole])


def thin(power: np.ndarray, floor: float) -> np.ndarray:
    paired = decibels((power[:-1] + power[1:]) / 2) < floor
    padded = np.concatenate([[False], paired, [False]])
    return padded[:-1] | padded[1:]


def bass_holes(mix: np.ndarray, rate: int, beats: np.ndarray, origin: float, swap: float) -> int:
    heard = beats[beats <= len(mix) / rate]
    if len(heard) < 2:
        return 0
    numbers = bar_numbers(heard, origin)
    bars, power = bar_means(portion_power(band_totals(mix, rate, BASSLINE_BAND), rate, heard, OFF_BEAT), numbers)
    levels = decibels(power)
    swap_bar = (int(np.argmin(np.abs(heard - swap))) - int(np.argmin(np.abs(heard - origin)))) // BEATS_PER_BAR
    references = (levels[bars < 0], levels[(bars >= swap_bar - LEAD_BARS) & (bars < swap_bar)])
    medians = [float(np.median(part)) for part in references if len(part)]
    if not medians:
        return 0
    holes = thin(power, max(medians) - HOLE_DB)
    return int(np.sum(holes[(bars >= swap_bar) & (bars < swap_bar + HOLE_BARS)]))


def k_weighted(mono: np.ndarray, rate: int) -> np.ndarray:
    shelf = IIRfilter(4.0, 1 / np.sqrt(2), 1500.0, rate, "high_shelf")
    rumble = IIRfilter(0.0, 0.5, 38.0, rate, "high_pass")
    return lfilter(rumble.b, rumble.a, lfilter(shelf.b, shelf.a, np.asarray(mono, dtype=np.float64)))


def short_term(mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    weighted = k_weighted(mono, rate)
    width = round(SHORT_TERM * rate)
    if len(weighted) < width:
        return np.zeros(0), np.zeros(0)
    energy = np.concatenate([[0.0], np.cumsum(weighted**2)])
    starts = np.arange(0, len(weighted) - width + 1, max(round(STEP * rate), 1))
    return (starts + width / 2) / rate, -0.691 + 10 * np.log10(
        np.maximum((energy[starts + width] - energy[starts]) / width, 1e-12)
    )


def span_level(centres: np.ndarray, values: np.ndarray, start: float, stop: float) -> float:
    inside = (centres - SHORT_TERM / 2 >= start - 1e-9) & (centres + SHORT_TERM / 2 <= stop + 1e-9)
    return float(np.mean(values[inside])) if inside.any() else float(values[np.argmin(np.abs(centres - (start + stop) / 2))])


def cut_step(mix: np.ndarray, rate: int, edge: float, bar: float) -> float:
    centres, values = short_term(mix, rate)
    if len(values) == 0:
        return 0.0
    return span_level(centres, values, edge + bar, edge + (CONTEXT_BARS + 1) * bar) - span_level(
        centres, values, edge - CONTEXT_BARS * bar, edge
    )


def bar_edges(beats: np.ndarray, origin: float, end: float) -> np.ndarray:
    lines = beats[int(np.argmin(np.abs(beats - origin))) :: BEATS_PER_BAR]
    return lines[lines <= end + 1e-6]


def bar_levels(signal: np.ndarray, rate: int, edges: np.ndarray) -> np.ndarray:
    weighted = k_weighted(signal, rate)
    totals = np.concatenate([[0.0], np.cumsum(weighted**2)])
    index = np.clip(np.round(edges * rate).astype(int), 0, len(weighted))
    return np.diff(totals[index]) / np.maximum(np.diff(index), 1)


def decibels(power: np.ndarray) -> np.ndarray:
    return 10 * np.log10(np.maximum(power, 1e-12))


def heard_together(outgoing: np.ndarray, incoming: np.ndarray, rate: int, edges: np.ndarray) -> np.ndarray:
    if len(edges) < 2:
        return np.zeros(0, dtype=bool)
    above = butter(4, HEARD_HZ, "highpass", fs=rate, output="sos")
    first, second = (decibels(bar_levels(sosfiltfilt(above, deck), rate, edges)) for deck in (outgoing, incoming))
    return (np.abs(first - second) <= HEARD_DB) & (np.minimum(first, second) > -100.0)


def harmonic_chroma(signal: np.ndarray, rate: int, edges: np.ndarray) -> np.ndarray:
    first, last = (int(round(edge * rate)) for edge in (edges[0], edges[-1]))
    excerpt = np.asarray(signal[first:last], dtype=np.float64)
    frequencies, times, spectrum = stft(excerpt, fs=rate, nperseg=CHROMA_SIZE, noverlap=CHROMA_SIZE - CHROMA_HOP)
    rows = frequencies <= CHROMA_BAND[1] * 1.1
    magnitude = np.abs(spectrum[rows])
    sustained = median_filter(magnitude, size=(1, SUSTAIN_FRAMES), mode="nearest")
    struck = median_filter(magnitude, size=(STRIKE_BINS, 1), mode="nearest")
    kept = magnitude * sustained**2 / np.maximum(sustained**2 + struck**2, 1e-12)
    band = (frequencies[rows] >= CHROMA_BAND[0]) & (frequencies[rows] <= CHROMA_BAND[1])
    classes = np.round(12 * np.log2(frequencies[rows][band] / 440.0)).astype(int) % 12
    folded = np.eye(12)[classes].T @ kept[band]
    owners = np.searchsorted(edges - edges[0], times, side="right") - 1
    return np.array([folded[:, owners == bar].sum(axis=1) for bar in range(len(edges) - 1)])


def key_fit(chroma: np.ndarray) -> float:
    spread = float(np.std(chroma))
    if spread <= 0:
        return 0.0
    profiles = (KEY_PROFILES - KEY_PROFILES.mean(axis=1, keepdims=True)) / KEY_PROFILES.std(axis=1, keepdims=True)
    return float(np.max(profiles @ ((chroma - chroma.mean()) / spread)) / len(chroma))


def key_clash(outgoing: np.ndarray, incoming: np.ndarray, rate: int, edges: np.ndarray, heard: np.ndarray) -> float | None:
    if int(np.sum(heard)) < MIN_HEARD:
        return None
    first, second = (harmonic_chroma(deck, rate, edges)[heard].sum(axis=0) for deck in (outgoing, incoming))
    if min(float(first.sum()), float(second.sum())) <= 0:
        return None
    return round(min(key_fit(first), key_fit(second)) - key_fit(first + second), 2)


def overlap_change(window: Window, beats: np.ndarray, origin: float, end: float) -> float:
    edges = bar_edges(beats, origin, end)
    if len(edges) < 2:
        return 0.0
    both, early, late = (
        bar_levels(signal, window.rate, edges)
        for signal in (window.outgoing + window.incoming, window.outgoing_dry, window.incoming_dry)
    )
    bump = float(np.max(decibels(both) - decibels(np.maximum(early, late))))
    hole = float(np.max(decibels(np.minimum(early, late)) - decibels(both)))
    return bump if bump >= hole else -hole


def level_change(window: Window, beats: np.ndarray, origin: float, end: float) -> float:
    if end > origin:
        return overlap_change(window, beats, origin, end)
    return cut_step(window.mix, window.rate, origin, bar_seconds(beats))


def scored(beats: np.ndarray, origin: float, end: float) -> tuple[float, float]:
    if end > origin:
        return origin, end
    index = int(np.argmin(np.abs(beats - origin)))
    return float(beats[max(index - CUT_BEATS, 0)]), float(beats[min(index + CUT_BEATS, len(beats) - 1)])


def beat_wander(mix: np.ndarray, rate: int, beats: np.ndarray, tracker: Tracker, span: tuple[float, float]) -> float:
    detected = np.sort(np.asarray(tracker(np.asarray(mix, dtype=np.float32), rate)[0], dtype=np.float64))
    master = beats[(beats >= max(span[0], 0.0)) & (beats < span[1]) & (beats <= len(mix) / rate)]
    if len(master) < 2:
        return 0.0
    periods = spacing(master)
    if len(detected) < 2:
        return float(PAIRING * np.median(periods) * 1000)
    offsets = detected[nearest(master, detected)] - master
    paired = np.abs(offsets) <= PAIRING * periods
    if not paired.any():
        return float(PAIRING * np.median(periods) * 1000)
    kept = offsets[paired]
    return float(np.sqrt(np.mean((kept - np.median(kept)) ** 2)) * 1000)


def within(values: Limits, limits: Limits) -> bool:
    return all(value <= limit for value, limit in zip(astuple(values), astuple(limits)))


def amount(value: float) -> str:
    return f"{value:.0f}" if value >= 9.95 else f"{value:.1f}"


def loudness_note(shift: float, overlap: bool) -> str:
    if overlap:
        return f"level {'rises' if shift > 0 else 'dips'} {abs(shift):.1f} LU in the overlap"
    return f"incoming track {abs(shift):.1f} LU {'louder' if shift > 0 else 'quieter'}"


def judge(
    alignment_ms: float | None,
    drift_ms: float | None,
    double_bass: int,
    loudness_lu: float,
    beat_rms_ms: float | None,
    overlap: bool = True,
    bass_holes: int = 0,
    key_clash: float | None = None,
) -> tuple[Verdict, tuple[str, ...]]:
    measured = Limits(
        abs(alignment_ms or 0.0),
        abs(drift_ms or 0.0),
        double_bass,
        abs(loudness_lu),
        beat_rms_ms or 0.0,
        bass_holes,
        key_clash or 0.0,
    )
    verdict: Verdict = next((name for name, limits in LIMITS.items() if within(measured, limits)), "poor")
    good = LIMITS["good"]
    reasons = (
        (not overlap, "no overlap"),
        (measured.alignment_ms > good.alignment_ms, f"kicks {amount(measured.alignment_ms)} ms apart"),
        (measured.drift_ms > good.drift_ms, f"kicks drift {amount(measured.drift_ms)} ms across the overlap"),
        (double_bass > good.double_bass_beats, f"two basslines for {double_bass} beats"),
        (measured.loudness_lu > good.loudness_lu, loudness_note(loudness_lu, overlap)),
        (measured.beat_rms_ms > good.beat_rms_ms, f"beat wanders {amount(measured.beat_rms_ms)} ms RMS"),
        (bass_holes > good.bass_hole_bars, f"bassline drops out for {bass_holes} bars after the swap"),
        (measured.key_clash > good.key_clash, f"keys clash while both play (fit drops {measured.key_clash:.2f})"),
    )
    return verdict, tuple(note for flagged, note in reasons if flagged)


def bar_seconds(beats: np.ndarray) -> float:
    return BEATS_PER_BAR * float(np.median(np.diff(beats))) if len(beats) > 1 else 2.0


def rounded(values: tuple[float | None, float | None]) -> tuple[float | None, float | None]:
    first, second = (None if value is None else round(value, 2) for value in values)
    return first, second


def ordered(basslines: tuple[tuple[bool, ...], tuple[bool, ...]], order: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    outgoing, incoming = (np.asarray(flags, dtype=bool)[order] for flags in basslines)
    return outgoing, incoming


def check(window: Window, tracker: Tracker | None = None) -> TransitionCheck:
    order = np.argsort(np.asarray(window.beats, dtype=np.float64), kind="stable")
    beats = np.asarray(window.beats, dtype=np.float64)[order] - window.start
    kicks = None if window.kicks is None else np.asarray(window.kicks, dtype=bool)[order]
    basslines = None if window.basslines is None else ordered(window.basslines, order)
    origin, end = window.origin - window.start, window.end - window.start
    overlap = end > origin
    aligned, drift = (
        rounded(alignment(window.outgoing_dry, window.incoming_dry, window.rate, beats, origin, end, kicks))
        if overlap
        else (None, None)
    )
    double = double_bass_beats(window.outgoing, window.incoming, window.rate, beats, origin, end, basslines) if overlap else 0
    shift = round(level_change(window, beats, origin, end), 2)
    wander = None if tracker is None else round(beat_wander(window.mix, window.rate, beats, tracker, scored(beats, origin, end)), 2)
    holes = bass_holes(window.mix, window.rate, beats, origin, window.swap - window.start)
    edges = bar_edges(beats, origin, end)
    heard = heard_together(window.outgoing, window.incoming, window.rate, edges)
    clash = key_clash(window.outgoing, window.incoming, window.rate, edges, heard) if overlap else None
    verdict, notes = judge(aligned, drift, double, shift, wander, overlap, holes, clash)
    return TransitionCheck(
        index=window.index,
        alignment_ms=aligned,
        drift_ms=drift,
        double_bass_beats=double,
        loudness_dev_lu=abs(shift),
        peak_dbtp=round(window.peak_dbtp, 2),
        beat_rms_ms=wander,
        verdict=verdict,
        notes=notes,
        bass_hole_bars=holes,
        heard_bars=int(np.sum(heard)),
        key_clash=clash,
    )


def report(rendered: Rendered, tracker: Tracker | None = None) -> Report:
    checks = tuple(check(window, tracker) for window in rendered.windows)
    verdicts: list[Verdict] = [item.verdict for item in checks]
    worst: Verdict = max(verdicts, key=lambda verdict: RANKS[verdict], default="good")
    return Report(
        seconds=rendered.seconds,
        lufs=rendered.lufs,
        peak_dbtp=rendered.peak_dbtp,
        transitions=checks,
        verdict="poor" if rendered.peak_dbtp > PEAK_CEILING else worst,
    )
