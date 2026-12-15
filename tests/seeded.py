from pathlib import Path

from crate_sort import db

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
