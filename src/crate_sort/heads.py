import json
from pathlib import Path

import numpy as np

from crate_sort.analyse import download
from crate_sort.cluster import Track

HEADS_URL = "https://essentia.upf.edu/models/classification-heads"
POSITIVE = {
    "voice_instrumental": "voice",
    "mood_party": "party",
    "mood_aggressive": "aggressive",
    "mood_relaxed": "relaxed",
    "mood_happy": "happy",
    "mood_sad": "sad",
    "danceability": "danceable",
}


def predict(models_dir: Path, tracks: list[Track], head: str) -> np.ndarray:
    import onnxruntime

    if not tracks:
        return np.zeros(0, dtype=np.float32)
    name = f"{head}-discogs-effnet-1"
    session = onnxruntime.InferenceSession(str(download(models_dir, f"{HEADS_URL}/{head}", name)))
    classes = json.loads((models_dir / f"{name}.json").read_text())["classes"]
    embeddings = np.array([track.embedding for track in tracks], dtype=np.float32)
    return session.run(None, {session.get_inputs()[0].name: embeddings})[0][:, classes.index(POSITIVE[head])]
