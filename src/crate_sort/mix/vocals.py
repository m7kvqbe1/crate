import json
from pathlib import Path

import numpy as np

from crate_sort.analyse import MODEL_RATE, PATCH_FRAMES, PATCH_HOP, download, ensure_model
from crate_sort.heads import HEADS_URL, POSITIVE
from crate_sort.mix.model import BEATS_PER_BAR, Grid

HEAD = "voice_instrumental"
HEAD_NAME = f"{HEAD}-discogs-effnet-1"
FRAME_SIZE = 512
FRAME_HOP = 256
PATCH_STEP = PATCH_HOP * FRAME_HOP / MODEL_RATE
PATCH_LENGTH = PATCH_FRAMES * FRAME_HOP / MODEL_RATE
BATCH = 64


def mel_patches(audio16: np.ndarray) -> np.ndarray:
    import essentia.standard as es

    mel = es.TensorflowInputMusiCNN()
    framer = es.FrameGenerator(audio16, frameSize=FRAME_SIZE, hopSize=FRAME_HOP, startFromZero=True)
    frames = np.array([mel(frame) for frame in framer])
    starts = range(0, len(frames) - PATCH_FRAMES + 1, PATCH_HOP)
    return np.array([frames[start : start + PATCH_FRAMES] for start in starts], dtype=np.float32)


def resampled(mono: np.ndarray, rate: int) -> np.ndarray:
    import essentia.standard as es

    return es.Resample(inputSampleRate=rate, outputSampleRate=MODEL_RATE, quality=4)(np.ascontiguousarray(mono, dtype=np.float32))


class Voices:
    def __init__(self, models_dir: Path) -> None:
        import onnxruntime

        self.effnet = onnxruntime.InferenceSession(str(ensure_model(models_dir)))
        self.head = onnxruntime.InferenceSession(str(download(models_dir, f"{HEADS_URL}/{HEAD}", HEAD_NAME)))
        self.voice = json.loads((models_dir / f"{HEAD_NAME}.json").read_text())["classes"].index(POSITIVE[HEAD])

    def __call__(self, mono: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
        patches = mel_patches(resampled(mono, rate))
        if not len(patches):
            return np.zeros(0), np.zeros(0)
        batches = (patches[start : start + BATCH] for start in range(0, len(patches), BATCH))
        embeddings = np.concatenate([self.effnet.run(None, {"melspectrogram": batch})[1] for batch in batches])
        voice = self.head.run(None, {self.head.get_inputs()[0].name: embeddings})[0][:, self.voice]
        return np.arange(len(voice)) * PATCH_STEP + PATCH_LENGTH / 2, voice.astype(np.float64)


def per_bar(centres: np.ndarray, probabilities: np.ndarray, grid: Grid, bars: int, audible: np.ndarray) -> np.ndarray:
    which = np.floor(grid.beats(np.asarray(centres, dtype=np.float64)) / BEATS_PER_BAR).astype(np.int64)
    inside = (which >= 0) & (which < bars)
    sums = np.bincount(which[inside], weights=np.asarray(probabilities, dtype=np.float64)[inside], minlength=bars)
    counts = np.bincount(which[inside], minlength=bars)
    means = np.where(counts > 0, sums / np.maximum(counts, 1), 0.0)
    smoothed = (means + np.concatenate([means[:1], means[:-1]])) / 2
    return np.where(np.asarray(audible, dtype=bool), smoothed, 0.0)
