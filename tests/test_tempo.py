import numpy as np
import pytest

from crate import tempo
from crate.cluster import Track
from crate.mix.model import Grid

CLASSES = ["Electronic---Drum n Bass", "Hip Hop---Boom Bap", "Electronic---House", "Electronic---Ambient"]
DNB = (0.9, 0.0, 0.1, 0.0)
BOOM_BAP = (0.0, 0.9, 0.1, 0.0)
HOUSE = (0.0, 0.0, 0.9, 0.1)
AMBIENT = (0.0, 0.0, 0.1, 0.9)


def track(bpm: float, heard: tuple[float, ...], styles: tuple[str, ...] = (), path: str = "/music/a.flac") -> Track:
    return Track(
        path=path, artist="Velvet Orchard", title="Copper Tide", bpm=bpm, key="8A", rms_db=-10, danceability=1, onset_rate=4,
        styles=styles, activations=np.array(heard, dtype=np.float32), embedding=np.array([1, 0], dtype=np.float32),
    )


def grid(bpm: float, steady: bool = True, **drift: tuple[tuple[float, float], ...]) -> tuple[Grid, float]:
    return Grid(bpm, 0.1, steady, 3.0, 0.4, **drift), 300.0


@pytest.mark.parametrize(
    ("styles", "heard", "family"),
    [
        (["Drum n Bass", "Jungle"], [], "dnb"),
        (["drum n bass"], [], "dnb"),
        (["House"], ["Boom Bap"], "hiphop"),
        (["House", "Deep House"], ["Boom Bap"], "house"),
        (["House", "Deep House"], ["Boom Bap", "Conscious"], "hiphop"),
        (["Techno", "House"], [], "techno"),
        (["Techno"], ["Ambient", "House"], "ambient"),
        ([], ["Ambient", "Techno", "Techno", "Techno"], "ambient"),
        (["Shoegaze"], ["Indie Rock"], None),
        ([], [], None),
    ],
)
def test_votes_for_a_family_by_style_and_by_ear(styles: list[str], heard: list[str], family: str | None) -> None:
    assert tempo.family_of(styles, heard) == family


@pytest.mark.parametrize(
    ("bpm", "family", "fits"),
    [
        (174.0, "dnb", True), (155.0, "dnb", True), (87.0, "dnb", False), (np.float64(87.0), "dnb", False), (87.0, None, None),
        (120.0, "ambient", None), (0.0, "house", None),
    ],
)
def test_checks_a_tempo_against_its_familys_usual_range(bpm: float, family: str | None, fits: bool | None) -> None:
    assert tempo.inside(bpm, family) is fits


def test_hears_the_two_strongest_styles() -> None:
    found = track(120.0, (0.9, 0.2, 0.1, 0.5))
    assert tempo.heard_styles(found, CLASSES) == ["Drum n Bass", "Ambient"]
    assert tempo.heard_styles(found, []) == []


@pytest.mark.parametrize(
    ("found", "stored", "chosen"),
    [
        (track(87.0, DNB), grid(174.0), 174.0),
        (track(87.0, DNB), grid(174.0, steady=False), 174.0),
        (track(87.0, DNB), grid(174.0, warp=((10.0, 0.01), (200.0, -0.02))), 174.0),
        (track(87.0, DNB), grid(174.0, steady=False, anchors=((0.0, 0.1), (1.0, 0.45))), 174.0),
        (track(87.5, BOOM_BAP), grid(175.0), 87.5),
        (track(87.5, BOOM_BAP), grid(np.float64(175.0)), 87.5),
        (track(87.5, BOOM_BAP, styles=("Jungle", "Drum n Bass")), grid(175.0), 175.0),
        (track(60.0, BOOM_BAP), grid(120.0), 120.0),
        (track(98.0, BOOM_BAP), grid(110.0), 110.0),
        (track(134.5, HOUSE), grid(136.0), 136.0),
        (track(87.5, AMBIENT), grid(175.0), 175.0),
    ],
)
def test_takes_a_tracks_tempo_from_its_beat_grid_unless_only_essentia_suits_its_style(
    found: Track, stored: tuple[Grid, float], chosen: float
) -> None:
    assert tempo.tempos([found], CLASSES, {found.path: stored}) == {found.path: chosen}


def test_leaves_tracks_without_a_beat_grid_out() -> None:
    gridded, gridless = track(87.0, DNB), track(124.0, HOUSE, path="/music/b.flac")
    assert tempo.tempos([gridded, gridless], CLASSES, {gridded.path: grid(174.0)}) == {gridded.path: 174.0}


@pytest.mark.parametrize(
    ("tempos", "shown"),
    [
        ([121.6, 126.2, 122.0], "122–126"),
        ([float(bpm) for bpm in range(100, 120)], "102–118"),
        ([87.0, *[174.0] * 9], "174–174"),
        ([120.0, None], "120–120"),
        ([120.0, 124.0, None, None], "120–124"),
        ([120.0, None, None], None),
        ([None, None], None),
        ([], None),
        ([100.0, 137.0], "100–137"),
        ([100.0, 137.5], None),
    ],
)
def test_spans_the_middle_of_a_crates_gridded_tempos(tempos: list[float | None], shown: str | None) -> None:
    assert tempo.crate_range(tempos) == shown
