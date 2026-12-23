import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest
import seeded

from crate import db


def add_rating(connection: sqlite3.Connection) -> None:
    connection.execute("ALTER TABLE tracks ADD COLUMN rating INTEGER")


def rate_everything(connection: sqlite3.Connection) -> None:
    connection.execute("UPDATE tracks SET rating = 3")


def columns(connection: sqlite3.Connection) -> list[str]:
    return [row[1] for row in connection.execute("PRAGMA table_info(tracks)")]


def backups(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.glob("state.db.bak-*"))


def made_before_versions(path: Path, tables: tuple[str, ...] = db.SCHEMA) -> None:
    with closing(sqlite3.connect(path)) as connection:
        for statement in tables:
            connection.execute(statement)
        connection.execute("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES ('/music/a.flac', '/music', 1, 0, 'a')")
        connection.commit()


def test_counts_what_has_been_scanned_looked_up_and_analysed(tmp_path: Path) -> None:
    seeded.database(tmp_path / "state.db")
    assert db.counts(db.connect(tmp_path / "state.db")) == seeded.COUNTS


def test_counts_nothing_in_a_new_database(tmp_path: Path) -> None:
    assert db.counts(db.connect(tmp_path / "state.db")) == dict.fromkeys(seeded.COUNTS, 0)


@pytest.mark.parametrize(("upgrades", "latest"), [((), 1), ((add_rating, rate_everything), 3)], ids=["today", "with upgrades"])
def test_makes_a_new_database_at_the_latest_version(tmp_path: Path, upgrades: tuple[db.Upgrade, ...], latest: int) -> None:
    with closing(db.connect(tmp_path / "state.db", upgrades)) as connection:
        assert db.version(connection) == latest
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert backups(tmp_path) == []


def test_stamps_a_database_made_before_versions_without_changing_or_backing_it_up(tmp_path: Path) -> None:
    made_before_versions(tmp_path / "state.db")
    with closing(db.connect(tmp_path / "state.db", ())) as connection:
        assert db.version(connection) == 1
        assert [row["path"] for row in connection.execute("SELECT path FROM tracks")] == ["/music/a.flac"]
    assert backups(tmp_path) == []


def test_adds_tables_an_older_crate_made_before_versions_was_missing(tmp_path: Path) -> None:
    made_before_versions(tmp_path / "state.db", db.SCHEMA[:-1])
    with closing(db.connect(tmp_path / "state.db", ())) as connection:
        assert db.version(connection) == 1
        assert connection.execute("SELECT count(*) FROM device_ids").fetchone()[0] == 0


@pytest.mark.parametrize(("stamped", "copied_version"), [(True, 1), (False, 0)], ids=["stamped", "made before versions"])
def test_backs_up_then_runs_each_upgrade_in_order(tmp_path: Path, stamped: bool, copied_version: int) -> None:
    made_before_versions(tmp_path / "state.db")
    if stamped:
        db.connect(tmp_path / "state.db", ()).close()
    seen: list[list[str]] = []

    def look(connection: sqlite3.Connection) -> None:
        seen.append(backups(tmp_path))

    with closing(db.connect(tmp_path / "state.db", (look, add_rating, rate_everything))) as connection:
        assert db.version(connection) == 4
        assert [tuple(row) for row in connection.execute("SELECT path, rating FROM tracks")] == [("/music/a.flac", 3)]
    assert seen == [["state.db.bak-v1"]]
    with closing(sqlite3.connect(tmp_path / "state.db.bak-v1")) as backup:
        assert db.version(backup) == copied_version
        assert "rating" not in columns(backup)
        assert backup.execute("SELECT path FROM tracks").fetchall() == [("/music/a.flac",)]


def test_only_runs_the_upgrades_a_database_has_not_had(tmp_path: Path) -> None:
    db.connect(tmp_path / "state.db", (add_rating,)).close()
    ran: list[str] = []

    def later(connection: sqlite3.Connection) -> None:
        ran.append("later")

    with closing(db.connect(tmp_path / "state.db", (add_rating, later))) as connection:
        assert db.version(connection) == 3
    assert ran == ["later"]
    assert backups(tmp_path) == ["state.db.bak-v2"]


def test_leaves_the_database_as_it_was_when_an_upgrade_fails(tmp_path: Path) -> None:
    made_before_versions(tmp_path / "state.db")
    db.connect(tmp_path / "state.db", ()).close()

    def fail(connection: sqlite3.Connection) -> None:
        raise sqlite3.OperationalError("disk I/O error")

    with pytest.raises(sqlite3.OperationalError):
        db.connect(tmp_path / "state.db", (add_rating, fail))
    with closing(sqlite3.connect(tmp_path / "state.db")) as connection:
        assert db.version(connection) == 1
        assert "rating" not in columns(connection)


def test_fails_an_upgrade_that_commits_partway_through(tmp_path: Path) -> None:
    db.connect(tmp_path / "state.db", ()).close()

    def commit_early(connection: sqlite3.Connection) -> None:
        connection.executescript("ALTER TABLE tracks ADD COLUMN rating INTEGER")

    with pytest.raises(RuntimeError, match="commit_early committed partway through an upgrade"):
        db.connect(tmp_path / "state.db", (commit_early, rate_everything))
    with closing(sqlite3.connect(tmp_path / "state.db")) as connection:
        assert db.version(connection) == 1


def test_refuses_a_database_from_a_newer_crate(tmp_path: Path) -> None:
    db.connect(tmp_path / "state.db", (add_rating,)).close()
    with pytest.raises(db.NewerLibrary, match="This library was made by a newer Crate. Update Crate to open it."):
        db.connect(tmp_path / "state.db", ())
    with closing(sqlite3.connect(tmp_path / "state.db")) as connection:
        assert db.version(connection) == 2
        assert "rating" in columns(connection)
    assert backups(tmp_path) == []


def test_refuses_a_database_from_a_newer_crate_without_waiting_for_a_writer(tmp_path: Path) -> None:
    db.connect(tmp_path / "state.db", (add_rating,)).close()
    with closing(sqlite3.connect(tmp_path / "state.db")) as writer, ThreadPoolExecutor(max_workers=1) as pool:
        writer.execute("BEGIN IMMEDIATE")
        refusal = pool.submit(db.connect, tmp_path / "state.db", ())
        try:
            with pytest.raises(db.NewerLibrary):
                refusal.result(timeout=5)
        finally:
            writer.rollback()


def test_upgrades_once_when_several_connections_open_at_the_same_time(tmp_path: Path) -> None:
    made_before_versions(tmp_path / "state.db")
    db.connect(tmp_path / "state.db", ()).close()

    def open_upgraded(_: int) -> int:
        with closing(db.connect(tmp_path / "state.db", (add_rating,))) as connection:
            return db.version(connection)

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(open_upgraded, range(8))) == [2] * 8
    assert backups(tmp_path) == ["state.db.bak-v1"]


def test_lets_a_lookup_and_an_analysis_write_at_the_same_time(tmp_path: Path) -> None:
    with closing(db.connect(tmp_path / "state.db")) as connection:
        connection.executemany("INSERT INTO releases (key, source) VALUES (?, 'tags')", [(f"r{index}",) for index in range(200)])
        connection.commit()

    def look_up() -> None:
        with closing(db.connect(tmp_path / "state.db")) as connection:
            for index in range(200):
                connection.execute("UPDATE releases SET styles = '[\"Deep House\"]' WHERE key = ?", (f"r{index}",))
                connection.commit()

    def analyse() -> None:
        with closing(db.connect(tmp_path / "state.db")) as connection:
            for index in range(200):
                connection.execute("INSERT INTO analysis (path, mtime, bpm) VALUES (?, 0, 124)", (f"/music/{index}.flac",))
                connection.commit()

    with ThreadPoolExecutor(max_workers=2) as pool:
        for running in [pool.submit(look_up), pool.submit(analyse)]:
            running.result()
    with closing(db.connect(tmp_path / "state.db")) as connection:
        assert connection.execute("SELECT count(*) FROM releases WHERE styles IS NOT NULL").fetchone()[0] == 200
        assert connection.execute("SELECT count(*) FROM analysis").fetchone()[0] == 200


def test_upgrading_retries_tracks_once_refused_as_too_short(tmp_path: Path) -> None:
    db.connect(tmp_path / "state.db", ()).close()
    with closing(sqlite3.connect(tmp_path / "state.db")) as connection:
        connection.executemany(
            "INSERT INTO mix_analysis (path, mtime, version, data, error) VALUES (?, 1, 7, ?, ?)",
            [
                ("/music/interlude.flac", None, "ValueError: only 12 bars, need 32"),
                ("/music/ambient.flac", None, "ValueError: no beat grid found"),
                ("/music/house.flac", "{}", None),
            ],
        )
        connection.commit()
    with closing(db.connect(tmp_path / "state.db")) as connection:
        assert sorted(row["path"] for row in connection.execute("SELECT path FROM mix_analysis")) == ["/music/ambient.flac", "/music/house.flac"]


def test_upgrading_retries_tracks_whose_grid_was_unsteady(tmp_path: Path) -> None:
    db.connect(tmp_path / "state.db", db.UPGRADES[:1]).close()
    with closing(sqlite3.connect(tmp_path / "state.db")) as connection:
        connection.executemany(
            "INSERT INTO mix_analysis (path, mtime, version, data, error) VALUES (?, 1, 7, ?, ?)",
            [
                ("/music/live.flac", '{"grid": {"steady": false}}', None),
                ("/music/house.flac", '{"grid": {"steady": true}}', None),
                ("/music/ambient.flac", None, "ValueError: no beat grid found"),
            ],
        )
        connection.commit()
    with closing(db.connect(tmp_path / "state.db")) as connection:
        assert sorted(row["path"] for row in connection.execute("SELECT path FROM mix_analysis")) == ["/music/ambient.flac", "/music/house.flac"]


def test_upgrading_adds_a_place_for_grid_fixes(tmp_path: Path) -> None:
    db.connect(tmp_path / "state.db", db.UPGRADES[:2]).close()
    with closing(db.connect(tmp_path / "state.db")) as connection:
        assert connection.execute("SELECT count(*) FROM grid_fixes").fetchone()[0] == 0
