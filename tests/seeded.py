import json
from contextlib import closing
from pathlib import Path

import numpy as np

from crate_sort import db, models
from crate_sort.config import Config

STYLES = ["Electronic---House", "Electronic---Techno"]
COUNTS = {"tracks": 4, "releases": 3, "releases_with_styles": 1, "analysed": 2, "analysis_errors": 1}


def database(path: Path) -> None:
    connection = db.connect(path)
    connection.executemany(
        "INSERT INTO releases (key, artist, title, source, styles) VALUES (?, ?, ?, 'tags', ?)",
        [
            ("tags:anton zap|pepper exchange ep", "Anton Zap", "Pepper Exchange EP", '["Deep House"]'),
            ("tags:christopher ledger|lost with k", "Christopher Ledger", "Lost with K", "[]"),
            ("tags:zed|loose", "Zed", "Loose", None),
        ],
    )
    connection.executemany(
        "INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/music', 1, 0, ?)",
        [
            ("/music/a.flac", "tags:anton zap|pepper exchange ep"),
            ("/music/b.flac", "tags:anton zap|pepper exchange ep"),
            ("/music/c.mp3", "tags:christopher ledger|lost with k"),
            ("/music/d.wav", "tags:zed|loose"),
        ],
    )
    connection.executemany(
        "INSERT INTO analysis (path, mtime, error) VALUES (?, 0, ?)",
        [("/music/a.flac", None), ("/music/b.flac", None), ("/music/d.wav", "shorter than 10 seconds")],
    )
    connection.commit()


def style_model(config: Config) -> None:
    config.models_dir.mkdir(parents=True, exist_ok=True)
    (config.models_dir / f"{models.EXTRACTOR}.json").write_text(json.dumps({"classes": STYLES}))


def analysed(config: Config, numbers: range) -> None:
    with closing(db.connect(config.database_path)) as connection:
        for number in numbers:
            path = f"/music/{number}.flac"
            sound = np.random.default_rng(number).random(8).astype(np.float16).tobytes()
            heard = np.eye(len(STYLES), dtype=np.float16)[number % len(STYLES)].tobytes()
            connection.execute("INSERT INTO releases (key, artist, source) VALUES (?, 'Artist', 'tags')", (path,))
            connection.execute("INSERT INTO tracks (path, root, size, mtime, title, release_key) VALUES (?, '/music', 1, 1, ?, ?)", (path, f"Tune {number}", path))
            connection.execute(
                "INSERT INTO analysis (path, mtime, duration, bpm, key, scale, rms_db, danceability, onset_rate, activations, embedding)"
                " VALUES (?, 1, 300, 124, 'A', 'minor', -9, 0.9, 4, ?, ?)",
                (path, heard, sound),
            )
        connection.commit()
