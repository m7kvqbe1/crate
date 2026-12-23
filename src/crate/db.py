import sqlite3
from collections.abc import Callable, Sequence
from contextlib import closing
from pathlib import Path

Upgrade = Callable[[sqlite3.Connection], None]

NEWER = "This library was made by a newer Crate. Update Crate to open it."

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS tracks (
        path TEXT PRIMARY KEY,
        root TEXT NOT NULL,
        size INTEGER NOT NULL,
        mtime REAL NOT NULL,
        artist TEXT,
        title TEXT,
        album TEXT,
        genre TEXT,
        release_key TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS tracks_release ON tracks (release_key)",
    """
    CREATE TABLE IF NOT EXISTS releases (
        key TEXT PRIMARY KEY,
        artist TEXT,
        title TEXT,
        label TEXT,
        catno TEXT,
        year INTEGER,
        source TEXT NOT NULL,
        discogs_id INTEGER,
        genres TEXT,
        styles TEXT,
        lookup TEXT,
        looked_up_at REAL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS analysis (
        path TEXT PRIMARY KEY,
        mtime REAL NOT NULL,
        duration REAL,
        bpm REAL,
        key TEXT,
        scale TEXT,
        key_strength REAL,
        rms_db REAL,
        danceability REAL,
        onset_rate REAL,
        activations BLOB,
        embedding BLOB,
        error TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS mix_analysis (
        path TEXT PRIMARY KEY,
        mtime REAL NOT NULL,
        version INTEGER NOT NULL,
        data TEXT,
        error TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS device_ids (
        kind TEXT NOT NULL,
        key TEXT NOT NULL,
        id INTEGER NOT NULL,
        added REAL NOT NULL,
        PRIMARY KEY (kind, key),
        UNIQUE (kind, id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS grid_fixes (
        path TEXT PRIMARY KEY,
        shift INTEGER NOT NULL,
        nudge REAL NOT NULL,
        tempo REAL NOT NULL,
        deck INTEGER,
        changed REAL NOT NULL
    )
    """,
)


COUNTS = {
    "tracks": "SELECT count(*) FROM tracks",
    "releases": "SELECT count(*) FROM releases",
    "releases_with_styles": "SELECT count(*) FROM releases WHERE styles IS NOT NULL AND styles != '[]'",
    "analysed": "SELECT count(*) FROM analysis WHERE error IS NULL",
    "analysis_errors": "SELECT count(*) FROM analysis WHERE error IS NOT NULL",
}


def retry_short_tracks(connection: sqlite3.Connection) -> None:
    connection.execute("DELETE FROM mix_analysis WHERE data IS NULL AND error LIKE 'ValueError: only % bars, need 32'")


def retry_unsteady_tracks(connection: sqlite3.Connection) -> None:
    connection.execute("DELETE FROM mix_analysis WHERE data IS NOT NULL AND json_extract(data, '$.grid.steady') = 0")


def add_grid_fixes(connection: sqlite3.Connection) -> None:
    connection.execute(SCHEMA[-1])


UPGRADES: tuple[Upgrade, ...] = (retry_short_tracks, retry_unsteady_tracks, add_grid_fixes)


class NewerLibrary(Exception):
    pass


def version(connection: sqlite3.Connection) -> int:
    return connection.execute("PRAGMA user_version").fetchone()[0]


def has_tables(connection: sqlite3.Connection) -> bool:
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table'").fetchone() is not None


def back_up(path: Path, old: int) -> None:
    with closing(sqlite3.connect(path)) as source, closing(sqlite3.connect(path.with_name(f"{path.name}.bak-v{old}"))) as copy:
        source.backup(copy)


def bring_up_to_date(connection: sqlite3.Connection, path: Path, upgrades: Sequence[Upgrade]) -> None:
    latest = len(upgrades) + 1
    connection.execute("BEGIN IMMEDIATE")
    try:
        found = version(connection)
        old = found or int(has_tables(connection))
        if old > latest:
            raise NewerLibrary(NEWER)
        if 0 < old < latest:
            back_up(path, old)
        if found == 0:
            for statement in SCHEMA:
                connection.execute(statement)
        for upgrade in upgrades[max(old, 1) - 1 :]:
            upgrade(connection)
            if not connection.in_transaction:
                raise RuntimeError(f"{upgrade.__name__} committed partway through an upgrade")
        connection.execute(f"PRAGMA user_version = {latest}")
        connection.commit()
    except BaseException:
        connection.rollback()
        raise


def connect(path: Path, upgrades: Sequence[Upgrade] = UPGRADES) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=120)
    connection.row_factory = sqlite3.Row
    try:
        latest = len(upgrades) + 1
        found = version(connection)
        if found > latest:
            raise NewerLibrary(NEWER)
        if found != latest:
            bring_up_to_date(connection, path, upgrades)
        connection.execute("PRAGMA journal_mode = WAL")
    except BaseException:
        connection.close()
        raise
    return connection


def counts(connection: sqlite3.Connection) -> dict[str, int]:
    return {name: connection.execute(query).fetchone()[0] for name, query in COUNTS.items()}
