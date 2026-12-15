import sqlite3
from pathlib import Path

SCHEMA = """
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
);
CREATE INDEX IF NOT EXISTS tracks_release ON tracks (release_key);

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
);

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
);

CREATE TABLE IF NOT EXISTS mix_analysis (
    path TEXT PRIMARY KEY,
    mtime REAL NOT NULL,
    version INTEGER NOT NULL,
    data TEXT,
    error TEXT
);

CREATE TABLE IF NOT EXISTS device_ids (
    kind TEXT NOT NULL,
    key TEXT NOT NULL,
    id INTEGER NOT NULL,
    added REAL NOT NULL,
    PRIMARY KEY (kind, key),
    UNIQUE (kind, id)
);
"""


COUNTS = {
    "tracks": "SELECT count(*) FROM tracks",
    "releases": "SELECT count(*) FROM releases",
    "releases_with_styles": "SELECT count(*) FROM releases WHERE styles IS NOT NULL AND styles != '[]'",
    "analysed": "SELECT count(*) FROM analysis WHERE error IS NULL",
    "analysis_errors": "SELECT count(*) FROM analysis WHERE error IS NOT NULL",
}


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=120)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode = WAL")
    connection.executescript(SCHEMA)
    return connection


def counts(connection: sqlite3.Connection) -> dict[str, int]:
    return {name: connection.execute(query).fetchone()[0] for name, query in COUNTS.items()}
