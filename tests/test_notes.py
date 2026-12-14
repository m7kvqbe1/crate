import numpy as np
import pytest

from crate_sort import notes
from crate_sort.cluster import Track
from crate_sort.notes import Note


@pytest.mark.parametrize(("rank", "score"), [(0.0, 1), (0.05, 1), (0.1, 2), (0.55, 6), (0.95, 10), (1.0, 10)])
def test_scores_energy_from_one_to_ten(rank: float, score: int) -> None:
    assert notes.energy_score(rank) == score


@pytest.mark.parametrize(
    ("note", "comment", "colour"),
    [
        (Note(energy=3, vocal=False, styles=("Techno",), vibe=None), "E3 · Techno", "0x25FDE9"),
        (Note(energy=9, vocal=True, styles=("House", "Garage House", "Disco"), vibe="x"), "E9 · vocal · House, Garage House", "0xFF0000"),
        (Note(energy=1, vocal=True, styles=(), vibe=None), "E1 · vocal", "0x0000FF"),
    ],
)
def test_describes_tracks_for_the_decks(note: Note, comment: str, colour: str) -> None:
    assert (note.comment, note.colour) == (comment, colour)


def make_track(path: str, rms_db: float, styles: tuple[str, ...]) -> Track:
    return Track(
        path=path, artist=None, title=None, bpm=120, key="8A", rms_db=rms_db, danceability=rms_db, onset_rate=rms_db,
        styles=styles, activations=np.array([0.1, 0.7, 0.2], dtype=np.float32), embedding=np.zeros(4, dtype=np.float32),
    )


def test_builds_notes_from_analysis_and_playlists() -> None:
    tracks = [make_track("/quiet", -20, ()), make_track("/loud", -6, ("Techno",))]
    vibes = [{"id": "vibe-0", "name": "Banging", "tracks": ["/loud"]}, {"id": "unsorted", "name": "Unsorted", "tracks": ["/quiet"]}]
    built = notes.build(tracks, ["A---Ambient", "B---Dub", "C---Jazz"], np.array([0.9, 0.1]), vibes)
    assert built == {
        "/quiet": Note(energy=1, vocal=True, styles=("Dub", "Jazz"), vibe=None),
        "/loud": Note(energy=10, vocal=False, styles=("Techno",), vibe="Banging"),
    }
