import json
import math
import multiprocessing
import os
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from crate_sort import db
from crate_sort.config import Config

MODEL_URL = "https://essentia.upf.edu/models/feature-extractors/discogs-effnet"
MODEL_NAME = "discogs-effnet-bsdynamic-1"
ANALYSIS_RATE = 44100
MODEL_RATE = 16000
PATCH_FRAMES = 128
PATCH_HOP = 62
MAX_PATCHES = 48
MAX_SECONDS = 20 * 60


@dataclass(frozen=True)
class Result:
    path: str
    mtime: float
    duration: float | None = None
    bpm: float | None = None
    key: str | None = None
    scale: str | None = None
    key_strength: float | None = None
    rms_db: float | None = None
    danceability: float | None = None
    onset_rate: float | None = None
    activations: bytes | None = None
    embedding: bytes | None = None
    error: str | None = None


def ensure_model(models_dir: Path) -> Path:
    models_dir.mkdir(parents=True, exist_ok=True)
    for suffix in (".onnx", ".json"):
        target = models_dir / f"{MODEL_NAME}{suffix}"
        if not target.exists():
            urllib.request.urlretrieve(f"{MODEL_URL}/{MODEL_NAME}{suffix}", target)
    return models_dir / f"{MODEL_NAME}.onnx"


def style_classes(models_dir: Path) -> list[str]:
    return json.loads((models_dir / f"{MODEL_NAME}.json").read_text())["classes"]


def init_worker(model_path: str) -> None:
    import essentia
    import onnxruntime

    essentia.log.warningActive = False
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    globals()["SESSION"] = onnxruntime.InferenceSession(model_path, options)


def mel_patches(audio16: np.ndarray) -> np.ndarray:
    import essentia.standard as es

    mel = es.TensorflowInputMusiCNN()
    frames = np.array([mel(frame) for frame in es.FrameGenerator(audio16, frameSize=512, hopSize=256, startFromZero=True)])
    starts = range(0, len(frames) - PATCH_FRAMES + 1, PATCH_HOP)
    spread = np.unique(np.linspace(0, len(starts) - 1, min(len(starts), MAX_PATCHES)).astype(int))
    return np.array([frames[starts[i] : starts[i] + PATCH_FRAMES] for i in spread], dtype=np.float32)


def analyse_file(job: tuple[str, float]) -> Result:
    import essentia.standard as es

    path, mtime = job
    try:
        audio = es.MonoLoader(filename=path, sampleRate=ANALYSIS_RATE)()[: ANALYSIS_RATE * MAX_SECONDS]
        if len(audio) < ANALYSIS_RATE * 10:
            return Result(path, mtime, error="shorter than 10 seconds")
        bpm = es.RhythmExtractor2013(method="degara")(audio)[0]
        key, scale, strength = es.KeyExtractor(profileType="edma")(audio)
        rms = float(np.sqrt(np.mean(np.square(audio))))
        danceability = es.Danceability()(audio)[0]
        onset_rate = es.OnsetRate()(audio)[1]
        audio16 = es.Resample(inputSampleRate=ANALYSIS_RATE, outputSampleRate=MODEL_RATE, quality=4)(audio)
        activations, embeddings = globals()["SESSION"].run(None, {"melspectrogram": mel_patches(audio16)})
        return Result(
            path,
            mtime,
            duration=len(audio) / ANALYSIS_RATE,
            bpm=float(bpm),
            key=key,
            scale=scale,
            key_strength=float(strength),
            rms_db=20 * math.log10(max(rms, 1e-9)),
            danceability=float(danceability),
            onset_rate=float(onset_rate),
            activations=activations.mean(axis=0).astype(np.float16).tobytes(),
            embedding=embeddings.mean(axis=0).astype(np.float16).tobytes(),
        )
    except Exception as error:
        return Result(path, mtime, error=f"{type(error).__name__}: {error}")


def store(connection, result: Result) -> None:
    connection.execute(
        """
        INSERT OR REPLACE INTO analysis
            (path, mtime, duration, bpm, key, scale, key_strength, rms_db, danceability, onset_rate,
             activations, embedding, error)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            result.path,
            result.mtime,
            result.duration,
            result.bpm,
            result.key,
            result.scale,
            result.key_strength,
            result.rms_db,
            result.danceability,
            result.onset_rate,
            result.activations,
            result.embedding,
            result.error,
        ),
    )


def analyse(config: Config, workers: int | None = None, limit: int | None = None, retry_errors: bool = False) -> dict[str, int]:
    connection = db.connect(config.database_path)
    model = ensure_model(config.models_dir)
    pending = [
        (row["path"], row["mtime"])
        for row in connection.execute(
            """
            SELECT t.path, t.mtime FROM tracks t
            LEFT JOIN analysis a ON a.path = t.path
            WHERE a.path IS NULL OR a.mtime != t.mtime OR (? AND a.error IS NOT NULL)
            ORDER BY t.path
            """,
            (retry_errors,),
        )
    ][:limit]
    pool_size = workers or max((os.cpu_count() or 4) - 2, 1)
    started = time.time()
    with multiprocessing.get_context("spawn").Pool(pool_size, init_worker, (str(model),)) as pool:
        results = pool.imap_unordered(analyse_file, pending, chunksize=1)
        errors = 0
        for index, result in enumerate(results, 1):
            store(connection, result)
            connection.commit()
            errors += result.error is not None
            if index % 10 == 0 or index == len(pending):
                elapsed = time.time() - started
                remaining = elapsed / index * (len(pending) - index)
                print(f"[{index}/{len(pending)}] {elapsed / 60:.1f} min elapsed, ~{remaining / 60:.0f} min left, {errors} errors", flush=True)
    connection.commit()
    return {"analysed": len(pending), "errors": errors}
