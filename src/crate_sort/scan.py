import sqlite3
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

import mutagen
from mutagen.id3 import ID3

from crate_sort import db, progress
from crate_sort.config import AUDIO_EXTENSIONS, Config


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
    year: int | None = None


@dataclass(frozen=True)
class SlskFile:
    complete: bool
    release: Release | None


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


def id3_values(tags: ID3) -> dict[str, list[str]]:
    return {name: [str(text) for text in tags[frame].text] for name, frame in ID3_FRAMES.items() if frame in tags}


def easy_values(tags: Mapping[str, object]) -> dict[str, list[str]]:
    return {
        name: [value for value in values if isinstance(value, str)]
        for name in ID3_FRAMES
        if isinstance(values := tags.get(name), list)
    }


def parse_year(value: str | None) -> int | None:
    digits = (value or "")[:4]
    return int(digits) if digits.isdigit() else None


def read_tags(path: Path) -> Tags:
    try:
        audio = mutagen.File(path, easy=True)
    except Exception:
        return Tags()
    if audio is None or audio.tags is None:
        return Tags()
    tags = id3_values(audio.tags) if isinstance(audio.tags, ID3) else easy_values(audio.tags)
    return Tags(
        artist=first(tags, "artist") or first(tags, "albumartist"),
        title=first(tags, "title"),
        album=first(tags, "album"),
        genre=first(tags, "genre"),
        label=first(tags, "organization"),
        year=parse_year(first(tags, "date")),
    )


def load_slsk(path: Path) -> dict[str, SlskFile]:
    if not path.exists():
        return {}
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    rows = connection.execute(
        """
        SELECT f.local_path, f.state, r.id, r.artist, r.title, r.label, r.catno, r.year
        FROM files f
        JOIN candidates c ON c.id = f.candidate_id
        JOIN releases r ON r.id = c.release_id
        ORDER BY f.state = 'complete'
        """
    ).fetchall()
    connection.close()
    return {
        row["local_path"]: SlskFile(
            complete=row["state"] == "complete",
            release=Release(
                key=f"slsk:{row['id']}",
                artist=row["artist"],
                title=row["title"],
                label=row["label"],
                catno=row["catno"],
                year=row["year"],
                source="slsk",
            ),
        )
        for row in rows
    }


def folder_release(path: Path, root: Path) -> Release:
    folder = path.relative_to(root).parts[0]
    artist, _, title = folder.partition(" - ")
    return Release(
        key=f"folder:{folder.lower()}",
        artist=artist.strip() if title else None,
        title=(title or folder).strip(),
        label=None,
        catno=None,
        year=None,
        source="folder",
    )


def from_filename(path: Path, tags: Tags) -> Tags:
    artist, _, title = path.stem.partition(" - ")
    return Tags(
        artist=tags.artist or (artist.strip() if title else None),
        title=tags.title or title.strip() or path.stem,
        album=tags.album,
        genre=tags.genre,
        label=tags.label,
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
        catno=None,
        year=tags.year,
        source="tags",
    )


def release_for(path: Path, root: Path, tags: Tags, slsk: dict[str, SlskFile]) -> Release:
    linked = slsk.get(str(path))
    if linked and linked.release:
        return linked.release
    if path.parent != root and root.name == "Soulseek":
        return folder_release(path, root)
    return tags_release(path, tags)


def audio_files(root: Path) -> Iterator[Path]:
    return (
        path
        for path in sorted(root.rglob("*"))
        if path.suffix.lower() in AUDIO_EXTENSIONS and path.is_file() and not path.name.startswith("._")
    )


def in_flight(path: Path, slsk: dict[str, SlskFile]) -> bool:
    linked = slsk.get(str(path))
    return linked is not None and not linked.complete


def scan(config: Config) -> dict[str, int]:
    connection = db.connect(config.database_path)
    report = progress.reporter()
    report(0.0, "finding tracks")
    slsk = load_slsk(config.slsk_db)
    mounted = [root for root in config.roots if root.exists()]
    seen = [
        (path, root)
        for root in mounted
        for path in audio_files(root)
        if not in_flight(path, slsk)
    ]
    for index, (path, root) in enumerate(seen, 1):
        tags = from_filename(path, read_tags(path))
        release = release_for(path, root, tags, slsk)
        stat = path.stat()
        connection.execute(
            """
            INSERT INTO releases (key, artist, title, label, catno, year, source)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (key) DO UPDATE SET
                artist = excluded.artist, title = excluded.title, label = excluded.label,
                catno = excluded.catno, year = excluded.year, source = excluded.source
            """,
            (release.key, release.artist, release.title, release.label, release.catno, release.year, release.source),
        )
        connection.execute(
            """
            INSERT INTO tracks (path, root, size, mtime, artist, title, album, genre, release_key)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (path) DO UPDATE SET
                root = excluded.root, size = excluded.size, mtime = excluded.mtime, artist = excluded.artist,
                title = excluded.title, album = excluded.album, genre = excluded.genre,
                release_key = excluded.release_key
            """,
            (
                str(path),
                str(root),
                stat.st_size,
                stat.st_mtime,
                tags.artist,
                tags.title,
                tags.album,
                tags.genre,
                release.key,
            ),
        )
        report(index / len(seen), f"scanning {index}/{len(seen)}")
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
