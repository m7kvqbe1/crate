import json
from pathlib import Path

import pytest

from crate_sort import db, discogs
from crate_sort.config import Config
from crate_sort.discogs import SearchResult

DEEP = SearchResult(id=1, title="Anton Zap - Pepper Exchange EP", catno="ES-001", genre=["Electronic"], style=["Deep House"])
WRONG = SearchResult(id=2, title="Somebody Else - Different Record", catno="XYZ 9", genre=["Rock"], style=["Punk"])


@pytest.fixture
def config(tmp_path: Path) -> Config:
    connection = db.connect(tmp_path / "state.db")
    connection.executemany(
        "INSERT INTO releases (key, artist, title, label, catno, source) VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("slsk:1", "Anton Zap", "Pepper Exchange EP", "Ethereal Sound", "ES 001", "slsk"),
            ("tags:a|b", "Christopher Ledger", "Lost with K", None, None, "tags"),
        ],
    )
    connection.executemany(
        "INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/', 0, 0, ?)",
        [("/a.flac", "slsk:1"), ("/b.mp3", "tags:a|b")],
    )
    connection.commit()
    return Config(home=tmp_path, roots=())


def fake_search(responses: dict[str, list[SearchResult]], calls: list[dict[str, str]]) -> discogs.Search:
    def search(params: dict[str, str]) -> list[SearchResult]:
        calls.append(params)
        return responses.get(json.dumps(params, sort_keys=True), [])

    return search


def release(config: Config, key: str) -> dict[str, object]:
    row = db.connect(config.database_path).execute("SELECT * FROM releases WHERE key = ?", (key,)).fetchone()
    return dict(row)


def test_matches_by_catalogue_number_first(config: Config) -> None:
    calls: list[dict[str, str]] = []
    search = fake_search({json.dumps({"artist": "Anton Zap", "catno": "ES 001"}, sort_keys=True): [WRONG, DEEP]}, calls)
    discogs.lookup(config, search=search)
    stored = release(config, "slsk:1")
    assert (stored["discogs_id"], json.loads(str(stored["styles"])), stored["lookup"]) == (1, ["Deep House"], "catno+artist")


def test_rejects_results_that_do_not_resemble_the_release(config: Config) -> None:
    calls: list[dict[str, str]] = []

    def always_wrong(params: dict[str, str]) -> list[SearchResult]:
        calls.append(params)
        return [WRONG]

    discogs.lookup(config, search=always_wrong)
    assert release(config, "tags:a|b")["lookup"] == "none"
    assert [list(params) for params in calls[-3:]] == [["artist", "release_title"], ["artist", "track"], ["q"]]


def test_only_retries_unmatched_releases_when_asked(config: Config) -> None:
    calls: list[dict[str, str]] = []
    search = fake_search({}, calls)
    discogs.lookup(config, search=search)
    assert discogs.lookup(config, search=search)["looked up"] == 0
    assert discogs.lookup(config, retry_missing=True, search=search)["looked up"] == 2
