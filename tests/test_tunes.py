import numpy as np
import pytest

from crate_sort import tunes
from crate_sort.cluster import Track


def track(artist: str | None, title: str | None) -> Track:
    return Track(
        path="/music/file.flac", artist=artist, title=title, bpm=124, key="8A", rms_db=-10, danceability=1, onset_rate=4,
        styles=(), activations=np.zeros(2, dtype=np.float32), embedding=np.zeros(2, dtype=np.float32),
    )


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
    assert tunes.tune(track(artist, title)) == tune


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
    assert tunes.artists(credit) == names
