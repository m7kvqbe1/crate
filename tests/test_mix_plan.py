import math
from dataclasses import replace
from itertools import groupby

import numpy as np
import pytest

from crate_sort import cluster, roles, suggest
from crate_sort.cluster import Track
from crate_sort.mix import plan
from crate_sort.mix.keys import shift_key
from crate_sort.mix.model import Choice, MixOptions

CLASSES = ["Electronic---House", "Electronic---Techno", "Electronic---Ambient"]


def make_track(
    path: str,
    bpm: float = 124.0,
    key: str | None = "8A",
    artist: str | None = None,
    title: str | None = None,
    duration: float = 360.0,
    style: int = 0,
) -> Track:
    return Track(
        path=path, artist=artist, title=title or path.strip("/"), bpm=bpm, key=key, rms_db=-10, danceability=1, onset_rate=4,
        styles=(), activations=np.eye(len(CLASSES), dtype=np.float32)[style], embedding=np.zeros(2, dtype=np.float32),
        duration=duration,
    )


def make_crate(tracks: list[Track], drive: list[float] | np.ndarray, sound: np.ndarray | None = None) -> plan.Crate:
    rows = cluster.normalise_rows(np.asarray(np.ones((len(tracks), 4)) if sound is None else sound, dtype=np.float64))
    return plan.Crate(tuple(tracks), rows, np.asarray(drive, dtype=np.float64), "House", ("House",) * len(tracks))


def starts(choices: tuple[Choice, ...]) -> list[float]:
    advances = [choice.seconds - plan.overlap_seconds(choice.bpm) for choice in choices]
    return np.concatenate([[0.0], np.cumsum(advances)[:-1]]).tolist()


def mixed_crate(count: int, seed: int) -> plan.Crate:
    rng = np.random.default_rng(seed)
    keys = [f"{number}{letter}" for number in range(1, 13) for letter in "AB"]
    bpms, picks, durations = rng.uniform(115, 135, count), rng.integers(len(keys), size=count), rng.uniform(300, 480, count)
    tracks = [
        make_track(f"/t/{n}", bpm=float(bpm), key=keys[int(pick)], duration=float(duration))
        for n, bpm, pick, duration in zip(range(count), bpms, picks, durations)
    ]
    return make_crate(tracks, rng.uniform(0, 1, count), np.ones((count, 6)) + rng.normal(scale=0.3, size=(count, 6)))


@pytest.mark.parametrize(
    ("duration", "bpm", "phase", "bars", "folded"),
    [
        (390.0, 124.0, "build", 112, 124.0),
        (390.0, 124.0, "warm-up", 140, 124.0),
        (390.0, 124.0, "peak", 89.6, 124.0),
        (390.0, 124.0, "release", 112, 124.0),
        (390.0, 62.0, "build", 112, 124.0),
        (240.0, 124.0, "build", 72, 124.0),
        (900.0, 124.0, "build", 160, 124.0),
        (200.0, 120.0, "build", 64, 120.0),
    ],
)
def test_plays_about_half_of_each_track_in_whole_phrases(
    duration: float, bpm: float, phase: str, bars: float, folded: float
) -> None:
    assert plan.slot_seconds(duration, bpm, phase) == pytest.approx(bars * 240 / folded)


@pytest.mark.parametrize(
    ("artist", "title", "tune"),
    [
        ("Davina", "Don't You Want It (Original Mix)", "dont you want it"),
        ("DAVINA", "Don't You Want It (Dub)", "dont you want it"),
        ("Octave One", "Black Water [430 West] (Extended Vocal Mix)", "black water"),
        ("Chez Damier", "Forever Monna (Oracy's Extended Factory Mornings Edit)", "forever monna"),
        ("Chez Damier & Stacey Pullen", "Forever Monna Mix 2", "forever monna"),
        ("DJ Garth & E.T.I.", "Twenty Minutes Of Disco Glory (Ye Olde Organ Grinder Mix)", "twenty minutes of disco glory"),
        ("DJ Garth & ETI", "Twenty Minutes Of Disco Glory (The Light Of The Moon Dub)", "twenty minutes of disco glory"),
        ("Adesse Versions", "Pride Dub", "pride"),
        ("Slam", "Positive Education - Original Mix", "positive education"),
        ("Ability II", "Pressure – Luca Lozano Remix", "pressure"),
        ("Chaos In The CBD", "8A - Observe", "8a observe"),
        ("Artist", "Journey - Part 2", "journey part 2"),
        ("DJ Buck", "Release The Tension V2", "release the tension"),
        ("Format", "Dance 1992", "dance"),
        ("Seven Davis Jr", "Leave A Message - Remix (Bonus Track)", "leave a message"),
        ("Steve O'Sullivan", "Geist II", "geist ii"),
        ("Artist", "2001", "2001|artist"),
        ("Roman Flügel", "Wilkie", "wilkie"),
        (None, "Miniluv", "miniluv"),
        ("Artist", "Tune 2", "tune 2"),
        ("Artist", "(Untitled)", "untitled|artist"),
        ("Artist & Other", "A1", "a1|artist|other"),
        ("Artist", "Dub", "dub|artist"),
        ("Artist", "Untitled Dub", "untitled|artist"),
        ("Artist & Other", "A1 Remix", "a1|artist|other"),
        ("Artist", "Shine On feat. Singer", "shine on"),
        ("Artist", "Shine On Ft Singer - Dub", "shine on"),
        ("Artist", "Shine On featuring Singer", "shine on"),
        ("Artist", "Left Behind", "left behind"),
        ("Artist", None, "/music/file.flac"),
    ],
)
def test_names_a_tune_without_its_version(artist: str | None, title: str | None, tune: str) -> None:
    assert plan.tune(replace(make_track("/music/file.flac"), artist=artist, title=title)) == tune


@pytest.mark.parametrize(
    ("credit", "names"),
    [
        ("Chez Damier & Stacey Pullen", {"chez damier", "stacey pullen"}),
        ("DJ Garth & E.T.I.", {"dj garth", "eti"}),
        ("Kerri Chandler feat. Arnold Jarvis", {"kerri chandler", "arnold jarvis"}),
        ("Mount Rushmore and The Knack", {"mount rushmore", "the knack"}),
        ("Tronco Traxx, Peter Presta", {"tronco traxx", "peter presta"}),
        ("Larry Heard presents Mr. White", {"larry heard", "mr white"}),
        ("X-Press 2", {"xpress 2"}),
        ("Onur Özer", {"onur ozer"}),
        (None, set()),
    ],
)
def test_splits_joint_credits_into_artists(credit: str | None, names: set[str]) -> None:
    assert plan.artists(credit) == names


def test_counts_a_joint_credit_as_an_artist_repeat() -> None:
    tracks = [
        make_track("/a", key="8A", artist="Chez Damier", title="One"),
        make_track("/b", key="8A", artist="Chez Damier & Stacey Pullen", title="Two"),
        make_track("/c", key="8A", artist="Someone Else", title="Three"),
        make_track("/d", key="8A", artist="Another", title="Four"),
    ]
    sound = np.array([[1.0, 0.0], [1.0, 0.0], [0.6, 0.8], [0.0, 1.0]])
    crate = make_crate(tracks, np.full(4, 0.5), sound)
    choices = plan.sequence(crate, MixOptions(minutes=12, arc="flat"), start="/a")
    paths = [choice.path for choice in choices]
    assert paths[0] == "/a" and "/b" not in paths[:3]
    assert all("artist repeat" in choice.reason for choice in choices if choice.path == "/b")


def library_tracks() -> tuple[list[Track], dict[str, np.ndarray]]:
    tracks = [
        make_track("/house/ok"),
        make_track("/house/short", duration=200),
        make_track("/house/long", duration=1000),
        make_track("/house/still"),
        make_track("/techno/ok", style=1),
        make_track("/ambient/start", style=2, duration=100),
        make_track("/house/also", bpm=128),
    ]
    levels = np.array([0.2, 0.5, 0.5, 0.5, 0.6, 0.9, 0.8])
    moods = {
        "mood_party": levels, "mood_aggressive": levels, "mood_relaxed": 1 - levels, "mood_happy": levels, "mood_sad": levels,
        "danceability": np.array([0.9, 0.9, 0.9, 0.2, 0.9, 0.1, 0.7]),
    }
    return tracks, moods


def test_builds_a_crate_from_one_family_of_danceable_full_length_tracks() -> None:
    tracks, moods = library_tracks()
    sound = np.arange(1, 22, dtype=np.float64).reshape(7, 3)
    found = plan.crate(tracks, sound, CLASSES, moods, None, frozenset({"/ambient/start"}))
    assert [track.path for track in found.tracks] == ["/house/ok", "/ambient/start", "/house/also"]
    assert found.family == "House"
    assert np.allclose(found.sound, cluster.normalise_rows(sound[[0, 5, 6]]))
    expected = roles.drive([tracks[0], tracks[5], tracks[6]], {head: values[[0, 5, 6]] for head, values in moods.items()})
    assert found.drive.tolist() == expected.tolist()


@pytest.mark.parametrize(
    ("family", "keep", "chosen"),
    [
        ("Techno", frozenset(), "Techno"),
        (None, frozenset({"/techno/ok"}), "Techno"),
        (None, frozenset({"/techno/ok", "/house/ok", "/house/also"}), "House"),
        (None, frozenset({"/ambient/start"}), "House"),
        (None, frozenset(), "House"),
    ],
)
def test_picks_the_family_from_the_option_then_the_kept_tracks(family: str | None, keep: frozenset[str], chosen: str) -> None:
    tracks, moods = library_tracks()
    assert plan.crate(tracks, np.ones((7, 3)), CLASSES, moods, family, keep).family == chosen


def test_each_choice_carries_its_own_tracks_family() -> None:
    tracks, moods = library_tracks()
    crate = plan.crate(tracks, np.ones((7, 3)), CLASSES, moods, "House", frozenset({"/techno/ok"}))
    families = [choice.family for choice in plan.sequence(crate, MixOptions(minutes=30, arc="flat"), start="/techno/ok")]
    assert len(families) > 1
    assert families == ["Techno", *["House"] * (len(families) - 1)]


def test_rejects_an_unknown_family() -> None:
    tracks, moods = library_tracks()
    with pytest.raises(ValueError, match="Unknown family"):
        plan.crate(tracks, np.ones((7, 3)), CLASSES, moods, "Ambient")


def test_regrows_a_plan_after_the_tracks_it_keeps() -> None:
    tracks = [make_track(f"/{n}", key="8A" if n % 2 else "9A", artist=f"Artist {n}", title=f"Tune {n}") for n in range(30)]
    crate = make_crate(tracks, np.linspace(0.1, 0.9, 30))
    options = MixOptions(minutes=60, arc="flat")
    first = plan.sequence(crate, options)
    kept = tuple(choice.path for choice in first[:3])
    again = plan.sequence(crate, options, excluded=frozenset({first[3].path}), kept=kept)
    assert tuple(choice.path for choice in again[:3]) == kept
    assert first[3].path not in {choice.path for choice in again}
    assert len(again) > 4


def test_never_repeats_a_track_or_tune_and_keeps_artists_apart() -> None:
    tracks = [
        make_track(f"/{n}/{version}", key="8A" if n % 2 else "9A", artist=f"Artist {n % 8}", title=f"Tune {n} ({version})")
        for n in range(24)
        for version in ("Original Mix", "Dub")
    ]
    excluded = frozenset({"/3/Dub", "/3/Original Mix"})
    by_artist = np.eye(8)[[n % 8 for n in range(24) for _ in range(2)]] + 0.1
    crate = make_crate(tracks, np.full(48, 0.5), by_artist)
    choices = plan.sequence(crate, MixOptions(minutes=60, arc="flat"), excluded=excluded)
    paths = [choice.path for choice in choices]
    artists = [choice.artist for choice in choices]
    tunes = {plan.tune(make_track(choice.path, artist=choice.artist, title=choice.title)) for choice in choices}
    assert len(tunes) == len(choices)
    assert len(set(paths)) == len(paths)
    assert not excluded & set(paths)
    assert all(artist not in artists[max(0, index - 5) : index] for index, artist in enumerate(artists))
    end = starts(choices)[-1] + choices[-1].seconds
    assert starts(choices)[-1] < 3600 and end == pytest.approx(3600) or 3600 < end <= 3600 + plan.CLOSING_BARS * 240 / choices[-1].bpm


def test_keeps_the_sound_continuous() -> None:
    rng = np.random.default_rng(2)
    tracks = [make_track(f"/{group}/{n}", key="8A" if n % 2 else "9A") for group in "ab" for n in range(20)]
    sound = np.eye(4)[[0] * 20 + [1] * 20] + rng.normal(scale=0.05, size=(40, 4))
    choices = plan.sequence(make_crate(tracks, np.full(40, 0.5), sound), MixOptions(minutes=45, arc="flat"), start="/b/0")
    assert {choice.path.split("/")[1] for choice in choices} == {"b"}


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_keeps_tempo_within_six_percent_and_keys_compatible(seed: int) -> None:
    choices = plan.sequence(mixed_crate(200, seed), MixOptions(minutes=90, seed=seed))
    pairs = list(zip(choices, choices[1:]))
    assert sum(choice.seconds for choice in choices) >= 90 * 60
    assert all(abs(math.log(b.bpm / a.bpm)) <= math.log1p(suggest.PITCH_RANGE) for a, b in pairs)
    assert all(suggest.key_move(a.key, b.key) or (shift_key(a.key, 1) == b.key and b.energy > a.energy) for a, b in pairs)


def boost_crate(drives: tuple[float, float, float]) -> plan.Crate:
    groups = [("8A", 3), ("3A", 9), ("10A", 3)]
    tracks = [make_track(f"/{key}/{n}", key=key) for key, size in groups for n in range(size)]
    drive = [level + n / 100 for (_, size), level in zip(groups, drives) for n in range(size)]
    return make_crate(tracks, drive)


@pytest.mark.parametrize(
    ("drives", "keys"),
    [
        ((0.1, 0.4, 0.7), ["8A"] * 3 + ["3A"] * 9 + ["10A"] * 3),
        ((0.8, 0.1, 0.2), ["8A"] * 3 + ["10A"] * 3),
    ],
)
def test_boosts_energy_at_most_once_every_25_minutes_and_only_upwards(
    drives: tuple[float, float, float], keys: list[str]
) -> None:
    choices = plan.sequence(boost_crate(drives), MixOptions(minutes=60, arc="flat"), start="/8A/0")
    boosts = [index for index, (a, b) in enumerate(zip(choices, choices[1:]), 1) if shift_key(a.key, 1) == b.key]
    assert [choice.key for choice in choices] == keys
    assert all(choices[index].energy > choices[index - 1].energy for index in boosts)
    assert all(choices[index].reason.startswith("energy boost +1 semitone") for index in boosts)
    assert all(starts(choices)[b] - starts(choices)[a] >= 25 * 60 for a, b in zip(boosts, boosts[1:]))


def test_plays_at_most_six_tracks_in_a_row_in_one_key() -> None:
    rng = np.random.default_rng(5)
    tracks = [make_track(f"/a/{n}", key="8A") for n in range(30)] + [make_track(f"/b/{n}", key="9A") for n in range(10)]
    sound = np.vstack([np.eye(4)[[0] * 30] + rng.normal(scale=0.02, size=(30, 4)), np.eye(4)[[1] * 10] + 0.6 * np.eye(4)[0]])
    choices = plan.sequence(make_crate(tracks, np.full(40, 0.5), sound), MixOptions(minutes=90, arc="flat"))
    runs = [len(list(group)) for _, group in groupby(choice.key for choice in choices)]
    assert max(runs) == 6
    assert sum(choice.key == "8A" for choice in choices) > sum(choice.key == "9A" for choice in choices)


@pytest.mark.parametrize(
    ("ratio", "notes"),
    [(1.05, [""] * 5), (1.07, ["tempo jump +7.0%"] + [""] * 4), (1.09, [])],
)
def test_relaxes_the_tempo_rule_to_eight_percent_before_stopping(ratio: float, notes: list[str]) -> None:
    tracks = [make_track("/start", bpm=120.0)] + [make_track(f"/fast/{n}", bpm=120.0 * ratio, key="9A") for n in range(5)]
    choices = plan.sequence(make_crate(tracks, np.linspace(0, 1, 6)), MixOptions(minutes=60), start="/start")
    assert [", ".join(choice.reason.split(", ")[3:]) for choice in choices[1:]] == notes


def test_relaxes_the_artist_window_to_two_before_stopping() -> None:
    tracks = [make_track(f"/{artist}/{n}", key="8A" if n % 2 else "9A", artist=artist) for artist in "ABC" for n in range(3)]
    choices = plan.sequence(make_crate(tracks, np.linspace(0, 1, 9)), MixOptions(minutes=60))
    artists = [choice.artist for choice in choices]
    assert len(choices) == 9
    assert all(artist not in artists[max(0, index - 2) : index] for index, artist in enumerate(artists))
    assert ["artist repeat" in choice.reason for choice in choices] == [False] * 3 + [True] * 6


def arc_crate(shuffled: bool = False) -> plan.Crate:
    drive = np.linspace(0, 1, 60)
    bpm = 118 + 10 * drive
    tempos = np.random.default_rng(3).permutation(bpm) if shuffled else bpm
    tracks = [make_track(f"/{n}", bpm=float(tempo), key="8A" if n % 2 else "9A") for n, tempo in enumerate(tempos)]
    return make_crate(tracks, drive)


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_follows_a_rising_arc_even_when_tempo_says_nothing_about_energy(seed: int) -> None:
    choices = plan.sequence(arc_crate(shuffled=True), MixOptions(minutes=60, arc="rise", seed=seed))
    energy = np.array([choice.energy for choice in choices])
    assert np.corrcoef(np.arange(len(energy)), energy)[0, 1] > 0.8
    assert energy[: len(energy) // 4].mean() + 0.4 < energy[-(len(energy) // 4) :].mean()
    assert np.mean([abs(choice.energy - choice.target) for choice in choices]) < 0.1


def test_marks_journey_phases_and_targets_along_the_arc() -> None:
    crate = arc_crate()
    choices = plan.sequence(crate, MixOptions(minutes=60, arc="journey"))
    order = ["warm-up", "build", "peak", "release"]
    phases = [order.index(choice.phase) for choice in choices]
    low, high = np.percentile([track.bpm for track in crate.tracks], [20, 80])
    expected = [float(np.interp(start / 3600, *zip(*plan.ARCS["journey"]))) for start in starts(choices)]
    assert phases == sorted(phases) and phases[0] == 0 and set(phases) == {0, 1, 2, 3}
    assert [choice.target for choice in choices] == pytest.approx(expected)
    assert [choice.target_bpm for choice in choices] == pytest.approx([low + (high - low) * target for target in expected])


def test_varies_with_the_seed_but_repeats_for_one_seed() -> None:
    crate = mixed_crate(120, 7)
    first = plan.sequence(crate, MixOptions(minutes=45, seed=0))
    assert plan.sequence(crate, MixOptions(minutes=45, seed=0)) == first
    orders = {tuple(choice.path for choice in plan.sequence(crate, MixOptions(minutes=45, seed=seed))) for seed in range(4)}
    assert len(orders) > 1


def test_starts_from_the_given_track_or_one_near_the_start_of_the_arc() -> None:
    crate = arc_crate()
    low, high = np.percentile([track.bpm for track in crate.tracks], [20, 80])
    bpm = np.array([track.bpm for track in crate.tracks])
    distance = 2 * np.abs(crate.drive - 0.2) + np.abs(np.log(bpm / (low + (high - low) * 0.2))) / math.log(1.06)
    nearest = {crate.tracks[index].path for index in np.argsort(distance)[:8]}
    sampled = {plan.sequence(crate, MixOptions(minutes=10, arc="rise", seed=seed))[0].path for seed in range(12)}
    options = MixOptions(minutes=10, arc="rise")
    assert plan.sequence(crate, options, start="/40")[0].path == "/40"
    assert plan.sequence(crate, options, start="/40", excluded=frozenset({"/40"}))[0].path in nearest
    assert plan.sequence(crate, options, start="/not/in/the/crate")[0].path in nearest
    assert sampled <= nearest and len(sampled) > 1


@pytest.mark.parametrize(
    ("start", "excluded", "level"),
    [("/40", frozenset(), 40 / 59), ("/40", frozenset({"/40"}), 0.5), (None, frozenset(), 0.5)],
)
def test_holds_a_flat_arc_at_the_start_track_drive(start: str | None, excluded: frozenset[str], level: float) -> None:
    choices = plan.sequence(arc_crate(), MixOptions(minutes=20, arc="flat"), start=start, excluded=excluded)
    assert [choice.target for choice in choices] == pytest.approx([level] * len(choices))
    assert {choice.phase for choice in choices} == {"build"}


def test_replays_a_fixed_order_without_applying_the_rules() -> None:
    tracks = [
        make_track("/a", bpm=124, key="8A", artist="Same"),
        make_track("/b", bpm=62, key="3A", artist="Same"),
        make_track("/c", bpm=140, key="5B", artist="Same"),
        make_track("/d", bpm=124, key="8A"),
    ]
    crate = make_crate(tracks, [0.2, 0.6, 0.4, 0.9])
    fixed = ("/c", "/missing", "/a", "/c", "/b", "/d")
    choices = plan.sequence(crate, MixOptions(minutes=600), excluded=frozenset({"/d"}), fixed=fixed)
    assert [choice.path for choice in choices] == ["/c", "/a", "/b"]
    assert [choice.bpm for choice in choices] == [140, 124, 124]
    assert [choice.energy for choice in choices] == [0.4, 0.2, 0.6]
    assert [choice.reason.split(", ")[0] for choice in choices] == ["start", "key clash", "energy boost +1 semitone"]
    assert "tempo jump -11.4%" in choices[1].reason and "artist repeat" in choices[2].reason
    assert all(choice.seconds == plan.slot_seconds(360.0, choice.bpm, choice.phase) for choice in choices)
    assert [choice.phase for choice in choices] == ["warm-up", "build", "build"]
    assert {choice.family for choice in choices} == {"House"}


@pytest.mark.parametrize(
    ("tracks", "excluded"),
    [([], frozenset()), ([make_track("/only")], frozenset({"/only"}))],
)
def test_returns_nothing_when_no_track_can_play(tracks: list[Track], excluded: frozenset[str]) -> None:
    assert plan.sequence(make_crate(tracks, np.zeros(len(tracks))), MixOptions(), excluded=excluded) == ()


@pytest.mark.parametrize(
    ("keys", "shifts"),
    [
        (["8A", "8A", "3A", "8A", "8A"], [0, 0, -1, 0, 0]),
        (["8A", "8A", "3A"], [0, 0, -1]),
        (["8A", "9A", "8B", "8B"], [0, 0, 0, 0]),
        (["8A", "5A"], [0, 0]),
        ([None, "8A", None], [0, 0, 0]),
        (["8A"], [0]),
        ([], []),
    ],
)
def test_shifts_a_semitone_only_to_fix_a_clash(keys: list[str | None], shifts: list[int]) -> None:
    assert plan.key_shifts(keys) == shifts


@pytest.mark.parametrize(
    ("keys", "boosts", "shifts"),
    [
        (["8A", "8A", "3A"], (False, True), [0, 0, 0]),
        (["8A", "3A", "3A"], (True, False), [0, 0, 0]),
        (["8A", "3A", "10A"], (True, False), [0, 0, -1]),
        (["8A", "8A", "3A"], (False, False), [0, 0, -1]),
    ],
)
def test_never_shifts_a_key_to_undo_a_planned_energy_boost(keys: list[str], boosts: tuple[bool, ...], shifts: list[int]) -> None:
    assert plan.key_shifts(keys, boosts) == shifts


def test_marks_the_tracks_it_brings_in_with_an_energy_boost() -> None:
    choices = plan.sequence(boost_crate((0.1, 0.4, 0.7)), MixOptions(minutes=60, arc="flat"), start="/8A/0")
    assert any(choice.boost for choice in choices)
    assert all(choice.boost == choice.reason.startswith(plan.BOOST) for choice in choices)
