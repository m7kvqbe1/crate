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
