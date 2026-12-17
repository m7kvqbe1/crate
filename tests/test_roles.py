from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from crate import roles
from crate.cluster import Track

CLASSES = ["Electronic---House", "Electronic---Techno", "Electronic---Ambient", "Funk / Soul---Disco"]
MODEL_CLASSES = (Path(__file__).parent / "fixtures" / "discogs-effnet-classes.txt").read_text().splitlines()


def make_track(path: str, style: int, level: float) -> Track:
    activations = np.zeros(len(CLASSES), dtype=np.float32)
    activations[style] = 1
    return Track(
        path=path, artist=None, title=None, bpm=118 + level * 12, key="8A", rms_db=-14 + level * 6, danceability=1,
        onset_rate=3 + level * 3, styles=(), activations=activations, embedding=np.zeros(2, dtype=np.float32),
    )


@pytest.mark.parametrize(
    ("style", "family"),
    [(0, "House"), (1, "Techno"), (2, None), (3, "House")],
)
def test_groups_styles_into_dance_families(style: int, family: str | None) -> None:
    assert roles.family(make_track("/t", style, 0.5), CLASSES) == family


@pytest.mark.parametrize(
    ("style", "family"),
    [
        ("Electronic---Disco", "House"),
        ("Funk / Soul---Disco", "House"),
        ("Hip Hop---Electro", "Electro & Breaks"),
        ("Electronic---Dubstep", "Electro & Breaks"),
        ("Electronic---Drum n Bass", "Drum & Bass"),
        ("Electronic---Psy-Trance", "Trance"),
        ("Electronic---Hardcore", "Hard Dance"),
        ("Rock---Hardcore", None),
        ("Funk / Soul---Funk", "Funk & Soul"),
        ("Hip Hop---Boom Bap", "Hip-Hop & R&B"),
        ("Hip Hop---Trip Hop", None),
        ("Reggae---Dub", None),
        ("Electronic---Experimental", None),
    ],
)
def test_tells_styles_apart_by_their_genre(style: str, family: str | None) -> None:
    activations = np.zeros(len(MODEL_CLASSES), dtype=np.float32)
    activations[MODEL_CLASSES.index(style)] = 1
    assert roles.family(replace(make_track("/t", 0, 0.5), activations=activations), MODEL_CLASSES) == family


@pytest.mark.parametrize("family", list(roles.FAMILIES))
def test_every_family_style_is_one_the_model_knows(family: str) -> None:
    styles = [style for style, found in roles.FAMILY_OF.items() if found == family]
    assert styles and [style for style in styles if style not in MODEL_CLASSES] == []


@pytest.mark.parametrize(
    ("counts", "offered", "default"),
    [
        ({"House": 40, "Techno": 39}, ["House"], "House"),
        ({"House": 39, "Techno": 41, "Trance": 60}, ["Techno", "Trance"], "Trance"),
        ({"House": 41, "Drum & Bass": 300}, ["House", "Drum & Bass"], "House"),
        ({None: 500, "Techno": 12}, [], None),
    ],
)
def test_offers_only_families_the_library_has_plenty_of(
    counts: dict[str | None, int], offered: list[str], default: str | None
) -> None:
    families = [family for family, count in counts.items() for _ in range(count)]
    assert (roles.offered(families), roles.default_family(families)) == (offered, default)


def test_ranks_spread_from_nought_to_one() -> None:
    assert roles.ranks(np.array([5.0, 1.0, 3.0])).tolist() == [1.0, 0.0, 0.5]


@pytest.mark.parametrize(
    ("drive", "feeling", "danceable", "role"),
    [
        (0.95, 0.0, 1.0, "peak"),
        (0.1, 0.0, 1.0, "warm-up"),
        (0.1, 0.0, 0.2, None),
        (0.5, 1.0, 1.0, "closing"),
        (0.5, 0.0, 1.0, None),
    ],
)
def test_assigns_set_roles(drive: float, feeling: float, danceable: float, role: str | None) -> None:
    drives = np.array([drive, 0.4, 0.6, 0.45, 0.55])
    emotion = np.array([feeling, 0.5, 0.5, 0.5, 0.5])
    assert roles.assign(drives, emotion, np.array([danceable, 1, 1, 1, 1]))[0] == role


def test_builds_role_playlists_per_family() -> None:
    house = [make_track(f"/house/{n}", 0, n / 39) for n in range(40)]
    techno = [make_track(f"/techno/{n}", 1, n / 39) for n in range(40)]
    ambient = [make_track(f"/ambient/{n}", 2, n / 39) for n in range(39)]
    tracks = house + techno + ambient
    levels = np.array([(n % 40) / 39 for n in range(len(tracks))])
    moods = {
        "mood_party": levels, "mood_aggressive": levels, "mood_relaxed": 1 - levels,
        "mood_happy": np.zeros(len(tracks)), "mood_sad": np.sin(levels * 9) ** 2, "danceability": np.ones(len(tracks)),
    }
    found = roles.role_playlists(tracks, CLASSES, moods)
    assert [(playlist["folder"], playlist["name"]) for playlist in found] == [
        ("House", "Warm-up"), ("House", "Peak time"), ("House", "Closing"),
        ("Techno", "Warm-up"), ("Techno", "Peak time"), ("Techno", "Closing"),
    ]
    peak = next(playlist for playlist in found if playlist["id"] == "role-House-peak")
    assert peak["tracks"] == [f"/house/{n}" for n in range(32, 40)]
    assert not any(path.startswith("/ambient") for playlist in found for path in playlist["tracks"])
