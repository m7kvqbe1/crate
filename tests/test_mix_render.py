import hashlib
import subprocess
import threading
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import cache
from itertools import pairwise
from pathlib import Path

import numpy as np
import pyloudnorm
import pytest
import synth
from scipy.signal import butter, hilbert, sosfiltfilt

from crate import downloads, models
from crate.config import Config
from crate.mix import audio, qa, render, timeline, transitions
from crate.mix.model import (
    BEATS_PER_BAR,
    QA_RATE,
    SAMPLE_RATE,
    Analysis,
    Choice,
    Deck,
    Grid,
    Kind,
    Rendered,
    RenderOptions,
    Structure,
    Timeline,
    Transition,
)

MODELS = Config().models_dir
PREVIEW = RenderOptions(high_quality=False, stems=False)
TOLERANCE_MS = 3.0


@dataclass(frozen=True)
class Spec:
    bpm: float
    bars: int
    intro: int
    outro: int
    lead: float
    seed: int
    tone: float
    wander: float = 0.0
    steps: tuple[tuple[int, int, float], ...] = ()


SPECS: dict[str, Spec] = {
    "a": Spec(122.0, 32, 8, 8, 0.4, 1, 220.0),
    "wandering": Spec(124.0, 32, 8, 8, 0.5, 4, 294.0, 0.006),
    "stepped": Spec(124.0, 32, 8, 8, 0.5, 5, 294.0, 0.0, ((12, 20, 0.012),)),
    "b": Spec(125.0, 32, 8, 8, 0.7, 2, 330.0),
    "c": Spec(124.0, 24, 4, 4, 0.2, 3, 262.0),
    "kicks a": Spec(122.0, 8, 8, 0, 0.4, 1, 220.0),
    "kicks b": Spec(125.0, 8, 8, 0, 0.7, 2, 330.0),
}


@dataclass(frozen=True)
class Mixed:
    planned: Timeline
    rendered: Rendered
    decoded: np.ndarray
    stages: tuple[tuple[str, float], ...]
    files: tuple[str, ...]


@cache
def made(name: str) -> synth.Synth:
    spec = SPECS[name]
    return synth.track(
        spec.bpm,
        spec.bars,
        spec.intro,
        spec.outro,
        (),
        spec.lead,
        seed=spec.seed,
        tone=spec.tone,
        wander=spec.wander,
        wander_seconds=20.0,
        steps=spec.steps,
    )


def decoder(path: str) -> np.ndarray:
    return made(path).audio


def deck(name: str, tempo: float, gain_db: float = 0.0) -> Deck:
    track = made(name)
    flat = (0.0,) * track.bars
    outro = track.bars - track.outro
    shape = Structure(track.bars, track.intro, track.intro, outro, outro, 0, (), flat, flat, flat, flat, flat)
    choice = Choice(name, "Synth", name, "8A", track.bpm, "House", 0.5, 0.5, tempo, "build", "start", 60.0)
    beats = np.arange(-BEATS_PER_BAR, (track.bars + 1) * BEATS_PER_BAR)
    knots = zip((track.bar_zero + beats * track.period).tolist(), track.drift(beats).tolist())
    grid = Grid(track.bpm, track.bar_zero, True, 0.0, 1.0, tuple(knots) if track.wander or track.steps else ())
    return Deck(choice, Analysis(name, track.audio.shape[-1] / SAMPLE_RATE, grid, shape, -14.0, -1.0), tempo, 0, gain_db)


def step(kind: Kind, exit_bar: int, entry_bar: int, overlap: int, swap: int, gap: int = 0, vocal: bool = False) -> Transition:
    outgoing, incoming = transitions.recipe(kind, overlap, swap, vocal=vocal)
    return Transition(kind, exit_bar, entry_bar, overlap, gap, swap, outgoing, incoming, (), 0.0)


def blend_timeline(vocal: bool = False) -> Timeline:
    decks = (deck("a", 123.0), deck("b", 124.5))
    return timeline.build(decks, (step("blend", 32, 0, 16, 8, vocal=vocal),), 0, 32, transitions.closing_lanes(decks[-1], 32))


def uneven_timeline(name: str) -> Timeline:
    decks = (deck("a", 123.0), deck(name, 123.5))
    return timeline.build(decks, (step("blend", 32, 0, 16, 8),), 0, 32, transitions.closing_lanes(decks[-1], 32))


def stop_timeline(kind: Kind) -> Timeline:
    decks = (deck("a", 123.0), deck("c", 124.0))
    return timeline.build(decks, (step(kind, 24, 0, 0, transitions.STOPS[kind], transitions.STOPS[kind]),), 0, 24, ())


def onsets(signal: np.ndarray, expected: np.ndarray, half_window: float = 0.05) -> np.ndarray:
    mono = np.atleast_2d(signal).mean(axis=0).astype(np.float64)
    envelope = np.abs(hilbert(sosfiltfilt(butter(4, 150.0, "low", fs=SAMPLE_RATE, output="sos"), mono)))
    width = int(half_window * SAMPLE_RATE)
    starts = np.round(np.asarray(expected) * SAMPLE_RATE).astype(int) - width
    columns = np.arange(2 * width)
    rows = envelope[np.clip(starts[:, None] + columns[None, :], 0, len(envelope) - 1)]
    picked = np.arange(len(rows))
    peak = np.argmax(rows, axis=1)
    trough = np.argmin(np.where(columns[None, :] <= peak[:, None], rows, np.inf), axis=1)
    level = rows[picked, trough] + 0.5 * (rows[picked, peak] - rows[picked, trough])
    first = np.argmax((rows >= level[:, None]) & (columns[None, :] >= trough[:, None]), axis=1)
    before, after = rows[picked, np.maximum(first - 1, 0)], rows[picked, first]
    share = np.clip((level - before) / np.maximum(after - before, 1e-12), 0.0, 1.0)
    return (starts + first - 1 + share) / SAMPLE_RATE


@cache
def detector_bias(name: str) -> float:
    track = made(name)
    truth = np.array([track.beat_time(beat) for beat in range(track.bars * 4)])
    return float(np.median(onsets(track.audio, truth) - truth))


def kick_errors_ms(planned: Timeline, decoded: np.ndarray, owners: np.ndarray, skip_end: int) -> np.ndarray:
    beats = np.arange(1, len(planned.beat_seconds) - skip_end)
    expected = planned.clock[beats] + np.array(
        [detector_bias(planned.placements[owner].deck.choice.path) for owner in owners[beats]]
    )
    return (onsets(decoded, expected) - expected) * 1000


def low_energy_db(signal: np.ndarray, start: float, stop: float) -> float:
    low = sosfiltfilt(butter(4, 120.0, "low", fs=QA_RATE, output="sos"), signal.astype(np.float64))
    return float(10 * np.log10(np.sum(low[int(start * QA_RATE) : int(stop * QA_RATE)] ** 2) + 1e-20))


def rendered_in(folder: Path, planned: Timeline, options: RenderOptions) -> Mixed:
    stages: list[tuple[str, float]] = []
    lock = threading.Lock()

    def progress(stage: str, share: float) -> None:
        with lock:
            stages.append((stage, share))

    result = render.render(planned, options, folder, folder / "models", progress, decoder)
    files = tuple(sorted(path.name for path in folder.iterdir()))
    return Mixed(planned, result, audio.decode(str(result.path)), tuple(stages), files)


@pytest.fixture(scope="module")
def blend(tmp_path_factory: pytest.TempPathFactory) -> Mixed:
    return rendered_in(tmp_path_factory.mktemp("blend"), blend_timeline(), PREVIEW)


@pytest.mark.parametrize("name", ["wandering", "stepped"])
def test_a_deck_whose_timing_is_uneven_still_lands_every_kick_on_the_clock(tmp_path: Path, name: str) -> None:
    mixed = rendered_in(tmp_path, uneven_timeline(name), PREVIEW)
    planned = mixed.planned
    swap = planned.origins[0] + 4 * planned.transitions[0].swap_bar
    owners = (np.arange(len(planned.beat_seconds) + 1) >= swap).astype(int)
    errors = kick_errors_ms(planned, mixed.decoded, owners, 4)
    assert len(errors) > 180
    assert np.max(np.abs(errors)) <= TOLERANCE_MS


def test_every_kick_lands_on_the_master_clock(blend: Mixed) -> None:
    planned = blend.planned
    swap = planned.origins[0] + 4 * planned.transitions[0].swap_bar
    owners = (np.arange(len(planned.beat_seconds) + 1) >= swap).astype(int)
    errors = kick_errors_ms(planned, blend.decoded, owners, 4)
    assert len(errors) > 180
    assert np.max(np.abs(errors)) <= TOLERANCE_MS


def test_mix_lasts_as_long_as_the_timeline(blend: Mixed) -> None:
    seconds = blend.planned.seconds
    assert blend.rendered.seconds == pytest.approx(seconds, abs=1 / SAMPLE_RATE)
    assert blend.decoded.shape[-1] / SAMPLE_RATE == pytest.approx(seconds, abs=0.05)


def test_master_hits_the_loudness_target_under_the_ceiling(blend: Mixed) -> None:
    assert blend.rendered.lufs == pytest.approx(-14.0, abs=0.5)
    assert blend.rendered.peak_dbtp <= -0.7


def test_reports_loudness_and_peak_of_the_mp3_itself(blend: Mixed) -> None:
    assert blend.rendered.lufs == pytest.approx(audio.integrated_lufs(blend.decoded), abs=0.006)
    assert blend.rendered.peak_dbtp == pytest.approx(audio.true_peak_db(blend.decoded), abs=0.006)


def test_after_the_swap_only_the_incoming_deck_carries_bass(blend: Mixed) -> None:
    window = blend.rendered.windows[0]
    beat = 60.0 / 124.0
    origin, swap, end = (moment - window.start for moment in (window.origin, window.swap, window.end))
    outgoing_after, incoming_after = (low_energy_db(deck, swap + beat, end) for deck in (window.outgoing, window.incoming))
    outgoing_before, incoming_before = (low_energy_db(deck, origin, swap - beat) for deck in (window.outgoing, window.incoming))
    assert outgoing_after < incoming_after - 25
    assert incoming_before < outgoing_before - 25
    assert qa.check(window).double_bass_beats <= 2


def test_windows_cover_each_transition_with_context(blend: Mixed) -> None:
    window = blend.rendered.windows[0]
    clock = blend.planned.clock
    origin = blend.planned.origins[0]
    arrays = (window.outgoing_dry, window.incoming_dry, window.outgoing, window.incoming, window.mix)
    assert len(blend.rendered.windows) == 1
    assert (window.index, window.rate) == (1, QA_RATE)
    assert (window.origin, window.swap, window.end) == pytest.approx((clock[origin], clock[origin + 32], clock[origin + 64]))
    assert window.beats == pytest.approx(tuple(clock[origin - 32 : origin + 64 + 32 + 1]))
    assert window.start == pytest.approx(clock[origin - 32], abs=1 / SAMPLE_RATE)
    span = round(clock[origin + 96] * SAMPLE_RATE) - round(clock[origin - 32] * SAMPLE_RATE)
    assert {len(array) for array in arrays} == {-(-span // 2)}
    assert all(np.sqrt(np.mean(np.square(array))) > 1e-3 for array in arrays)


def test_the_mastered_transition_has_nothing_to_note(blend: Mixed) -> None:
    checked = qa.report(blend.rendered)
    assert checked.transitions[0].notes == ()
    assert abs(checked.transitions[0].alignment_ms) <= 2.0


def test_reports_progress_from_rendering_to_mastering(blend: Mixed) -> None:
    stages = blend.stages
    assert [stage for stage, _ in stages[:3]] == ["rendering 0/2", "rendering 1/2", "rendering 2/2"]
    assert [stage for stage, _ in stages[3:]] == ["levelling", "encoding", "measuring", "mastered"]
    assert [share for _, share in stages] == sorted(share for _, share in stages)
    assert (stages[0][1], stages[-1][1]) == pytest.approx(render.RENDERING[:1] + render.MASTERING[1:])


def test_cleans_up_the_scratch_buffers(blend: Mixed) -> None:
    assert blend.files == ("mix.mp3",)


def test_never_names_its_scratch_buffers_in_the_folder(tmp_path: Path) -> None:
    seen: list[str] = []

    def progress(stage: str, share: float) -> None:
        seen.extend(path.name for path in tmp_path.iterdir() if path.suffix != ".mp3")

    render.render(blend_timeline(), PREVIEW, tmp_path, tmp_path / "models", progress, decoder)
    assert seen == []


@pytest.mark.parametrize(("hz", "right"), [(1000.0, -1.0), (15000.0, 1.0)], ids=["out of phase", "above the QA band"])
def test_measures_each_transition_peak_on_the_stereo_master(hz: float, right: float) -> None:
    samples = 2 * SAMPLE_RATE
    faded = np.minimum(1.0, np.minimum(np.arange(samples), np.arange(samples)[::-1]) / (SAMPLE_RATE / 10))
    tone = (0.5 * faded * np.sin(2 * np.pi * hz * np.arange(samples) / SAMPLE_RATE)).astype(np.float32)
    quiet = np.zeros(2 * QA_RATE, dtype=np.float32)
    span = render.Span(1, 0, samples, (0.0, 0.5, 1.0, 1.5), 0.0, 0.5, 1.0)
    measured = render.window(span, {0: {1: (quiet, quiet)}, 1: {1: (quiet, quiet)}}, np.stack([tone, right * tone]))
    assert measured.peak_dbtp == pytest.approx(20 * np.log10(0.5), abs=0.5)


def test_serialised_stretches_never_overlap() -> None:
    running: list[int] = []
    overlaps: list[int] = []
    lock = threading.Lock()

    def inner(signal: np.ndarray, factor: float | np.ndarray, semitones: float, high_quality: bool) -> render.Stretched:
        with lock:
            running.append(1)
            overlaps.append(len(running))
        threading.Event().wait(0.01)
        with lock:
            running.pop()
        return signal, render.stretch.predictor(signal.shape[-1], factor)

    guarded = render.serialised(inner)
    with ThreadPoolExecutor(max_workers=4) as pool:
        done = list(pool.map(lambda _: guarded(np.zeros((2, 8), np.float32), 1.0, 0.0, True), range(8)))
    assert len(done) == 8
    assert max(overlaps) == 1


def test_beat_positions_invert_the_master_clock() -> None:
    planned = blend_timeline()
    start = 12_345
    found = render.beat_positions(planned, start, round(planned.clock[-1] * SAMPLE_RATE) - start)
    beats = np.arange(1, len(planned.clock) - 1)
    probes = planned.clock[beats] * SAMPLE_RATE - start
    assert np.interp(probes, np.arange(len(found)), found) == pytest.approx(beats, abs=1e-6)


def test_stream_decodes_in_blocks_matching_a_full_decode(tmp_path: Path) -> None:
    path = tmp_path / "clip.mp3"
    audio.write_mp3(path, [noise(3.5, 0.1)])
    blocks = list(audio.stream(str(path), seconds=1))
    assert [block.shape for block in blocks] == [(2, SAMPLE_RATE)] * 3 + [(2, SAMPLE_RATE // 2)]
    assert np.array_equal(np.concatenate(blocks, axis=-1), audio.decode(str(path)))


def test_stream_raises_when_ffmpeg_fails(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        list(audio.stream(str(tmp_path / "missing.mp3")))


@pytest.mark.parametrize("target", [-30.0, -14.0, -9.0])
def test_mp3_overshoot_is_pulled_back_under_the_ceiling(tmp_path: Path, target: float) -> None:
    mix = np.concatenate([made("kicks a").audio, made("kicks b").audio], axis=-1)
    master = np.zeros_like(mix)
    gain = target - audio.integrated_lufs(mix)
    render.limit(mix, master, gain, -1.0)
    peak = render.peaked(tmp_path / "mix.mp3", mix, master, gain, -1.0)
    assert peak <= -1.0 + render.PEAK_TOLERANCE
    assert peak == pytest.approx(audio.true_peak_db(audio.decode(str(tmp_path / "mix.mp3"))), abs=1e-9)
    assert np.array_equal(master, audio.decode(str(tmp_path / "mix.mp3")))


def test_reload_fills_the_master_from_the_mp3_and_silences_the_rest(tmp_path: Path) -> None:
    path = tmp_path / "short.mp3"
    audio.write_mp3(path, [noise(1.0, 0.1)])
    master = np.ones((2, 2 * SAMPLE_RATE), np.float32)
    render.reload(path, master)
    assert np.array_equal(master[:, :SAMPLE_RATE], audio.decode(str(path)))
    assert not master[:, SAMPLE_RATE:].any()


def test_high_quality_render_keeps_kicks_on_the_clock(tmp_path: Path) -> None:
    decks = (deck("kicks a", 123.0), deck("kicks b", 124.0))
    planned = timeline.build(decks, (step("blend", 6, 0, 4, 2),), 0, 6, ())
    mixed = rendered_in(tmp_path, planned, RenderOptions(high_quality=True, stems=False))
    swap = planned.origins[0] + 4 * planned.transitions[0].swap_bar
    owners = (np.arange(len(planned.beat_seconds) + 1) >= swap).astype(int)
    errors = kick_errors_ms(planned, mixed.decoded, owners, 1)
    assert len(planned.beat_seconds) == 32
    assert np.max(np.abs(errors)) <= TOLERANCE_MS
    assert mixed.rendered.peak_dbtp <= -0.7


def per_beat_rms(signal: np.ndarray, start: int, moments: np.ndarray) -> np.ndarray:
    edges = np.round(moments * SAMPLE_RATE).astype(int) - start
    mono = np.atleast_2d(signal).mean(axis=0).astype(np.float64)
    return np.array([np.sqrt(np.mean(mono[low:high] ** 2)) for low, high in pairwise(edges)])


def test_vocals_are_removed_on_the_source_before_stretching() -> None:
    planned = blend_timeline(vocal=True)
    calls: list[int] = []

    def separate(span: np.ndarray) -> np.ndarray:
        calls.append(span.shape[-1])
        return 0.5 * span

    source = decoder("a")
    plain = render.play(planned, 0, RenderOptions(high_quality=False, stems=False), source, separate)
    removed = render.play(planned, 0, RenderOptions(high_quality=False, stems=True), source, separate)
    clock = planned.clock
    outgoing = planned.placements[0]
    fade_start, fade_end = (planned.origins[0] + 4 * bar for bar in (7, 8))
    tail_beats = outgoing.end_beat + 4 * render.ROLL_BARS - fade_start
    spoken = (tail_beats * 60 / SPECS["a"].bpm + render.STEM_MARGIN_SECONDS) * SAMPLE_RATE
    assert calls == [pytest.approx(spoken, abs=2 * render.STEM_PROBE)]
    assert plain.start == removed.start
    cut = round(clock[fade_start] * SAMPLE_RATE) - plain.start - SAMPLE_RATE // 4
    assert np.array_equal(plain.wet[:, :cut], removed.wet[:, :cut])
    after = clock[fade_end : outgoing.end_beat - 4]
    ratio = per_beat_rms(removed.wet, removed.start, after) / per_beat_rms(plain.wet, plain.start, after)
    assert ratio == pytest.approx(np.full(len(ratio), 0.5), abs=0.02)


@pytest.mark.parametrize(("stems", "vocal"), [(False, True), (True, False)])
def test_skips_separation_unless_stems_are_on_and_a_lane_asks(stems: bool, vocal: bool) -> None:
    planned = blend_timeline(vocal=vocal)

    def separate(span: np.ndarray) -> np.ndarray:
        raise AssertionError("separation should not run")

    options = RenderOptions(high_quality=False, stems=stems)
    assert render.separator(planned, options, MODELS) is None
    assert render.play(planned, 0, options, decoder("a"), separate).wet.shape[0] == 2


def test_separator_is_built_lazily_only_when_a_lane_needs_it(tmp_path: Path) -> None:
    (tmp_path / render.VOCAL_MODEL).write_bytes(b"weights")
    found = render.separator(blend_timeline(vocal=True), RenderOptions(stems=True), tmp_path)
    assert isinstance(found, render.Separator)
    assert "model" not in vars(found)


def test_separator_downloads_its_model_before_rendering_starts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    weights = bytes(2_000_000)
    source = tmp_path / "published.safetensors"
    source.write_bytes(weights)
    monkeypatch.setattr(render, "VOCAL_MODEL_URL", source.as_uri())
    monkeypatch.setitem(models.CHECKSUMS, render.VOCAL_MODEL, hashlib.sha256(weights).hexdigest())
    stages: list[tuple[str, float]] = []

    found = render.separator(blend_timeline(vocal=True), RenderOptions(stems=True), tmp_path / "models", lambda *stage: stages.append(stage))

    assert isinstance(found, render.Separator)
    assert (tmp_path / "models" / render.VOCAL_MODEL).read_bytes() == weights
    assert stages == [(f"downloading the vocal model ({got} of 2 MB)", render.RENDERING[0]) for got in range(3)]


def trimmed_timeline(trim_db: float) -> Timeline:
    decks = (deck("a", 123.0), deck("b", 124.5))
    outgoing, incoming = transitions.recipe("blend", 16, 8, trim_db=trim_db)
    chosen = Transition("blend", 32, 0, 16, 0, 8, outgoing, incoming, (), 0.0)
    return timeline.build(decks, (chosen,), 0, 32, transitions.closing_lanes(decks[-1], 32))


@pytest.mark.parametrize(("first", "last", "expected_db"), [(8, 56, 3.0), (116, 124, 0.0)], ids=["held through the overlap", "released"])
def test_the_dry_copy_keeps_the_incoming_trim_the_overlap_is_judged_against(first: int, last: int, expected_db: float) -> None:
    planned = trimmed_timeline(3.0)
    plain, trimmed = (render.play(trimmed_timeline(trim_db), 1, PREVIEW, decoder("b")) for trim_db in (0.0, 3.0))
    moments = planned.clock[planned.origins[0] + first : planned.origins[0] + last + 1]
    ratio = per_beat_rms(trimmed.dry, trimmed.start, moments) / per_beat_rms(plain.dry, plain.start, moments)
    assert 20 * np.log10(ratio) == pytest.approx(np.full(len(ratio), expected_db), abs=0.1)


def test_echo_out_tail_repeats_halving_each_beat_then_mutes() -> None:
    planned = stop_timeline("echo_out")
    played = render.play(planned, 0, PREVIEW, decoder("a"))
    origin = planned.origins[0]
    moments = planned.clock[origin : origin + 15]
    tail = per_beat_rms(played.wet, played.start, moments)
    assert played.wet.shape[-1] > played.dry.shape[-1] + 8 * SAMPLE_RATE * 60 / 123
    assert 20 * np.log10(tail[1:10] / tail[:9]) == pytest.approx(np.full(9, 20 * np.log10(0.5)), abs=1.0)
    assert np.max(tail[13:]) == 0.0


@pytest.mark.parametrize(("kind", "ramp_ms"), [("cut", 10.0), ("blend", 5.0), ("echo_out", 5.0)])
def test_gates_each_deck_with_short_ramps_and_longer_ones_at_a_cut(kind: Kind, ramp_ms: float) -> None:
    planned = stop_timeline(kind) if kind != "blend" else blend_timeline()
    outgoing, incoming = planned.placements
    ramp = ramp_ms / 1000 * SAMPLE_RATE
    closes = planned.clock[outgoing.end_beat] * SAMPLE_RATE
    opens = planned.clock[incoming.start_beat] * SAMPLE_RATE
    start = round(min(closes, opens) - 2 * ramp)
    samples = round(abs(closes - opens) + 4 * ramp)
    out_gate = render.gate(planned, 0, start, samples)
    in_gate = render.gate(planned, 1, start, samples)
    position = start + np.arange(samples)
    assert np.all(out_gate[position < closes - ramp - 1] == 1.0) and np.all(out_gate[position >= closes] == 0.0)
    assert np.all(in_gate[position < opens - ramp] == 0.0) and np.all(in_gate[position >= opens] == 1.0)
    assert np.all(np.diff(out_gate) <= 0) and np.all(np.diff(in_gate) >= 0)


def test_cut_crossfades_the_decks_with_complementary_gates() -> None:
    planned = stop_timeline("cut")
    boundary = round(planned.clock[planned.origins[0]] * SAMPLE_RATE)
    start = boundary - 1000
    total = render.gate(planned, 0, start, 2000) + render.gate(planned, 1, start, 2000)
    assert total == pytest.approx(np.ones(2000), abs=1e-6)


def test_tempo_map_follows_the_master_clock_beat_by_beat() -> None:
    planned = blend_timeline()
    placement = planned.placements[1]
    grid = placement.deck.analysis.grid
    first, stop = render.source_window(placement)
    factor = render.tempo_map(placement, planned, first, stop - first, high_quality=False)
    assert isinstance(factor, np.ndarray)
    beats = np.arange(-4, 4 * placement.last_bar + 4)
    master = np.clip(placement.start_beat + beats - 4 * placement.first_bar, placement.start_beat, placement.end_beat - 1)
    expected = grid.period / np.asarray(planned.beat_seconds)[master]
    probes = np.round((grid.bar_zero + (beats + 0.5) * grid.period) * SAMPLE_RATE).astype(int) - first
    assert factor[np.clip(probes + render.stretch.LEAD[False], 0, len(factor) - 1)] == pytest.approx(expected)
    assert factor[0] == pytest.approx(expected[0])
    assert factor[-1] == pytest.approx(expected[-1])


def test_tempo_map_is_a_plain_factor_without_a_ramp() -> None:
    planned = stop_timeline("cut")
    placement = planned.placements[0]
    first, stop = render.source_window(placement)
    assert render.tempo_map(placement, planned, first, stop - first, True) == pytest.approx(123.0 / 122.0)


@pytest.mark.parametrize(
    ("first", "stop", "expected"),
    [
        (-3, 4, [0, 0, 0, 1, 2, 3, 4]),
        (2, 5, [3, 4, 5]),
        (4, 8, [5, 6, 0, 0]),
        (-4, -1, [0, 0, 0]),
        (8, 10, [0, 0]),
        (-1, 7, [0, 1, 2, 3, 4, 5, 6, 0]),
    ],
)
def test_excerpt_pads_outside_the_file_with_silence(first: int, stop: int, expected: list[int]) -> None:
    signal = np.tile(np.arange(1, 7, dtype=np.float32), (2, 1))
    found = render.excerpt(signal, first, stop)
    assert found.dtype == np.float32
    assert found.tolist() == [expected, expected]


def test_spans_bracket_each_transition_with_eight_bars() -> None:
    decks = (deck("a", 123.0), deck("b", 124.5), deck("c", 124.0))
    chain = (step("blend", 32, 0, 16, 8), step("echo_out", 28, 0, 0, 1, 1))
    planned = timeline.build(decks, chain, 0, 24, ())
    clock = planned.clock
    first, second = render.spans(planned)
    echo_origin = planned.origins[1]
    assert (first.index, second.index) == (1, 2)
    assert (second.origin, second.swap, second.end) == pytest.approx(
        (clock[echo_origin], clock[echo_origin + 4], clock[echo_origin])
    )
    assert (second.start, second.stop) == (
        round(clock[echo_origin - 32] * SAMPLE_RATE),
        round(clock[echo_origin + 32] * SAMPLE_RATE),
    )
    assert (first.start, first.stop) == (round(clock[32] * SAMPLE_RATE), round(clock[160] * SAMPLE_RATE))


def overlap_span() -> render.Span:
    return render.Span(1, 0, 20 * SAMPLE_RATE, tuple((np.arange(41) * 0.5).tolist()), 4.0, 8.0, 16.0)


def hiss(seed: int) -> np.ndarray:
    return (0.1 * np.random.default_rng(seed).standard_normal(20 * QA_RATE)).astype(np.float32)


def excess_db(outgoing: tuple[np.ndarray, np.ndarray], incoming: tuple[np.ndarray, np.ndarray], span: render.Span) -> float:
    edges = qa.bar_edges(np.asarray(span.beats), span.origin, span.end)
    both, early, late = (qa.bar_levels(signal, QA_RATE, edges) for signal in (outgoing[1] + incoming[1], outgoing[0], incoming[0]))
    return float(np.max(qa.decibels(both) - qa.decibels(np.maximum(early, late))))


@pytest.mark.parametrize(
    ("seeds", "level", "before", "after", "gain"),
    [((1, 1), 1.0, 6.0, 1.0, 10 ** (render.RIDE_ALLOWANCE_DB / 20) / 2), ((1, 2), 0.5, -3.0, -3.0, 1.0)],
    ids=["two decks in phase at full level", "two quieter decks"],
)
def test_rides_an_overlap_down_to_within_a_decibel_of_the_louder_deck(
    seeds: tuple[int, int], level: float, before: float, after: float, gain: float
) -> None:
    span = overlap_span()
    outgoing, incoming = hiss(seeds[0]), hiss(seeds[1])
    found = {0: {1: (outgoing, outgoing * level)}, 1: {1: (incoming, incoming * level)}}
    mix = np.ones((2, span.stop), dtype=np.float32)
    ridden = render.ridden(found, (span,), mix)
    assert excess_db(found[0][1], found[1][1], span) == pytest.approx(before, abs=0.1)
    assert excess_db(ridden[0][1], ridden[1][1], span) == pytest.approx(after, abs=0.1)
    assert ridden[0][1][0] is outgoing
    assert mix[:, 5 * SAMPLE_RATE : 15 * SAMPLE_RATE] == pytest.approx(gain, abs=1e-4)
    assert np.all(mix[:, : int(3.4 * SAMPLE_RATE)] == 1.0) and np.all(mix[:, int(16.6 * SAMPLE_RATE) :] == 1.0)


def test_leaves_a_transition_without_an_overlap_alone() -> None:
    span = replace(overlap_span(), end=4.0)
    found = {0: {1: (hiss(1), hiss(1))}, 1: {1: (hiss(1), hiss(1))}}
    mix = np.ones((2, span.stop), dtype=np.float32)
    ridden = render.ridden(found, (span,), mix)
    assert np.all(mix == 1.0)
    assert np.array_equal(ridden[1][1][1], found[1][1][1])


def with_kicks(found: Deck, blocks: tuple[int, ...]) -> Deck:
    grid = replace(found.analysis.grid, kicks=blocks)
    return replace(found, analysis=replace(found.analysis, grid=grid))


def test_spans_mark_the_beats_where_both_decks_kick() -> None:
    decks = (with_kicks(deck("a", 123.0), (4, 5, 6)), with_kicks(deck("b", 124.5), (1, 2, 3)))
    span = render.spans(timeline.build(decks, (step("blend", 32, 0, 16, 8),), 0, 32, ()))[0]
    assert span.kicks == tuple(80 <= beat < 112 for beat in range(32, 161))


def with_low(found: Deck, low: tuple[float, ...]) -> Deck:
    shape = replace(found.analysis.structure, low=low)
    return replace(found, analysis=replace(found.analysis, structure=shape))


def test_spans_mark_the_beats_where_each_deck_plays_a_bassline() -> None:
    first, second = deck("a", 123.0), deck("b", 124.5)
    outgoing = tuple(-10.0 if bar >= 24 else 0.0 for bar in range(first.analysis.structure.bars))
    incoming = tuple(-10.0 if bar < 4 else 0.0 for bar in range(second.analysis.structure.bars))
    planned = timeline.build((with_low(first, outgoing), with_low(second, incoming)), (step("blend", 32, 0, 16, 8),), 0, 32, ())
    span = render.spans(planned)[0]
    beats = range(32, 161)
    assert span.basslines == (tuple(beat < 96 for beat in beats), tuple(beat >= 80 for beat in beats))


def test_spans_have_no_kick_map_when_a_deck_lacks_one() -> None:
    assert render.spans(blend_timeline())[0].kicks is None


def noise(seconds: float, level: float = 0.05, seed: int = 0) -> np.ndarray:
    return (np.random.default_rng(seed).standard_normal((2, int(seconds * SAMPLE_RATE))) * level).astype(np.float32)


def gapped() -> np.ndarray:
    return np.concatenate([noise(3.0, level, seed) for seed, level in enumerate((0.2, 0.0, 0.002, 0.2, 1e-5, 0.05))], axis=-1)


SIGNALS = {
    "noise": lambda: noise(10.0),
    "mono tone": lambda: (0.1 * np.sin(2 * np.pi * 997 * np.arange(5 * SAMPLE_RATE) / SAMPLE_RATE)).astype(np.float32),
    "partial last block": lambda: noise(1.06, 0.1),
    "one block": lambda: noise(0.4, 0.1),
    "gated gaps": gapped,
    "synth house": lambda: made("c").audio,
    "across chunks": lambda: noise(13.0, 0.3),
}


@pytest.mark.parametrize("name", SIGNALS)
def test_integrated_loudness_matches_pyloudnorm(name: str) -> None:
    signal = SIGNALS[name]()
    expected = pyloudnorm.Meter(SAMPLE_RATE).integrated_loudness(signal.astype(np.float64).T)
    assert audio.integrated_lufs(signal) == pytest.approx(expected, abs=0.02)


@pytest.mark.parametrize(("signal", "expected"), [(np.zeros((2, SAMPLE_RATE), np.float32), -70.0), (noise(0.3), -70.0)])
def test_integrated_loudness_floors_silence_and_short_input(signal: np.ndarray, expected: float) -> None:
    assert audio.integrated_lufs(signal) == expected


def test_integrated_loudness_streams_a_memmap_without_a_float64_copy(tmp_path: Path) -> None:
    signal = noise(120.0, 0.1)
    mapped = np.memmap(tmp_path / "mix.f32", dtype=np.float32, mode="w+", shape=signal.shape)
    mapped[:] = signal
    tracemalloc.start()
    measured = audio.integrated_lufs(mapped)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert peak < signal.nbytes / 2
    assert measured == pytest.approx(pyloudnorm.Meter(SAMPLE_RATE).integrated_loudness(signal.astype(np.float64).T), abs=0.02)


def test_downloads_a_missing_vocal_model(tmp_path: Path) -> None:
    source = tmp_path / "published.safetensors"
    source.write_bytes(b"weights")

    downloaded = render.ensure_vocal_model(tmp_path / "models", source.as_uri(), hashlib.sha256(b"weights").hexdigest())

    assert downloaded == tmp_path / "models" / render.VOCAL_MODEL
    assert [path.read_bytes() for path in downloaded.parent.iterdir()] == [b"weights"]


def test_throws_away_a_vocal_model_that_does_not_match_its_checksum(tmp_path: Path) -> None:
    source = tmp_path / "published.safetensors"
    source.write_bytes(b"tampered")

    with pytest.raises(downloads.DownloadError, match=f"{render.VOCAL_MODEL} didn't match its checksum"):
        render.ensure_vocal_model(tmp_path / "models", source.as_uri(), hashlib.sha256(b"weights").hexdigest())

    assert list((tmp_path / "models").iterdir()) == []


@pytest.mark.skipif(not (MODELS / render.VOCAL_MODEL).exists(), reason="Demucs vocal model not downloaded")
def test_demucs_finds_almost_no_vocal_in_an_instrumental_clip() -> None:
    pytest.importorskip("demucs")
    track = made("b")
    clip = np.ascontiguousarray(track.audio[:, : 20 * SAMPLE_RATE])
    separator = render.Separator(MODELS)
    vocals = separator(clip)
    model = separator.model
    again = separator(clip[:, : 5 * SAMPLE_RATE])
    assert vocals.shape == clip.shape and vocals.dtype == np.float32
    assert separator.model is model
    assert again.shape == (2, 5 * SAMPLE_RATE)
    assert 10 * np.log10(np.mean(vocals.astype(np.float64) ** 2) / np.mean(clip.astype(np.float64) ** 2)) < -20
