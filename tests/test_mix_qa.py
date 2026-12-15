from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import cache, partial
from pathlib import Path

import numpy as np
import pytest
import synth
from scipy.signal import butter, resample_poly, sosfiltfilt

from crate_sort.mix import onsets, qa
from crate_sort.mix.audio import true_peak_db
from crate_sort.mix.model import QA_RATE, SAMPLE_RATE, Rendered, TransitionCheck, Window

BPM = 124.0
PERIOD = 60.0 / BPM
BAR = 4 * PERIOD
START = 30.0
ORIGIN, SWAP, END, LENGTH = 8 * BAR, 16 * BAR, 24 * BAR, 32 * BAR
SAMPLES = round(LENGTH * QA_RATE)
TIMES = np.arange(SAMPLES) / QA_RATE
MASTER = np.arange(129) * PERIOD
SHAPES = {
    "full": lambda signal: signal,
    "hats only": lambda signal: sosfiltfilt(butter(4, 2000, "highpass", fs=QA_RATE, output="sos"), signal),
    "kick and bass only": lambda signal: sosfiltfilt(butter(4, 150, "lowpass", fs=QA_RATE, output="sos"), signal),
}


@cache
def deck(
    lead: float,
    bpm: float = BPM,
    seed: int = 0,
    tone: float = 220.0,
    intro: int = 0,
    outro: int = 0,
    bars: int = 33,
    breakdowns: tuple[tuple[int, int], ...] = (),
    steps: tuple[tuple[int, int, float], ...] = (),
    bass_level: float = 1.0,
) -> np.ndarray:
    made = synth.track(
        bpm=bpm,
        bars=bars,
        intro=intro,
        outro=outro,
        breakdowns=breakdowns,
        lead=lead,
        seed=seed,
        tone=tone,
        steps=steps,
        bass_level=bass_level,
    )
    mono = resample_poly(made.audio[0].astype(np.float64), QA_RATE, SAMPLE_RATE)
    return np.pad(mono, (0, max(SAMPLES - len(mono), 0)))[:SAMPLES]


def ramp(start: float, stop: float) -> np.ndarray:
    return np.clip((TIMES - start) / (stop - start), 0.0, 1.0)


def processed(dry: np.ndarray, low_gain: np.ndarray, fader: np.ndarray) -> np.ndarray:
    low = sosfiltfilt(butter(4, 180, "lowpass", fs=QA_RATE, output="sos"), dry)
    return (dry - low + low * low_gain) * fader


@dataclass(frozen=True)
class Setup:
    lag: float = 0.0
    spectrum: str = "full"
    lows: str = "swap"
    drums: bool = False
    bpm: float = BPM
    incoming_intro: int = 0
    incoming_tone: float = 330.0
    incoming_breakdowns: tuple[tuple[int, int], ...] = ()
    incoming_bass_level: float = 1.0
    outgoing_outro: int = 0


@cache
def window(setup: Setup) -> Window:
    outgoing_dry = deck(0.0, outro=25) if setup.drums else deck(0.0, outro=setup.outgoing_outro)
    incoming_dry = SHAPES[setup.spectrum](
        deck(
            ORIGIN + setup.lag / 1000,
            bpm=setup.bpm,
            seed=3,
            tone=setup.incoming_tone,
            intro=16 if setup.drums else setup.incoming_intro,
            bars=25,
            breakdowns=setup.incoming_breakdowns,
            bass_level=setup.incoming_bass_level,
        )
    )
    swapped = setup.lows == "swap"
    outgoing = processed(
        outgoing_dry, np.where(swapped, TIMES < SWAP, 1.0), np.where(TIMES < END, np.cos(np.pi / 2 * ramp(SWAP, END)), 0.0)
    )
    incoming = processed(
        incoming_dry,
        np.where(swapped, TIMES >= SWAP, 1.0),
        np.where(TIMES >= ORIGIN, np.sin(np.pi / 2 * ramp(ORIGIN, ORIGIN + 4 * BAR)), 0.0),
    )
    return Window(
        1,
        START,
        QA_RATE,
        tuple(START + MASTER),
        START + ORIGIN,
        START + SWAP,
        START + END,
        true_peak_db(0.8 * (outgoing + incoming)),
        outgoing_dry,
        incoming_dry,
        outgoing,
        incoming,
        0.8 * (outgoing + incoming),
    )


@cache
def checked(setup: Setup) -> TransitionCheck:
    return qa.check(window(setup))


@cache
def summed() -> Window:
    plain = window(Setup())
    outgoing = plain.outgoing_dry * (TIMES < END)
    incoming = plain.incoming_dry * (TIMES >= ORIGIN)
    return Window(
        1,
        START,
        QA_RATE,
        plain.beats,
        plain.origin,
        plain.swap,
        plain.end,
        true_peak_db(0.6 * (outgoing + incoming)),
        plain.outgoing_dry,
        plain.incoming_dry,
        outgoing,
        incoming,
        0.6 * (outgoing + incoming),
    )


@cache
def cut(step_db: float, index: int = 2) -> Window:
    outgoing = deck(0.0) * (TIMES < ORIGIN)
    incoming = deck(ORIGIN, bars=25) * 10 ** (step_db / 20)
    edge = START + ORIGIN
    return Window(
        index,
        START,
        QA_RATE,
        tuple(START + MASTER),
        edge,
        edge,
        edge,
        true_peak_db(0.5 * (outgoing + incoming)),
        outgoing,
        incoming,
        outgoing,
        incoming,
        0.5 * (outgoing + incoming),
    )


@pytest.mark.parametrize("lag", [0.0, 5.0, 20.0, -8.0])
def test_measures_the_lag_between_dry_decks(lag: float) -> None:
    assert checked(Setup(lag=lag)).alignment_ms == pytest.approx(lag, abs=1.0)


@pytest.mark.parametrize("spectrum", ["hats only", "kick and bass only"])
def test_lag_holds_when_the_decks_sound_nothing_alike(spectrum: str) -> None:
    assert checked(Setup(lag=5.0, spectrum=spectrum)).alignment_ms == pytest.approx(5.0, abs=1.5)


def percussion_intro(mapped: bool) -> Window:
    late = deck(ORIGIN, seed=3, tone=330.0, bars=25, breakdowns=((0, 8),), steps=((0, 8, 0.015),))
    shared = (MASTER >= SWAP) & (MASTER < END)
    return replace(window(Setup()), incoming_dry=late, kicks=tuple(shared.tolist()) if mapped else None)


def test_a_kick_map_keeps_a_late_percussion_intro_from_reading_as_drift() -> None:
    result = qa.check(percussion_intro(mapped=True))
    assert result.alignment_ms == pytest.approx(0.0, abs=1.0)
    assert result.drift_ms is None


def test_a_kick_map_is_checked_bar_by_bar_against_the_decks() -> None:
    whole = (MASTER >= ORIGIN) & (MASTER < END)
    result = qa.check(replace(percussion_intro(mapped=True), kicks=tuple(whole.tolist())))
    assert result.alignment_ms == pytest.approx(0.0, abs=1.0)
    assert result.drift_ms is None


def test_without_a_kick_map_a_late_percussion_intro_reads_as_drift() -> None:
    assert qa.check(percussion_intro(mapped=False)).drift_ms < -10


def test_drift_needs_both_halves_of_the_overlap() -> None:
    plain = window(Setup(lag=6.0))
    result = qa.check(replace(plain, incoming_dry=plain.incoming_dry * (TIMES >= SWAP)))
    assert result.alignment_ms == pytest.approx(6.0, abs=1.0)
    assert result.drift_ms is None


def test_reports_kick_timing_as_unmeasured_without_shared_kicks() -> None:
    result = qa.check(replace(window(Setup()), kicks=tuple([False] * len(MASTER))))
    assert (result.alignment_ms, result.drift_ms, result.verdict) == (None, None, "good")


@pytest.mark.parametrize("mapped", [False, True])
def test_drift_follows_a_tempo_mismatch(mapped: bool) -> None:
    plain = window(Setup(bpm=124.06))
    result = qa.check(replace(plain, kicks=tuple(((MASTER >= ORIGIN) & (MASTER < END)).tolist()) if mapped else None))
    step = (60 / 124.06 - PERIOD) * 1000
    assert result.drift_ms == pytest.approx(32 * step, abs=1.0)
    assert 63 * step <= result.alignment_ms <= 0
    assert result.verdict == "fair"


def test_loose_percussion_over_a_steady_kick_reads_no_drift() -> None:
    steady = deck(ORIGIN, seed=3, tone=330.0, bars=25)
    pushed = deck(ORIGIN, seed=3, tone=330.0, bars=25, steps=((8, 25, 0.015),))
    kick = SHAPES["kick and bass only"]
    loose = kick(steady) + pushed - kick(pushed)
    shared = (MASTER >= ORIGIN) & (MASTER < END)
    result = qa.check(replace(window(Setup()), incoming_dry=loose, kicks=tuple(shared.tolist())))
    assert abs(result.drift_ms) < 1.0


@pytest.mark.parametrize(
    ("lows", "drums", "fewest", "most"), [("swap", False, 0, 1), ("both", False, 40, 52), ("both", True, 0, 1)]
)
def test_counts_beats_with_two_basslines_but_not_two_kicks(lows: str, drums: bool, fewest: int, most: int) -> None:
    assert fewest <= checked(Setup(lows=lows, drums=drums)).double_bass_beats <= most


@pytest.mark.parametrize(("intro", "holes", "verdict"), [(0, 0, "good"), (12, 4, "fair"), (16, 8, "poor")])
def test_counts_bars_without_a_bassline_after_the_swap(intro: int, holes: int, verdict: str) -> None:
    result = checked(Setup(incoming_intro=intro))
    assert (result.bass_hole_bars, result.verdict) == (holes, verdict)
    assert holes == 0 or f"bassline drops out for {holes} bars after the swap" in result.notes


RIFF = tuple((bar, bar + 1) for bar in range(9, 25, 2))


@pytest.mark.parametrize(
    ("breakdowns", "level", "holes"),
    [(RIFF, 1.0, 0), (((9, 11),), 1.0, 2), (((9, 10),), 1.0, 0), (RIFF, 0.4, 15)],
    ids=["riff", "two bars", "one bar", "thin riff"],
)
def test_counts_a_bassline_missing_or_thin_across_two_bars(breakdowns: tuple[tuple[int, int], ...], level: float, holes: int) -> None:
    assert checked(Setup(incoming_breakdowns=breakdowns, incoming_bass_level=level)).bass_hole_bars == holes


def test_a_clean_bass_swap_is_good() -> None:
    result = checked(Setup())
    assert (result.verdict, result.notes, result.beat_rms_ms) == ("good", (), None)
    assert result.loudness_dev_lu < 1.5
    assert -12 < result.peak_dbtp < 0


def test_detects_the_loudness_bump_of_two_full_decks() -> None:
    result = qa.check(summed())
    assert result.loudness_dev_lu > 3.0
    assert result.double_bass_beats > 50
    assert result.verdict == "poor"
    assert any(note.startswith("level rises") for note in result.notes)


def bass_swap() -> Window:
    return window(Setup())


HEARD: dict[str, tuple[Callable[[], Window], int, int]] = {
    "bass swap": (bass_swap, 11, 15),
    "both decks full": (summed, 16, 16),
    "cut": (partial(cut, 0.0), 0, 0),
}


@pytest.mark.parametrize(("built", "fewest", "most"), HEARD.values(), ids=HEARD.keys())
def test_counts_the_bars_both_decks_are_heard(built: Callable[[], Window], fewest: int, most: int) -> None:
    assert fewest <= qa.check(built()).heard_bars <= most


@pytest.mark.parametrize(
    ("tone", "verdict", "lowest", "highest"), [(330.0, "good", -1.0, 0.05), (311.13, "poor", 0.2, 1.0)], ids=["fifth", "tritone"]
)
def test_flags_keys_that_clash_while_both_decks_are_heard(tone: float, verdict: str, lowest: float, highest: float) -> None:
    result = checked(Setup(incoming_tone=tone))
    assert result.key_clash is not None
    assert lowest <= result.key_clash <= highest
    assert result.verdict == verdict
    assert any(note.startswith("keys clash") for note in result.notes) == (verdict == "poor")


def test_ignores_harmony_the_decks_never_play_together() -> None:
    result = checked(Setup(outgoing_outro=17, incoming_intro=8, incoming_tone=233.08))
    assert result.heard_bars > 8
    assert result.key_clash is None or result.key_clash <= qa.LIMITS["good"].key_clash
    assert not any(note.startswith("keys clash") for note in result.notes)


def test_leaves_key_clash_unmeasured_without_an_overlap() -> None:
    assert qa.check(cut(0.0)).key_clash is None


def noise(seed: int) -> np.ndarray:
    return np.random.default_rng(seed).standard_normal(SAMPLES) * 0.1


def decibels(level: float) -> float:
    return 10 ** (level / 20)


LEVELS = {
    "equal-power crossfade": (np.cos(np.pi / 2 * ramp(ORIGIN, END)), np.sin(np.pi / 2 * ramp(ORIGIN, END)), 1.0, 0.0),
    "both decks full": (np.where(TIMES < END, 1.0, 0.0), np.where(TIMES >= ORIGIN, 1.0, 0.0), 1.0, 3.0),
    "both decks pulled down": (
        np.where(TIMES < ORIGIN, 1.0, np.where(TIMES < END, decibels(-10.0), 0.0)),
        np.where(TIMES >= END, 1.0, np.where(TIMES >= ORIGIN, decibels(-10.0), 0.0)),
        1.0,
        -7.0,
    ),
    "a break in B straight after the overlap": (
        np.cos(np.pi / 2 * ramp(ORIGIN, END)),
        np.sin(np.pi / 2 * ramp(ORIGIN, END)),
        np.where((TIMES >= END) & (TIMES < END + 4 * BAR), decibels(-12.0), 1.0),
        0.0,
    ),
    "A thinning out as it leaves": (
        np.cos(np.pi / 2 * ramp(ORIGIN, END)),
        np.sin(np.pi / 2 * ramp(ORIGIN, END)),
        np.where(TIMES >= SWAP, decibels(-6.0), 1.0),
        0.0,
    ),
}


@pytest.mark.parametrize(("outgoing_gain", "incoming_gain", "shape", "expected"), LEVELS.values(), ids=LEVELS.keys())
def test_level_change_measures_what_the_mixing_adds(
    outgoing_gain: np.ndarray, incoming_gain: np.ndarray, shape: np.ndarray | float, expected: float
) -> None:
    outgoing_dry, incoming_dry = noise(1) * np.where(TIMES >= SWAP, shape, 1.0), noise(2) * np.where(TIMES >= END, shape, 1.0)
    outgoing, incoming = outgoing_dry * outgoing_gain, incoming_dry * incoming_gain
    mixed = Window(
        1, 0.0, QA_RATE, tuple(MASTER), ORIGIN, SWAP, END, -6.0, outgoing_dry, incoming_dry, outgoing, incoming, outgoing + incoming
    )
    assert qa.level_change(mixed, MASTER, ORIGIN, END) == pytest.approx(expected, abs=0.35)


@pytest.mark.parametrize(
    ("step_db", "verdict", "word"), [(0.0, "good", None), (4.0, "poor", "louder"), (-2.0, "fair", "quieter")]
)
def test_a_cut_reports_no_overlap_and_the_level_step(step_db: float, verdict: str, word: str | None) -> None:
    result = qa.check(cut(step_db))
    assert (result.alignment_ms, result.drift_ms, result.double_bass_beats) == (None, None, 0)
    assert result.notes[0] == "no overlap"
    assert result.loudness_dev_lu == pytest.approx(abs(step_db), abs=0.5)
    assert result.verdict == verdict
    assert word is None or result.notes[-1].endswith(f"LU {word}")


@pytest.mark.parametrize(
    ("measured", "overlap", "verdict", "notes"),
    [
        ((0.0, 0.0, 0, 0.0, None), True, "good", ()),
        ((None, None, 0, 0.0, None), True, "good", ()),
        ((5.0, -5.0, 2, 1.5, 15.0), True, "good", ()),
        ((6.2, 0.0, 0, 0.0, None), True, "fair", ("kicks 6.2 ms apart",)),
        ((0.0, 7.0, 0, 0.0, None), True, "fair", ("kicks drift 7.0 ms across the overlap",)),
        ((0.0, 0.0, 4, 0.0, None), True, "fair", ("two basslines for 4 beats",)),
        ((0.0, 0.0, 0, 2.0, None), True, "fair", ("level rises 2.0 LU in the overlap",)),
        ((0.0, 0.0, 0, 0.0, 18.0), True, "fair", ("beat wanders 18 ms RMS",)),
        (
            (12.0, 10.0, 6, 3.0, 25.0),
            True,
            "fair",
            (
                "kicks 12 ms apart",
                "kicks drift 10 ms across the overlap",
                "two basslines for 6 beats",
                "level rises 3.0 LU in the overlap",
                "beat wanders 25 ms RMS",
            ),
        ),
        ((-14.0, 0.0, 0, 0.0, None), True, "poor", ("kicks 14 ms apart",)),
        ((0.0, 0.0, 9, 0.0, None), True, "poor", ("two basslines for 9 beats",)),
        ((0.0, 0.0, 0, -3.5, None), True, "poor", ("level dips 3.5 LU in the overlap",)),
        ((0.0, 0.0, 0, 0.0, 30.0), True, "poor", ("beat wanders 30 ms RMS",)),
        ((0.0, 0.0, 0, 1.0, None), False, "good", ("no overlap",)),
        ((0.0, 0.0, 0, 2.4, None), False, "fair", ("no overlap", "incoming track 2.4 LU louder")),
    ],
)
def test_verdict_table(
    measured: tuple[float | None, float | None, int, float, float | None], overlap: bool, verdict: str, notes: tuple[str, ...]
) -> None:
    assert qa.judge(*measured, overlap=overlap) == (verdict, notes)


@pytest.mark.parametrize(
    ("clash", "verdict", "notes"),
    [
        (None, "good", ()),
        (-0.2, "good", ()),
        (0.05, "good", ()),
        (0.08, "fair", ("keys clash while both play (fit drops 0.08)",)),
        (0.15, "poor", ("keys clash while both play (fit drops 0.15)",)),
    ],
)
def test_verdict_follows_the_key_clash(clash: float | None, verdict: str, notes: tuple[str, ...]) -> None:
    assert qa.judge(0.0, 0.0, 0, 0.0, None, key_clash=clash) == (verdict, notes)


def fake_tracker(jitter_ms: float, calls: list[tuple[str, int]]) -> qa.Tracker:
    def track(mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
        calls.append((str(mono.dtype), rate))
        wobble = jitter_ms / 1000 * np.resize([-1.0, 0.0, 1.0, 0.0], len(MASTER))
        spurious = MASTER[::8] + PERIOD / 2
        return np.sort(np.concatenate([MASTER + 0.013 + wobble, spurious])), np.zeros(10)

    return track


@pytest.mark.parametrize("jitter", [0.0, 6.0, 20.0])
def test_beat_rms_comes_from_the_injected_tracker(jitter: float) -> None:
    calls: list[tuple[str, int]] = []
    result = qa.check(cut(0.0), fake_tracker(jitter, calls))
    assert result.beat_rms_ms == pytest.approx(jitter / np.sqrt(2), abs=0.1)
    assert calls == [("float32", QA_RATE)]


def test_beat_rms_is_worst_when_the_tracker_hears_nothing() -> None:
    result = qa.check(cut(0.0), lambda mono, rate: (np.zeros(0), np.zeros(0)))
    assert result.beat_rms_ms == pytest.approx(PERIOD / 2 * 1000, abs=0.5)
    assert result.verdict == "poor"


@pytest.mark.parametrize("late", [0.5, 0.4, -0.4])
def test_beat_rms_catches_a_deck_that_comes_in_off_the_beat(late: float) -> None:
    def tracker(mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
        return np.where(MASTER < ORIGIN, MASTER, MASTER + late * PERIOD) + 0.013, np.zeros(0)

    result = qa.check(cut(0.0), tracker)
    assert result.beat_rms_ms > 2 * qa.LIMITS["fair"].beat_rms_ms
    assert result.verdict == "poor"


def test_beat_rms_ignores_a_tracker_that_loses_the_beat_after_the_overlap() -> None:
    def tracker(mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
        lost = np.clip((MASTER - END) / (8 * BAR), 0.0, 1.0) * 0.4 * PERIOD
        return MASTER + 0.013 + lost, np.zeros(0)

    assert qa.check(window(Setup()), tracker).beat_rms_ms == pytest.approx(0.0, abs=0.1)


def kick_only_blend(basslines: bool) -> Window:
    outgoing_dry = deck(0.0, outro=33)
    incoming_dry = deck(ORIGIN, seed=3, tone=330.0, intro=25, bars=25)
    fade = ramp(ORIGIN, END)
    outgoing = outgoing_dry * np.cos(np.pi / 2 * fade)
    incoming = incoming_dry * np.sin(np.pi / 2 * fade) * (TIMES >= ORIGIN)
    flags = tuple(bool(basslines) for _ in MASTER)
    return Window(
        1, START, QA_RATE, tuple(START + MASTER), START + ORIGIN, START + SWAP, START + END, true_peak_db(outgoing + incoming),
        outgoing_dry, incoming_dry, outgoing, incoming, outgoing + incoming, basslines=(flags, flags),
    )


@pytest.mark.parametrize("beats", [0.375, 0.25, -0.25, 0.1875])
def test_catches_a_deck_mixed_in_well_off_the_beat(beats: float) -> None:
    result = checked(Setup(lag=beats * PERIOD * 1000))
    assert abs(result.alignment_ms) == pytest.approx(abs(beats) * PERIOD * 1000, abs=PERIOD * 1000 / 32)
    assert result.verdict == "poor"


def test_kick_tails_are_not_basslines_when_neither_deck_has_one_there() -> None:
    assert qa.check(kick_only_blend(basslines=False)).double_bass_beats == 0


def test_a_bassline_resting_before_the_mix_does_not_turn_the_cut_lows_into_a_second_bassline() -> None:
    plain = window(Setup())
    outgoing_dry = deck(0.0, breakdowns=((0, 5),))
    outgoing = processed(outgoing_dry, TIMES < SWAP, np.where(TIMES < END, np.cos(np.pi / 2 * ramp(SWAP, END)), 0.0))
    resting = replace(plain, outgoing_dry=outgoing_dry, outgoing=outgoing, mix=0.8 * (outgoing + plain.incoming))
    assert qa.check(resting).double_bass_beats == 0


def test_a_bassline_map_still_lets_two_basslines_count() -> None:
    plain = window(Setup(lows="both"))
    flags = tuple(True for _ in MASTER)
    assert 40 <= qa.check(replace(plain, basslines=(flags, flags))).double_bass_beats <= 52


def test_a_drop_swap_over_a_breakdown_reads_no_drift_without_a_kick_map() -> None:
    plain = window(Setup())
    outgoing_dry = deck(0.0, breakdowns=((8, 16),))
    incoming_dry = deck(ORIGIN, seed=3, tone=330.0, bars=25, breakdowns=((0, 8),))
    result = qa.check(replace(plain, outgoing_dry=outgoing_dry, incoming_dry=incoming_dry))
    assert result.alignment_ms == pytest.approx(0.0, abs=1.0)
    assert abs(result.drift_ms) < 1.0


@pytest.mark.parametrize("shift", [5.0, 10.0, -15.0])
def test_grid_offset_finds_the_kicks_despite_off_beat_hats_and_bass(shift: float) -> None:
    reference = onsets.grid_offset_ms(deck(0.0), QA_RATE, MASTER[1:120])
    assert abs(reference) < 6.0
    assert onsets.grid_offset_ms(deck(shift / 1000), QA_RATE, MASTER[1:120]) - reference == pytest.approx(shift, abs=1.0)


def test_onset_envelope_is_framed_by_the_hop() -> None:
    signal = deck(0.0)[: 10 * QA_RATE]
    times, strength = onsets.onset_envelope(signal, QA_RATE, hop=64)
    assert len(times) == len(strength) == -(-len(signal) // 64)
    assert np.diff(times) == pytest.approx(np.full(len(times) - 1, 64 / QA_RATE))
    assert strength.min() >= 0
    loudest = times[np.argsort(strength)[-20:]]
    beat_or_off_beat = np.round(loudest / (PERIOD / 2)) * (PERIOD / 2)
    assert np.abs(loudest - beat_or_off_beat).max() < 0.012


@pytest.mark.parametrize(
    ("steps", "peak", "verdict"),
    [
        ((0.0,), -1.0, "good"),
        ((0.0, -2.0), -1.0, "fair"),
        ((-2.0, 4.0, 0.0), -1.0, "poor"),
        ((0.0,), -0.3, "poor"),
        ((), -1.0, "good"),
    ],
)
def test_report_takes_the_worst_transition_and_the_peak(steps: tuple[float, ...], peak: float, verdict: str) -> None:
    windows = tuple(cut(step, index) for index, step in enumerate(steps, start=1))
    result = qa.report(Rendered(Path("mix.mp3"), 1800.0, -14.0, peak, windows))
    assert (result.seconds, result.lufs, result.peak_dbtp, result.verdict) == (1800.0, -14.0, peak, verdict)
    assert [item.index for item in result.transitions] == list(range(1, len(steps) + 1))


def test_reports_the_peak_the_render_measured_on_the_stereo_master() -> None:
    assert qa.check(replace(window(Setup()), peak_dbtp=-0.42)).peak_dbtp == -0.42
