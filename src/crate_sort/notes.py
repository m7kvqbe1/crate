from dataclasses import dataclass
from pathlib import Path

import numpy as np

from crate_sort.analyse import download
from crate_sort.cluster import Playlist, Track, energies

VOICE_URL = "https://essentia.upf.edu/models/classification-heads/voice_instrumental"
VOICE_NAME = "voice_instrumental-discogs-effnet-1"
VOCAL_THRESHOLD = 0.5
BLUE, TURQUOISE, GREEN, LEMON, ORANGE, RED = "0x0000FF", "0x25FDE9", "0x00FF00", "0xFFFF00", "0xFFA500", "0xFF0000"
ENERGY_COLOURS = {1: BLUE, 2: BLUE, 3: TURQUOISE, 4: TURQUOISE, 5: GREEN, 6: GREEN, 7: LEMON, 8: ORANGE, 9: RED, 10: RED}


@dataclass(frozen=True)
class Note:
    energy: int
    vocal: bool
    styles: tuple[str, ...]
    vibe: str | None

    @property
    def colour(self) -> str:
        return ENERGY_COLOURS[self.energy]

    @property
    def comment(self) -> str:
        return " · ".join(part for part in (f"E{self.energy}", "vocal" if self.vocal else "", ", ".join(self.styles[:2])) if part)


def energy_score(rank: float) -> int:
    return min(int(rank * 10) + 1, 10)


def vocal_scores(models_dir: Path, tracks: list[Track]) -> np.ndarray:
    import onnxruntime

    session = onnxruntime.InferenceSession(str(download(models_dir, VOICE_URL, VOICE_NAME)))
    embeddings = np.array([track.embedding for track in tracks], dtype=np.float32).reshape(len(tracks), -1)
    return session.run(None, {"embeddings": embeddings})[0][:, 1] if tracks else np.zeros(0)


def heard_styles(track: Track, classes: list[str]) -> tuple[str, ...]:
    return tuple(classes[i].split("---")[-1] for i in np.argsort(track.activations)[::-1][:2])


def vibe_names(vibes: list[Playlist]) -> dict[str, str]:
    return {
        path: vibe["name"]
        for vibe in reversed(vibes)
        if vibe.get("id") != "unsorted"
        for path in vibe["tracks"]
    }


def build(tracks: list[Track], classes: list[str], vocals: np.ndarray, vibes: list[Playlist]) -> dict[str, Note]:
    ranks = energies(tracks)
    names = vibe_names(vibes)
    return {
        track.path: Note(
            energy=energy_score(float(rank)),
            vocal=bool(vocal >= VOCAL_THRESHOLD),
            styles=track.styles or heard_styles(track, classes),
            vibe=names.get(track.path),
        )
        for track, rank, vocal in zip(tracks, ranks, vocals)
    }
