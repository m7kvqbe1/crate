from collections import Counter
from pathlib import Path

import numpy as np

from crate import heads
from crate.cluster import Playlist, Track, by_bpm

FAMILIES: dict[str, dict[str, tuple[str, ...]]] = {
    "House": {
        "Electronic": (
            "House", "Deep House", "Tech House", "Progressive House", "Acid House", "Disco", "Nu-Disco", "Tribal House",
            "Ghetto House", "Euro House", "Garage House", "Italo House", "Hip-House", "Beatdown", "Italo-Disco",
        ),
        "Funk / Soul": ("Disco",),
    },
    "Techno": {
        "Electronic": ("Techno", "Minimal Techno", "Minimal", "Dub Techno", "Deep Techno", "Hard Techno", "Acid", "Bleep", "Schranz"),
    },
    "Electro & Breaks": {
        "Electronic": (
            "Electro", "Breakbeat", "Breaks", "Progressive Breaks", "UK Garage", "Speed Garage", "Dubstep", "Broken Beat",
            "Ghetto", "Juke", "Bassline", "Freestyle",
        ),
        "Hip Hop": ("Electro", "Miami Bass"),
    },
    "Drum & Bass": {"Electronic": ("Drum n Bass", "Jungle", "Halftime")},
    "Trance": {"Electronic": ("Trance", "Progressive Trance", "Psy-Trance", "Goa Trance", "Hard Trance", "Tech Trance", "Hands Up")},
    "Hard Dance": {
        "Electronic": ("Hardstyle", "Hardcore", "Gabber", "Happy Hardcore", "Speedcore", "Hard House", "Jumpstyle", "Makina", "Donk"),
    },
    "Funk & Soul": {
        "Funk / Soul": ("Funk", "Soul", "Boogie", "P.Funk", "Free Funk", "Afrobeat", "Rhythm & Blues", "UK Street Soul"),
        "Jazz": ("Jazz-Funk", "Afrobeat"),
        "Electronic": ("Euro-Disco", "Hi NRG"),
    },
    "Hip-Hop & R&B": {
        "Hip Hop": (
            "Boom Bap", "Bounce", "Britcore", "Cloud Rap", "Conscious", "Crunk", "Cut-up/DJ", "G-Funk", "Gangsta", "Grime",
            "Hardcore Hip-Hop", "Horrorcore", "Instrumental", "Jazzy Hip-Hop", "Pop Rap", "Ragga HipHop", "RnB/Swing", "Screw",
            "Thug Rap", "Trap", "Turntablism", "Bass Music",
        ),
        "Electronic": ("Hip Hop", "Grime"),
        "Funk / Soul": ("Contemporary R&B", "Neo Soul", "New Jack Swing", "Swingbeat"),
    },
}
FAMILY_OF = {
    f"{genre}---{style}": family for family, genres in FAMILIES.items() for genre, styles in genres.items() for style in styles
}
MIN_FAMILY_TRACKS = 40
DEFAULT_FAMILY = "House"
MOODS = ("mood_party", "mood_aggressive", "mood_relaxed", "mood_happy", "mood_sad", "danceability")
PEAK_SHARE = 0.2
WARM_UP_SHARE = 0.25
CLOSING_SHARE = 0.35
MIN_DANCEABLE = 0.5
ROLES = {
    "warm-up": ("Warm-up", "the deeper, more relaxed end: still danceable, room to build"),
    "peak": ("Peak time", "the most driving, party-ready tracks"),
    "closing": ("Closing", "emotional or uplifting tracks that still hold the floor"),
}


def family(track: Track, classes: list[str]) -> str | None:
    if not classes:
        return None
    return FAMILY_OF.get(classes[int(np.argmax(track.activations))])


def offered(families: list[str | None]) -> list[str]:
    counts = Counter(families)
    return [name for name in FAMILIES if counts[name] >= MIN_FAMILY_TRACKS]


def default_family(families: list[str | None]) -> str | None:
    found = offered(families)
    return DEFAULT_FAMILY if DEFAULT_FAMILY in found else max(found, key=Counter(families).__getitem__, default=None)


def ranks(values: np.ndarray) -> np.ndarray:
    return values.argsort().argsort() / max(len(values) - 1, 1)


def drive(tracks: list[Track], moods: dict[str, np.ndarray]) -> np.ndarray:
    measures = [
        moods["mood_party"],
        moods["mood_aggressive"],
        -moods["mood_relaxed"],
        np.array([track.onset_rate for track in tracks]),
        np.array([track.rms_db for track in tracks]),
        np.array([track.bpm for track in tracks]),
    ]
    return ranks(np.mean([ranks(measure) for measure in measures], axis=0))


def assign(drives: np.ndarray, emotion: np.ndarray, danceable: np.ndarray) -> list[str | None]:
    middle = [i for i, level in enumerate(drives) if WARM_UP_SHARE < level < 1 - PEAK_SHARE]
    feeling = dict(zip(middle, ranks(emotion[middle]))) if middle else {}

    def role(i: int) -> str | None:
        if drives[i] >= 1 - PEAK_SHARE:
            return "peak"
        if drives[i] <= WARM_UP_SHARE:
            return "warm-up" if danceable[i] >= MIN_DANCEABLE else None
        return "closing" if feeling.get(i, 0) >= 1 - CLOSING_SHARE else None

    return [role(i) for i in range(len(drives))]


def family_playlists(name: str, members: list[int], tracks: list[Track], moods: dict[str, np.ndarray]) -> list[Playlist]:
    if not members:
        return []
    local = {head: values[members] for head, values in moods.items()}
    roles = assign(drive([tracks[i] for i in members], local), local["mood_happy"] + local["mood_sad"], local["danceability"])
    return [
        {
            "id": f"role-{name}-{key}",
            "name": label,
            "folder": name,
            "description": f"{roles.count(key)} tracks: {about}",
            "tracks": by_bpm([members[i] for i, found in enumerate(roles) if found == key], tracks),
        }
        for key, (label, about) in ROLES.items()
        if key in roles
    ]


def role_playlists(tracks: list[Track], classes: list[str], moods: dict[str, np.ndarray]) -> list[Playlist]:
    families = [family(track, classes) for track in tracks]
    return [
        playlist
        for name in offered(families)
        for playlist in family_playlists(name, [i for i, found in enumerate(families) if found == name], tracks, moods)
    ]


def moods(models_dir: Path, tracks: list[Track]) -> dict[str, np.ndarray]:
    return {head: heads.predict(models_dir, tracks, head) for head in MOODS}
