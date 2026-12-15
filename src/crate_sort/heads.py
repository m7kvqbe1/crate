import json
from pathlib import Path

import numpy as np

from crate_sort.analyse import download
from crate_sort.cluster import Track
from crate_sort.models import POSITIVE, head_model


def predict(models_dir: Path, tracks: list[Track], head: str) -> np.ndarray:
    import onnxruntime

    if not tracks:
        return np.zeros(0, dtype=np.float32)
    name = head_model(head)
    session = onnxruntime.InferenceSession(str(download(models_dir, name)))
    classes = json.loads((models_dir / f"{name}.json").read_text())["classes"]
    embeddings = np.array([track.embedding for track in tracks], dtype=np.float32)
    return session.run(None, {session.get_inputs()[0].name: embeddings})[0][:, classes.index(POSITIVE[head])]
