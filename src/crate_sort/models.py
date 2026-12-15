ESSENTIA = "https://essentia.upf.edu/models"
EXTRACTOR = "discogs-effnet-bsdynamic-1"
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
FILES: tuple[str, ...] = tuple(f"{name}{suffix}" for name in SOURCES for suffix in SUFFIXES)
