from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

import numpy as np

from crate.mix.model import Grid

if TYPE_CHECKING:
    from crate.cluster import Track

AGREE = 0.02
GRIDDED_SHARE = 0.5
MAX_SPREAD = 1.37
HEARD_VOTES = (1.5, 1.0)
FAMILY_STYLES: dict[str, tuple[str, ...]] = {
    "dnb": ("Drum n Bass", "Jungle", "Breakcore", "Darkstep", "Neurofunk", "Liquid Funk", "Techstep"),
    "dubstep": ("Dubstep", "Grime", "Halftime", "Bass Music"),
    "garage": ("UK Garage", "Speed Garage", "Bassline", "UK Funky"),
    "juke": ("Juke", "Footwork", "Ghetto", "Ghettotech"),
    "house": (
        "House", "Deep House", "Tech House", "Garage House", "Acid House", "Italo House", "Ghetto House", "Hip-House",
        "Progressive House", "Tribal House", "Euro House", "Hard House", "Nu-Disco", "Minimal", "Electro House", "Beatdown", "Latin",
    ),
    "techno": (
        "Techno", "Minimal Techno", "Dub Techno", "Deep Techno", "Hard Techno", "Acid", "Schranz", "Bleep", "Industrial", "EBM",
        "New Beat", "Rhythmic Noise",
    ),
    "electro": ("Electro", "Freestyle", "Miami Bass"),
    "breaks": ("Breakbeat", "Breaks", "Progressive Breaks", "Big Beat", "Broken Beat"),
    "trance": ("Trance", "Progressive Trance", "Goa Trance", "Psy-Trance", "Hard Trance", "Tech Trance"),
    "hardcore": ("Hardcore", "Happy Hardcore", "Gabber", "Hardstyle", "Speedcore"),
    "hiphop": (
        "Boom Bap", "Gangsta", "Conscious", "Jazzy Hip-Hop", "Hardcore Hip-Hop", "Pop Rap", "Instrumental", "G-Funk", "Thug Rap",
        "RnB/Swing", "Hip Hop", "Cut-up/DJ", "Turntablism", "Britcore", "Ragga HipHop", "Trip Hop", "Abstract", "New Jack Swing",
    ),
    "reggae": ("Reggae", "Roots Reggae", "Rocksteady", "Dancehall", "Lovers Rock", "Dub", "Reggae-Pop", "Ska", "Calypso"),
    "funk": ("Funk", "Soul", "Jazz-Funk", "Afrobeat", "Boogie", "Rhythm & Blues", "P.Funk", "Neo Soul", "Gospel"),
    "disco": ("Disco", "Italo-Disco", "Euro-Disco", "Hi NRG", "Synth-pop"),
    "downtempo": ("Downtempo", "Future Jazz", "Acid Jazz", "Leftfield", "Chillwave"),
    "ambient": (
        "Ambient", "Drone", "Dark Ambient", "Modern Classical", "New Age", "Musique Concrète", "Field Recording", "Berlin-School",
        "Experimental", "Sound Collage", "Neo-Classical", "Contemporary", "Post-Modern",
    ),
}
PRIOR: dict[str, tuple[float, float]] = {
    "dnb": (155.0, 180.0),
    "dubstep": (130.0, 150.0),
    "garage": (125.0, 142.0),
    "juke": (135.0, 165.0),
    "house": (110.0, 135.0),
    "techno": (115.0, 155.0),
    "electro": (105.0, 150.0),
    "breaks": (110.0, 150.0),
    "trance": (125.0, 150.0),
    "hardcore": (140.0, 200.0),
    "hiphop": (75.0, 115.0),
    "reggae": (60.0, 120.0),
    "funk": (80.0, 135.0),
    "disco": (100.0, 135.0),
    "downtempo": (70.0, 125.0),
}
STYLE_FAMILY = {style.lower(): family for family, styles in FAMILY_STYLES.items() for style in styles}


def heard_styles(track: "Track", classes: list[str]) -> list[str]:
    if not classes:
        return []
    return [classes[i].split("---")[-1] for i in np.argsort(track.activations)[::-1][: len(HEARD_VOTES)]]


def family_of(styles: Sequence[str], heard: Sequence[str]) -> str | None:
    votes = [(STYLE_FAMILY.get(style.lower()), 1.0) for style in styles] + [
        (STYLE_FAMILY.get(style.lower()), weight) for style, weight in zip(heard, HEARD_VOTES)
    ]
    totals = {family: sum(weight for other, weight in votes if other == family) for family, _ in votes if family}
    return max(totals, key=totals.__getitem__, default=None)


def inside(bpm: float, family: str | None) -> bool | None:
    if family is None or family not in PRIOR or not bpm > 0:
        return None
    low, high = PRIOR[family]
    return bool(low <= bpm <= high)


def chosen(bpm: float, grid: float, family: str | None) -> float:
    disagree = abs(bpm / grid - 1) > AGREE
    return bpm if disagree and inside(bpm, family) and inside(grid, family) is False else grid


def tempos(tracks: Sequence["Track"], classes: list[str], grids: Mapping[str, tuple[Grid, float]]) -> dict[str, float]:
    return {
        track.path: chosen(track.bpm, grids[track.path][0].bpm, family_of(track.styles, heard_styles(track, classes)))
        for track in tracks
        if track.path in grids
    }


def gridded_enough(values: Sequence[float | None]) -> bool:
    gridded = sum(value is not None for value in values)
    return gridded > 0 and gridded >= GRIDDED_SHARE * len(values)


def crate_range(values: Sequence[float | None]) -> str | None:
    if not gridded_enough(values):
        return None
    gridded = sorted(value for value in values if value is not None)
    low, high = gridded[len(gridded) // 10], gridded[len(gridded) * 9 // 10]
    return f"{low:.0f}–{high:.0f}" if high / low <= MAX_SPREAD else None
