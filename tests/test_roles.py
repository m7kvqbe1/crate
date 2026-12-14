import numpy as np
import pytest

from crate_sort import roles
from crate_sort.cluster import Track

CLASSES = ["Electronic---House", "Electronic---Techno", "Electronic---Ambient", "Funk / Soul---Disco"]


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
    house = [make_track(f"/house/{n}", 0, n / 19) for n in range(20)]
    techno = [make_track(f"/techno/{n}", 1, n / 19) for n in range(20)]
    ambient = [make_track(f"/ambient/{n}", 2, n / 19) for n in range(5)]
    tracks = house + techno + ambient
    levels = np.array([(n % 20) / 19 for n in range(len(tracks))])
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
    assert peak["tracks"] == [f"/house/{n}" for n in range(16, 20)]
    assert not any(path.startswith("/ambient") for playlist in found for path in playlist["tracks"])
