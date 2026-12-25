from dataclasses import replace

import numpy as np
import pytest

from crate import naming
from crate.cluster import StyleSource, Track

CLASSES = [
    "Electronic---House",
    "Electronic---Deep House",
    "Electronic---Tech House",
    "Electronic---Techno",
    "Electronic---Breakbeat",
    "Electronic---Ambient",
    "Hip Hop---Gangsta",
    "Jazz---Fusion",
    "Rock---Indie Rock",
    "Electronic---Acid",
]
SHORT = [name.split("---")[1] for name in CLASSES]
HOUSE = ("House", "Ambient", "Fusion", "Indie Rock", "Acid")
TECHNO = ("Techno", "Ambient", "Fusion", "Indie Rock", "Acid")


def track(
    path: str,
    sound: tuple[str, ...],
    styles: tuple[str, ...] = (),
    genres: tuple[str, ...] = ("Electronic",),
    source: StyleSource = "discogs",
    direction: np.ndarray | None = None,
) -> Track:
    activations = np.zeros(len(CLASSES), dtype=np.float32)
    activations[[SHORT.index(name) for name in sound]] = np.linspace(0.9, 0.5, len(sound))
    return Track(
        path=path, artist=None, title=None, bpm=120, key=None, rms_db=-10, danceability=1, onset_rate=4, styles=styles,
        activations=activations, embedding=np.zeros(16, dtype=np.float32) if direction is None else direction.astype(np.float32),
        style_source=source, genres=genres,
    )


def crate_of(
    name: str, size: int, sound: tuple[str, ...], rng: np.random.Generator, centre: np.ndarray | None = None, **tagged
) -> list[Track]:
    middle = rng.normal(size=16) if centre is None else centre
    return [
        track(
            f"/{name}/{n}.flac",
            sound,
            styles=tuple(style for style, count in tagged.get("styles", {}).items() if n < count),
            genres=tagged.get("genres", ("Electronic",)),
            direction=middle + rng.normal(scale=0.05, size=16),
        )
        for n in range(size)
    ]


def named(*crates: list[Track]) -> list[tuple[str, str]]:
    tracks = [each for crate in crates for each in crate]
    starts = np.cumsum([0, *map(len, crates)])
    groups = [list(range(start, end)) for start, end in zip(starts, starts[1:])]
    return naming.names(naming.library(tracks, CLASSES), groups)


@pytest.mark.parametrize(("deep", "name"), [(6, "Deep House"), (5, "Deep House"), (4, "House")])
def test_names_a_crate_by_a_style_at_least_half_its_tracks_carry(deep: int, name: str) -> None:
    rng = np.random.default_rng(0)
    crates = [crate_of("deep", 10, HOUSE, rng, styles={"Deep House": deep}), crate_of("techno", 30, TECHNO, rng, styles={"Techno": 30})]
    assert named(*crates)[0] == ("House", name)


@pytest.mark.parametrize(("confirmed", "name"), [(True, "Tech House"), (False, "House")])
def test_names_a_crate_by_a_style_most_of_it_sounds_like_only_once_discogs_confirms_that_style(confirmed: bool, name: str) -> None:
    rng = np.random.default_rng(1)
    heard = ("House", "Tech House", "Ambient", "Fusion", "Indie Rock")
    witness = [track("/witness.flac", heard, styles=("Tech House",) if confirmed else ("House",))]
    crates = [crate_of("tech", 10, heard, rng), crate_of("techno", 30, TECHNO, rng, styles={"Techno": 30}), witness]
    assert named(*crates)[0] == ("House", name)


def test_prefers_a_style_its_tracks_both_carry_and_sound_like() -> None:
    rng = np.random.default_rng(2)
    heard = ("House", "Deep House", "Ambient", "Fusion", "Indie Rock")
    deep = crate_of("deep", 10, heard, rng, styles={"Tech House": 10, "Deep House": 6})
    assert named(deep, crate_of("techno", 30, TECHNO, rng, styles={"Techno": 30}))[0] == ("House", "Deep House")


def test_gives_a_crate_that_does_not_hang_together_only_a_style_its_tracks_carry_and_sound_like() -> None:
    rng = np.random.default_rng(3)
    shared = rng.normal(size=16)
    loose = crate_of("loose", 10, HOUSE, rng, shared, styles={"Deep House": 10})
    assert named(loose, crate_of("techno", 30, TECHNO, rng, shared, styles={"Techno": 30}))[0] == ("House", "House")


def test_calls_breakbeat_breaks() -> None:
    rng = np.random.default_rng(4)
    breaks = crate_of("breaks", 10, ("Breakbeat", "Ambient", "Fusion", "Indie Rock", "Acid"), rng)
    assert named(breaks, crate_of("techno", 30, TECHNO, rng))[0] == ("Breakbeat", "Breaks")


def test_never_names_a_crate_gangsta() -> None:
    rng = np.random.default_rng(5)
    rap = crate_of("rap", 10, ("Gangsta", "Ambient", "Fusion", "Indie Rock", "Acid"), rng, styles={"Gangsta": 10}, genres=("Hip Hop",))
    assert named(rap, crate_of("techno", 30, TECHNO, rng))[0] == ("Hip Hop", "Hip Hop")


def test_lists_only_the_styles_true_of_most_of_a_crate() -> None:
    rng = np.random.default_rng(6)
    deep = crate_of("deep", 10, HOUSE, rng, styles={"Deep House": 10, "Tech House": 4, "Gangsta": 10})
    library = naming.library([*deep, *crate_of("techno", 30, TECHNO, rng)], CLASSES)
    assert naming.bars(library, list(range(10))) == [("Deep House", 1.0)]


@pytest.mark.parametrize(
    ("display", "family", "shown"),
    [("Deep House", "house", "Deep"), ("Tech House", "house", "Techy"), ("Nu-Disco", "disco", None), ("Pop Rock", "rock", None)],
)
def test_reads_a_style_inside_its_own_folder_without_the_folder_word(display: str, family: str, shown: str | None) -> None:
    assert naming.strip(display, family) == shown


def head(display: str, kind: str = "family") -> naming.Head:
    return naming.Head("style:deep house" if display == "Deep House" else f"style:{display.lower()}", display, kind, "tags")


def word(display: str, kind: str = "sub", z: float = 3.0, key: str | None = None) -> naming.Word:
    return naming.Word(key or f"style:{display.lower()}", display, kind, np.zeros(1, dtype=bool), 0.7, "tags", z=z)


def entry(display: str, siblings: tuple[int, ...], *words: naming.Word) -> naming.Entry:
    return naming.Entry("house", head(display), list(words), list(siblings), [])


def chosen(entries: list[naming.Entry], similarity: np.ndarray) -> list[str]:
    return [naming.render(each.head, words) for each, words in zip(entries, naming.solve(entries, similarity))]


@pytest.mark.parametrize(
    ("first", "second", "why"),
    [
        ("House", "House", "same name"),
        ("Housey Techno", "Techy House", "same words"),
        ("House", "Deep House", "nested"),
        ("House", "Housey Breaks", None),
        ("Garage House", "House & UK Garage", None),
        ("Fast House", "Slow House", None),
    ],
)
def test_tells_when_two_names_clash(first: str, second: str, why: str | None) -> None:
    assert naming.clash(first, second) == why


@pytest.mark.parametrize(
    ("top", "words", "name"),
    [
        ("House", [word("Acid", "adj"), word("Fast", "tempo"), word("2010s", "era")], "Fast 2010s Acid House"),
        ("Techno", [word("Electro", "adj"), word("Housey", "cross")], "Housey Electro Techno"),
        ("Minimal", [word("Tech House", "adj")], "Minimal & Tech House"),
        ("Deep House", [word("Techy", key="style:tech house")], "Deep Tech House"),
        ("Ambient", [word("Beatless", "rhythm")], "Beatless Ambient"),
    ],
)
def test_puts_tempo_then_era_then_voice_then_flavour_before_the_style(top: str, words: list[naming.Word], name: str) -> None:
    assert naming.render(head(top, "sub-genre"), words) == name


@pytest.mark.parametrize(
    ("words", "allowed"),
    [
        ((word("Fast", "tempo"), word("Slow", "tempo")), False),
        ((word("Vocal", "voice"), word("Beatless", "rhythm")), False),
        ((word("Acid", "adj"), word("Deep"), word("Housey", "cross")), False),
        ((word("Tech House", "adj"), word("UK Garage", "cross")), False),
        ((word("Techy", "cross"), word("Techno", "adj")), False),
        ((word("Fast", "tempo"), word("2010s", "era"), word("Acid", "adj")), True),
    ],
)
def test_keeps_a_name_to_three_words_with_one_of_each_kind(words: tuple[naming.Word, ...], allowed: bool) -> None:
    assert naming.valid(words) == allowed


def test_adds_the_most_telling_word_only_where_names_would_clash() -> None:
    entries = [
        entry("House", (1,), word("Acid", "adj", z=5.0), word("Fast", "tempo", z=-2.0)),
        entry("House", (0,), word("Slow", "tempo", z=1.0)),
        entry("Reggae", (), word("70s", "era", z=4.0)),
    ]
    assert chosen(entries, np.eye(3)) == ["Acid House", "Slow House", "Reggae"]


@pytest.mark.parametrize(("kept", "name"), [(None, "Acid House"), ("Acid House", "Slow House")])
def test_steers_new_names_clear_of_names_that_stay(kept: str | None, name: str) -> None:
    entries = [replace(entry("House", (1,)), pinned=kept), entry("House", (0,), word("Acid", "adj", z=5.0), word("Slow", "tempo", z=1.0))]
    assert chosen(entries, np.eye(2))[1] == name


@pytest.mark.parametrize(
    ("near", "saved", "new", "loose", "folded"),
    [
        ([1], "Deep House", "Deep House", False, {1: 0}),
        ([], "Deep House", "Deep House", False, {}),
        ([1], "Deep House", "House", True, {1: 0}),
        ([1], "Deep House", "House", False, {1: 0}),
        ([1], "House", "Deep House", False, {}),
        ([1], "Deep House", "Acid House", False, {}),
    ],
)
def test_folds_a_new_crate_into_a_saved_one_only_when_no_word_tells_them_apart_and_they_sound_alike(
    near: list[int], saved: str, new: str, loose: bool, folded: dict[int, int]
) -> None:
    described = [replace(entry("House", (1,)), near=near), entry("House", (0,))]
    remembered = [naming.Saved(saved, "House", True, True), None]
    assert naming.twins(described, remembered, [("House", saved), ("House", new)], [False, loose], np.eye(2)) == folded


def test_leaves_a_clash_no_word_settles_between_the_two_most_alike_crates() -> None:
    entries = [entry("House", (1, 2), word("Acid", "adj")), entry("House", (0, 2), word("Acid", "adj")), entry("House", (0, 1))]
    similarity = np.array([[1.0, 0.9, 0.1], [0.9, 1.0, 0.1], [0.1, 0.1, 1.0]])
    assert chosen(entries, similarity) == ["Acid House", "Acid House", "House"]


@pytest.mark.parametrize(("dated", "in_decade", "era"), [(12, 8, ["90s"]), (12, 7, []), (5, 5, [])])
def test_names_an_era_when_two_thirds_of_the_dated_tracks_share_a_decade(dated: int, in_decade: int, era: list[str]) -> None:
    rng = np.random.default_rng(7)
    years = [1994] * in_decade + [2012] * (dated - in_decade) + [0] * (12 - dated)
    old = [replace(each, year=year) for each, year in zip(crate_of("old", 12, HOUSE, rng), years)]
    new = [replace(each, year=2015) for each in crate_of("new", 36, TECHNO, rng)]
    library = naming.library([*old, *new], CLASSES)
    assert [each.display for each in naming.era_words(library, naming.crate(library, list(range(12))))] == era


@pytest.mark.parametrize(("sound", "sung", "vocal"), [(HOUSE, 7, True), (HOUSE, 5, False), (TECHNO, 7, False), (TECHNO, 8, True)])
def test_calls_a_crate_vocal_when_far_more_of_it_has_a_voice_than_the_rest_of_its_folder(
    sound: tuple[str, ...], sung: int, vocal: bool
) -> None:
    rng = np.random.default_rng(8)
    mine, other = crate_of("mine", 10, sound, rng), crate_of("other", 10, sound, rng)
    library = naming.library([*mine, *other], CLASSES, vocal=frozenset(each.path for each in mine[:sung] + other[:2]))
    found = naming.crates(library, [list(range(10)), list(range(10, 20))])
    assert (naming.vocal_word(library, found[0], [found[1]]) is not None) == vocal


@pytest.mark.parametrize(("mine", "theirs", "shown"), [(128.0, 120.0, "Fast"), (120.0, 128.0, "Slow"), (122.0, 120.0, None)])
def test_calls_a_crate_fast_or_slow_against_the_rest_of_its_folder(mine: float, theirs: float, shown: str | None) -> None:
    rng = np.random.default_rng(9)
    quick, steady = crate_of("quick", 10, HOUSE, rng), crate_of("steady", 10, HOUSE, rng)
    library = naming.library([*quick, *steady], CLASSES, tempos={each.path: mine for each in quick} | {each.path: theirs for each in steady})
    found = naming.crates(library, [list(range(10)), list(range(10, 20))])
    tempo = naming.tempo_word(library, found[0], [found[1]])
    assert (tempo.display if tempo else None) == shown


@pytest.mark.parametrize(("silent", "beatless"), [(5, True), (4, False)])
def test_calls_a_crate_beatless_when_half_its_tracks_have_no_beat(silent: int, beatless: bool) -> None:
    rng = np.random.default_rng(10)
    drift = crate_of("drift", 10, ("Ambient", "House", "Fusion", "Indie Rock", "Acid"), rng, styles={"Ambient": 10})
    library = naming.library([*drift, *crate_of("drums", 10, HOUSE, rng)], CLASSES, silent=frozenset(each.path for each in drift[:silent]))
    words = naming.candidate_words(library, naming.crate(library, list(range(10))), "ambient")
    assert ("Beatless" in [each.display for each in words]) == beatless


@pytest.mark.parametrize(("kicks", "beatless"), [(True, False), (False, True)])
def test_counts_an_electronic_track_without_kicks_as_beatless(kicks: bool, beatless: bool) -> None:
    tracks = [track("/a.flac", HOUSE), track("/b.flac", ("Fusion", "House"))]
    kickless = frozenset() if kicks else frozenset({"/a.flac", "/b.flac"})
    assert naming.beatless(tracks, CLASSES, frozenset({"/c.flac"}), kickless) == ({"/c.flac", "/a.flac"} if beatless else {"/c.flac"})


def test_merges_look_alike_crates_in_a_folder_that_no_true_word_tells_apart() -> None:
    rng = np.random.default_rng(11)
    shared = rng.normal(size=16)
    first, second = crate_of("first", 10, HOUSE, rng, shared), crate_of("second", 10, HOUSE, rng, shared)
    techno = crate_of("techno", 20, TECHNO, rng, styles={"Techno": 20})
    groups, names = naming.folded(naming.library([*first, *second, *techno], CLASSES), [list(range(10)), list(range(10, 20)), list(range(20, 40))])
    assert ([len(group) for group in groups], names) == ([20, 20], [("House", "House"), ("Techno", "Techno")])


def test_keeps_crates_apart_when_the_merged_crate_would_lose_its_name() -> None:
    rng = np.random.default_rng(12)
    shared = rng.normal(size=16)
    acid = crate_of("acid", 10, HOUSE, rng, shared, styles={"Acid House": 10})
    plain = crate_of("plain", 20, HOUSE, rng, shared + rng.normal(scale=0.3, size=16))
    deep = crate_of("deep", 10, HOUSE, rng, styles={"Deep House": 10})
    groups = [list(range(10)), list(range(10, 30)), list(range(30, 40))]
    found, names = naming.folded(naming.library([*acid, *plain, *deep], CLASSES), groups)
    assert (found, names) == (groups, [("House", "Acid House"), ("House", "House"), ("House", "Deep House")])
