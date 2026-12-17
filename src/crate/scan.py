import re
import sqlite3
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from itertools import groupby
from operator import attrgetter
from pathlib import Path

import mutagen
from mutagen.id3 import ID3, TCON, TextFrame
from mutagen.mp4 import MP4Tags

from crate import db, progress
from crate.config import AUDIO_EXTENSIONS, Config


@dataclass(frozen=True)
class Release:
    key: str
    artist: str | None
    title: str | None
    label: str | None
    catno: str | None
    year: int | None
    source: str


@dataclass(frozen=True)
class Tags:
    artist: str | None = None
    title: str | None = None
    album: str | None = None
    genre: str | None = None
    label: str | None = None
    catno: str | None = None
    year: int | None = None


def first(tags: dict[str, list[str]], name: str) -> str | None:
    values = tags.get(name) or []
    return (values[0].strip() or None) if values else None


ID3_FRAMES = {
    "artist": "TPE1",
    "albumartist": "TPE2",
    "title": "TIT2",
    "album": "TALB",
    "genre": "TCON",
    "organization": "TPUB",
    "date": "TDRC",
}

MP4_ATOMS = {
    "artist": "\xa9ART",
    "albumartist": "aART",
    "title": "\xa9nam",
    "album": "\xa9alb",
    "genre": "\xa9gen",
    "date": "\xa9day",
}

MP4_FREEFORM = "----:com.apple.iTunes:"

CATALOGUE_NAMES = (
    "catalognumber",
    "catalogue_number",
    "catalog number",
    "catalog #",
    "catalogid",
    "catalog",
    "discogs_catalog",
    "discogs_catalog_number",
    "labelno",
)

BRACKETED = re.compile(r"\[([^\]]*)\]")
BRACKET_PARTS = re.compile(r"\s*\|\s*|\s+-\s+")
CATALOGUE_NUMBER = re.compile(
    r"(?=.*[a-z])(?=.*\d)(?!.*(?:flac|mp3|wav|aiff|vinyl|web|bit|kbps|khz))[a-z0-9][a-z0-9.\-]*(?: [a-z0-9.\-]+)?",
    re.IGNORECASE,
)


def id3_text(frame: TextFrame) -> list[str]:
    return [str(text) for text in (frame.genres if isinstance(frame, TCON) else frame.text)]


def id3_values(tags: ID3) -> dict[str, list[str]]:
    custom = {name: id3_text(frame) for frame in reversed(tags.getall("TXXX")) if (name := frame.desc.lower()) in CATALOGUE_NAMES}
    return {**custom, **{name: id3_text(tags[frame]) for name, frame in ID3_FRAMES.items() if frame in tags}}


def mp4_values(tags: MP4Tags) -> dict[str, list[str]]:
    custom = {
        name: [bytes(value).decode("utf-8", "replace") for value in values]
        for key, values in tags.items()
        if key.startswith(MP4_FREEFORM) and (name := key.removeprefix(MP4_FREEFORM).lower()) in CATALOGUE_NAMES
    }
    return {**custom, **{name: [str(value) for value in tags[atom]] for name, atom in MP4_ATOMS.items() if atom in tags}}


def plain_values(tags: Mapping[str, object]) -> dict[str, list[str]]:
    return {
        name: [value for value in values if isinstance(value, str)]
        for name in (*ID3_FRAMES, *CATALOGUE_NAMES)
        if isinstance(values := tags.get(name), list)
    }


def tag_values(tags: ID3 | MP4Tags | Mapping[str, object]) -> dict[str, list[str]]:
    if isinstance(tags, ID3):
        return id3_values(tags)
    if isinstance(tags, MP4Tags):
        return mp4_values(tags)
    return plain_values(tags)


def bracketed_catno(text: str | None) -> str | None:
    candidates = (BRACKET_PARTS.split(inside.strip())[0].strip() for inside in BRACKETED.findall(text or ""))
    return next((candidate for candidate in candidates if CATALOGUE_NUMBER.fullmatch(candidate)), None)


def parse_year(value: str | None) -> int | None:
    digits = (value or "")[:4]
    return int(digits) if digits.isdigit() else None


def read_tags(path: Path) -> Tags:
    try:
        audio = mutagen.File(path)
    except Exception:
        return Tags()
    if audio is None or audio.tags is None:
        return Tags()
    tags = tag_values(audio.tags)
    return Tags(
        artist=first(tags, "artist") or first(tags, "albumartist"),
        title=first(tags, "title"),
        album=first(tags, "album"),
        genre=first(tags, "genre"),
        label=first(tags, "organization"),
        catno=next(filter(None, (first(tags, name) for name in CATALOGUE_NAMES)), None),
        year=parse_year(first(tags, "date")),
    )


def from_filename(path: Path, tags: Tags) -> Tags:
    artist, _, title = path.stem.partition(" - ")
    return Tags(
        artist=tags.artist or (artist.strip() if title else None),
        title=tags.title or title.strip() or path.stem,
        album=tags.album,
        genre=tags.genre,
        label=tags.label,
        catno=tags.catno,
        year=tags.year,
    )


def tags_release(path: Path, tags: Tags) -> Release:
    artist = tags.artist or ""
    title = tags.album or tags.title or path.stem
    return Release(
        key=f"tags:{artist.lower()}|{title.lower()}",
        artist=artist,
        title=title,
        label=tags.label,
        catno=tags.catno or bracketed_catno(tags.album),
        year=tags.year,
        source="tags",
    )


def audio_files(root: Path) -> Iterator[Path]:
    return (
        path
        for path in sorted(root.rglob("*"))
        if path.suffix.lower() in AUDIO_EXTENSIONS and path.is_file() and not path.name.startswith("._")
    )


def settled_releases(connection: sqlite3.Connection) -> dict[str, str]:
    rows = connection.execute(
        "SELECT t.path, t.release_key FROM tracks t JOIN releases r ON r.key = t.release_key WHERE r.source != 'tags'"
    )
    return {row["path"]: row["release_key"] for row in rows}


def known[T](values: Iterable[T | None]) -> T | None:
    return next((value for value in values if value), None)


def combine(group: list[Release]) -> Release:
    return replace(
        group[0],
        label=known(release.label for release in group),
        catno=known(release.catno for release in group),
        year=known(release.year for release in group),
    )


def merge(releases: Iterable[Release]) -> list[Release]:
    by_key = attrgetter("key")
    return [combine(list(group)) for _, group in groupby(sorted(releases, key=by_key), key=by_key)]


def save_releases(connection: sqlite3.Connection, releases: Iterable[Release]) -> None:
    connection.executemany(
        """
        INSERT INTO releases (key, artist, title, label, catno, year, source)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (key) DO UPDATE SET
            artist = excluded.artist, title = excluded.title, label = excluded.label,
            catno = excluded.catno, year = excluded.year, source = excluded.source
        """,
        [
            (release.key, release.artist, release.title, release.label, release.catno, release.year, release.source)
            for release in releases
        ],
    )


def read_all(seen: list[tuple[Path, Path]], report: progress.Report) -> Iterator[tuple[Path, Path, Tags]]:
    for index, (path, root) in enumerate(seen, 1):
        yield path, root, from_filename(path, read_tags(path))
        report(index / len(seen), f"scanning {index}/{len(seen)}")


def scan(config: Config) -> dict[str, int]:
    connection = db.connect(config.database_path)
    report = progress.reporter()
    report(0.0, "finding tracks")
    mounted = [root for root in config.roots if root.exists()]
    seen = [(path, root) for root in mounted for path in audio_files(root)]
    settled = settled_releases(connection)
    scanned = list(read_all(seen, report))
    worked_out = {str(path): tags_release(path, tags) for path, _, tags in scanned if str(path) not in settled}
    save_releases(connection, merge(worked_out.values()))
    release_keys = {**{path: release.key for path, release in worked_out.items()}, **settled}
    connection.executemany(
        """
        INSERT INTO tracks (path, root, size, mtime, artist, title, album, genre, release_key)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (path) DO UPDATE SET
            root = excluded.root, size = excluded.size, mtime = excluded.mtime, artist = excluded.artist,
            title = excluded.title, album = excluded.album, genre = excluded.genre,
            release_key = excluded.release_key
        """,
        [
            (
                str(path),
                str(root),
                (stat := path.stat()).st_size,
                stat.st_mtime,
                tags.artist,
                tags.title,
                tags.album,
                tags.genre,
                release_keys[str(path)],
            )
            for path, root, tags in scanned
        ],
    )
    present = {str(path) for path, _ in seen}
    unplugged = {str(root) for root in config.roots if root not in mounted}
    known = connection.execute("SELECT path, root FROM tracks").fetchall()
    stale = [row["path"] for row in known if row["path"] not in present and row["root"] not in unplugged]
    missing = sum(row["root"] in unplugged for row in known)
    connection.executemany("DELETE FROM tracks WHERE path = ?", [(path,) for path in stale])
    connection.executemany("DELETE FROM analysis WHERE path = ?", [(path,) for path in stale])
    connection.commit()
    sources = dict(
        connection.execute(
            "SELECT r.source, count(*) FROM tracks t JOIN releases r ON r.key = t.release_key GROUP BY r.source"
        ).fetchall()
    )
    return {"tracks": len(seen), "removed": len(stale), "missing": missing, **sources}
