import re
import unicodedata

from crate_sort.cluster import Track

BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
VERSION_WORDS = frozenset(
    {
        *("mix", "remix", "rmx", "dub", "edit", "version", "extended", "original", "vocal", "instrumental"),
        *("reprise", "rework", "vip", "club", "radio", "remaster", "remastered", "main"),
    }
)
VERSION_TOKEN = re.compile(r"v\d+|(?:19|20)\d\d")
BONUS_TRACK = ("bonus", "track")
DASHES = re.compile(r"\s+[-–—]\s+")
GENERIC = re.compile(r"(?:(?:untitled|intro|outro|interlude|track|song|side|[a-h])\s*)?\d*")
FEATURING = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s.*$", re.IGNORECASE)
CREDITS = re.compile(r"\s*[&,/+;]\s*|\s+(?:and|feat\.?|ft\.?|featuring|vs\.?|x|with|presents|pres\.)\s+", re.IGNORECASE)


def plain(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9\s]+", "", folded).split())


def artists(credit: str | None) -> frozenset[str]:
    return frozenset(filter(None, (plain(name) for name in CREDITS.split(credit or ""))))


def title_words(title: str) -> tuple[str, ...]:
    segments = [tuple(plain(FEATURING.sub("", segment)).split()) for segment in DASHES.split(BRACKETS.sub(" ", title))]
    kept = [segments[0], *(segment for segment in segments[1:] if unversioned(segment) == segment)]
    return tuple(word for segment in kept for word in segment) or tuple(plain(title).split())


def versioned(word: str) -> bool:
    return word in VERSION_WORDS or VERSION_TOKEN.fullmatch(word) is not None


def unversioned(words: tuple[str, ...]) -> tuple[str, ...]:
    if words[-2:] == BONUS_TRACK:
        return unversioned(words[:-2])
    if len(words) >= 2 and words[-1].isdigit() and versioned(words[-2]):
        return unversioned(words[:-2])
    if words and versioned(words[-1]):
        return unversioned(words[:-1])
    return words


def tune(track: Track) -> str:
    words = title_words(track.title or "")
    if not words:
        return track.path
    base = " ".join(unversioned(words))
    if GENERIC.fullmatch(base):
        return "|".join((base or " ".join(words), *sorted(artists(track.artist))))
    return base
