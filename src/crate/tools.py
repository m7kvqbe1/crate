import math
import re
import sqlite3
from collections.abc import Iterable
from typing import TYPE_CHECKING

from crate.mix import analysis
from crate.mix.model import KICK_BLOCK_BEATS, Grid

if TYPE_CHECKING:
    from crate.cluster import Track

FOLDER = "Tools"
VOCALS = "Acapellas & Vocals"
LOOPS = "Loops & Locked Grooves"
SKETCHES = "Intros, Skits & Sketches"
CRATES = (VOCALS, LOOPS, SKETCHES)
SHORT_SECONDS = 60
FILLER_SECONDS = 180
SURE_FILLER_SECONDS = 90
BEAT_SHARE = 0.5
SPOKEN_SHARE = 0.2
SPOKEN = frozenset(
    f"Non-Music---{style}" for style in ("Spoken Word", "Interview", "Monolog", "Dialogue", "Poetry", "Radioplay", "Comedy", "Audiobook")
)
TOOL_WORDS = re.compile(
    r"\b(?:a|b|acc|ac)?[\s\-]?c+a?p+[ae]l+as?\b|\bacc?ap+el+as?\b|scratchapella|\bvocals?\s+only\b|\(the vox\)|\bskits?\b|\binterview\b"
    r"|research hook|\(clip\)|\bsnippet\b|\blocked groove\b|\bdj\s*tools?\b",
    re.IGNORECASE,
)
FILLER_WORDS = re.compile(r"\b(?:intro|outro|interlude|reprise|prologue|epilogue|segue|excerpts?|loop)\b", re.IGNORECASE)
KIND_WORDS = (
    (re.compile(r"c+a?p+[ae]l+a|scratchapella|vocals?\s+only|\(the vox\)", re.IGNORECASE), VOCALS),
    (re.compile(r"\bloop\b|locked groove", re.IGNORECASE), LOOPS),
)


def kick_share(grid: Grid, duration: float) -> float:
    blocks = duration / (KICK_BLOCK_BEATS * grid.period)
    return min(len(grid.kicks) / blocks, 1.0) if blocks > 0 else 0.0


def beatless(connection: sqlite3.Connection, paths: Iterable[str]) -> frozenset[str]:
    wanted = list(dict.fromkeys(paths))
    stored = analysis.stored_grids(connection, wanted)
    kickless = {path for path, (grid, duration) in stored.items() if kick_share(grid, duration) < BEAT_SHARE}
    return analysis.beatless(connection, wanted) | kickless


def is_tool(track: "Track", flat: bool, spoken_styles: list[int]) -> bool:
    title, seconds = track.title or "", track.duration or math.inf
    return (
        TOOL_WORDS.search(title) is not None
        or (FILLER_WORDS.search(title) is not None and seconds < FILLER_SECONDS and (flat or seconds < SURE_FILLER_SECONDS))
        or seconds < SHORT_SECONDS
        or (flat and float(track.activations[spoken_styles].sum()) >= SPOKEN_SHARE)
    )


def kind(title: str | None) -> str:
    return next((name for words, name in KIND_WORDS if words.search(title or "")), SKETCHES)


def kinds(tracks: list["Track"], classes: list[str], beatless: frozenset[str]) -> dict[str, str]:
    spoken_styles = [index for index, name in enumerate(classes) if name in SPOKEN]
    return {track.path: kind(track.title) for track in tracks if is_tool(track, track.path in beatless, spoken_styles)}
