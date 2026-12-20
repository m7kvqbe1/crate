from pathlib import Path

ESSENTIA = "https://essentia.upf.edu/models"
EXTRACTOR = "discogs-effnet-bsdynamic-1"
BEATS = "beat_this-final0.ckpt"
VOCALS = "htdemucs_ft-vocals-04573f0d.safetensors"
MIXING = (BEATS, VOCALS)
POSITIVE = {
    "voice_instrumental": "voice",
    "mood_party": "party",
    "mood_aggressive": "aggressive",
    "mood_relaxed": "relaxed",
    "mood_happy": "happy",
    "mood_sad": "sad",
    "danceability": "danceable",
}
SUFFIXES = (".onnx", ".json")


def head_model(head: str) -> str:
    return f"{head}-discogs-effnet-1"


SOURCES: dict[str, str] = {
    EXTRACTOR: f"{ESSENTIA}/feature-extractors/discogs-effnet",
    **{head_model(head): f"{ESSENTIA}/classification-heads/{head}" for head in POSITIVE},
}
FILES: tuple[str, ...] = (*(f"{name}{suffix}" for name in SOURCES for suffix in SUFFIXES), *MIXING)
CHECKSUMS: dict[str, str] = {
    "discogs-effnet-bsdynamic-1.onnx": "a280825b334797cf677939db8cd5762c0392aedd0ca6415dbc1cd083f045e43c",
    "discogs-effnet-bsdynamic-1.json": "a2e85b2e7372d5f8e0f35bdd6aeae1139f101087d183d0b2fb60b0ea0f01a0ff",
    "voice_instrumental-discogs-effnet-1.onnx": "20155e4c439714b0c45c08644b73c8e12d9dccb173bd4ab9934bf1e5aee837ca",
    "voice_instrumental-discogs-effnet-1.json": "43ac2c3b055dfaed20f6232e0f10636c287f1c5a6e5bd02c5585860031964c8f",
    "mood_party-discogs-effnet-1.onnx": "c50ac2106ec2f209dd04ad48756582df0e3f3512235310d1a4a3fcc453745f04",
    "mood_party-discogs-effnet-1.json": "a7f15c6e05db7c3e9226646a87162ebb9cc00aea8bdbbc910aedafa7f4a8fdfb",
    "mood_aggressive-discogs-effnet-1.onnx": "de36550b5d1660791ad732ed6de6ebfdc3e65dcf50b928b2578ddf103dbfb400",
    "mood_aggressive-discogs-effnet-1.json": "81773e95d78db1b93283d73b2d06344d1ff79685b57d9428a40d47fdfcf537b8",
    "mood_relaxed-discogs-effnet-1.onnx": "8ba6515a1e5943a72b3b475e3a25fc7a2ff04142c3eaa6aa0716fca371efdfff",
    "mood_relaxed-discogs-effnet-1.json": "86c0fe1c2c6d49bf08537bc2d3a602204feaede011ed119c1fc6c36270f60e6a",
    "mood_happy-discogs-effnet-1.onnx": "0ca322819ef137b4b87e9866bffe7370a630e6f1165184ec106326cef6f81e06",
    "mood_happy-discogs-effnet-1.json": "ed4601bc396b23367d29cf45aa327366cdfdbd3e2baeb7a3f7893237f1ffd9e6",
    "mood_sad-discogs-effnet-1.onnx": "1a50d11c23181bdfdeabc7d6032a2dad829dfc19c3776d2ee57ef1724cb08805",
    "mood_sad-discogs-effnet-1.json": "7f2c00099ad8255af33e43ab77d1ac2c86a1dd9f46d3e5ea2a9a52246f5033d9",
    "danceability-discogs-effnet-1.onnx": "9ce9b8c44f1dd5df5ffc124e5d41d67acf254232c1b90c7e057e079ab7cead73",
    "danceability-discogs-effnet-1.json": "589e61dc05f0d7935be4b5fa7ab4341e5dc7cfecc6898f83503558564790cd75",
    BEATS: "8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331",
    VOCALS: "68854b0d7c2b3274723b5761f6fd9f5aec5f1bcd3f0de7c1669546fdb7871b7c",
}


def missing(models_dir: Path) -> list[str]:
    analysis = [name for name in SOURCES if not all((models_dir / f"{name}{suffix}").exists() for suffix in SUFFIXES)]
    return [*analysis, *(name for name in MIXING if not (models_dir / name).exists())]
