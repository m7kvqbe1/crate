import difflib
import http.client
import json
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypedDict

from crate import db, progress
from crate.config import Config
from crate.files import staged

API = "https://api.discogs.com"
MIN_SIMILARITY = 0.6
USER_AGENT = "CrateDig/0.1"
CHECK_SECONDS = 10
WINDOW = 60
CRUISING = 15

Verdict = Literal["accepted", "rejected", "unchecked"]
VERDICTS: dict[int, Verdict] = {200: "accepted", 401: "rejected", 403: "rejected"}
Reason = Literal["unreachable", "refused"]
ATTEMPTS = 5
REFUSED = (401, 403)
BUSY = 429
NOT_ANSWERING = "Discogs isn't answering, so trying again in {} s"
SLOW_DOWN = "Discogs asked Crate Dig to slow down, so waiting {} s"


class Unavailable(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason: Reason = reason


class SearchResult(TypedDict, total=False):
    id: int
    title: str
    catno: str
    genre: list[str]
    style: list[str]


class Credit(TypedDict, total=False):
    name: str
    anv: str
    join: str


class Track(TypedDict, total=False):
    position: str
    type_: str
    title: str
    duration: str
    artists: list[Credit]


class Label(TypedDict, total=False):
    name: str
    catno: str


class Release(TypedDict, total=False):
    id: int
    title: str
    year: int
    released: str
    artists: list[Credit]
    labels: list[Label]
    genres: list[str]
    styles: list[str]
    tracklist: list[Track]


@dataclass(frozen=True)
class Match:
    discogs_id: int
    genres: list[str]
    styles: list[str]
    method: str


Search = Callable[[dict[str, str]], list[SearchResult]]
Fetch = Callable[[int], Release]


def normalise(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def similarity(left: str, right: str) -> float:
    return difflib.SequenceMatcher(None, normalise(left), normalise(right)).ratio()


def queries(release: sqlite3.Row) -> list[tuple[str, dict[str, str]]]:
    artist, title, label, catno = release["artist"], release["title"], release["label"], release["catno"]
    candidates = [
        ("catno+artist", {"catno": catno, "artist": artist}),
        ("catno+label", {"catno": catno, "label": label}),
        ("artist+release", {"artist": artist, "release_title": title}),
        ("artist+track", {"artist": artist, "track": title}),
        ("query", {"q": f"{artist or ''} {title or ''}".strip()}),
    ]
    return [(method, params) for method, params in candidates if all(params.values())]


def score(result: SearchResult, release: sqlite3.Row) -> float:
    if release["catno"] and normalise(result.get("catno")) == normalise(release["catno"]):
        return 1.0
    expected = f"{release['artist'] or ''} - {release['title'] or ''}"
    return similarity(result.get("title", ""), expected)


def best_match(results: list[SearchResult], release: sqlite3.Row, method: str) -> Match | None:
    ranked = sorted(results, key=lambda result: score(result, release), reverse=True)
    if not ranked or score(ranked[0], release) < MIN_SIMILARITY:
        return None
    top = ranked[0]
    return Match(top["id"], top.get("genre", []), top.get("style", []), method)


def find(release: sqlite3.Row, search: Search) -> Match | None:
    return next(
        (
            match
            for method, params in queries(release)
            if (match := best_match(search(params), release, method)) is not None
        ),
        None,
    )


def spacing(limit: int, remaining: int) -> float:
    return WINDOW * CRUISING / (max(limit, 1) * max(remaining, 1))


def paced(url: str, headers: dict[str, str]) -> dict[str, object]:
    started = time.monotonic()
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        body = json.load(response)
        limit = int(response.headers.get("X-Discogs-Ratelimit", "60"))
        remaining = int(response.headers.get("X-Discogs-Ratelimit-Remaining", str(limit)))
    wait = spacing(limit, remaining) - (time.monotonic() - started)
    if wait > 0:
        time.sleep(wait)
    return body


def fetch(url: str, headers: dict[str, str]) -> list[SearchResult]:
    return paced(url, headers).get("results", [])


def pause(attempt: int, seconds: int, reason: str) -> None:
    if attempt < ATTEMPTS - 1:
        wait = seconds * (attempt + 1)
        print(reason.format(wait), flush=True)
        time.sleep(wait)


def http_search(token: str) -> Search:
    headers = {"Authorization": f"Discogs token={token}", "User-Agent": USER_AGENT}

    def search(params: dict[str, str]) -> list[SearchResult]:
        url = f"{API}/database/search?" + urllib.parse.urlencode({**params, "type": "release", "per_page": 10})
        for attempt in range(ATTEMPTS):
            try:
                return fetch(url, headers)
            except urllib.error.HTTPError as error:
                if error.code in REFUSED:
                    raise Unavailable("refused") from error
                if error.code != BUSY and error.code < 500:
                    raise
                pause(attempt, *((15, SLOW_DOWN) if error.code == BUSY else (5, NOT_ANSWERING)))
            except (OSError, http.client.HTTPException, ValueError):
                pause(attempt, 5, NOT_ANSWERING)
        raise Unavailable("unreachable")

    return search


def http_release(token: str) -> Fetch:
    headers = {"Authorization": f"Discogs token={token}", "User-Agent": USER_AGENT}

    def release(discogs_id: int) -> Release:
        for attempt in range(ATTEMPTS):
            try:
                return paced(f"{API}/releases/{discogs_id}", headers)
            except urllib.error.HTTPError as error:
                if error.code in REFUSED:
                    raise Unavailable("refused") from error
                if error.code != BUSY and error.code < 500:
                    raise
                pause(attempt, *((15, SLOW_DOWN) if error.code == BUSY else (5, NOT_ANSWERING)))
            except (OSError, http.client.HTTPException, ValueError):
                pause(attempt, 5, NOT_ANSWERING)
        raise Unavailable("unreachable")

    return release


def token_release(path: Path) -> Fetch | None:
    token = saved_token(path)
    return http_release(token) if token else None


def token_search(path: Path) -> Search | None:
    token = saved_token(path)
    return http_search(token) if token else None


def saved_token(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip() or None
    except (OSError, ValueError):
        return None


def save_token(path: Path, token: str) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with staged(path, ".token") as temp:
        temp.write_text(f"{token}\n", encoding="utf-8")


def check_token(token: str) -> Verdict:
    request = urllib.request.Request(f"{API}/oauth/identity", headers={"Authorization": f"Discogs token={token}", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=CHECK_SECONDS) as response:
            return VERDICTS.get(response.status, "unchecked")
    except urllib.error.HTTPError as error:
        return VERDICTS.get(error.code, "unchecked")
    except (OSError, http.client.HTTPException):
        return "unchecked"


def lookup(config: Config, retry_missing: bool = False, search: Search | None = None) -> dict[str, int]:
    connection = db.connect(config.database_path)
    pending = connection.execute(
        """
        SELECT * FROM releases r
        WHERE EXISTS (SELECT 1 FROM tracks t WHERE t.release_key = r.key)
          AND (looked_up_at IS NULL OR (? AND discogs_id IS NULL))
        ORDER BY key
        """,
        (retry_missing,),
    ).fetchall()
    searcher = search or token_search(config.discogs_token)
    if searcher is None:
        return {"looked up": 0, "matched": 0, "skipped": len(pending)}
    results = list(outcomes(connection, pending, searcher, progress.reporter()))
    stored = [result for result in results if isinstance(result, bool)]
    stopped = {result.reason: len(pending) - len(stored) for result in results if isinstance(result, Unavailable)}
    return {"looked up": len(stored), "matched": sum(stored), **stopped}


def outcomes(
    connection: sqlite3.Connection, pending: list[sqlite3.Row], searcher: Search, report: progress.Report
) -> Iterator[bool | Unavailable]:
    for index, release in enumerate(pending, 1):
        try:
            match = find(release, searcher)
        except Unavailable as error:
            yield error
            return
        yield store(connection, release, match, index, len(pending), report)


def store(
    connection: sqlite3.Connection, release: sqlite3.Row, match: Match | None, index: int, total: int, report: progress.Report
) -> bool:
    connection.execute(
        "UPDATE releases SET discogs_id = ?, genres = ?, styles = ?, lookup = ?, looked_up_at = ? WHERE key = ?",
        (
            match.discogs_id if match else None,
            json.dumps(match.genres) if match else None,
            json.dumps(match.styles) if match else None,
            match.method if match else "none",
            time.time(),
            release["key"],
        ),
    )
    connection.commit()
    print(f"[{index}/{total}] {release['artist']} - {release['title']}: {', '.join(match.styles) if match else 'no match'}", flush=True)
    report(index / total, f"looking up {index}/{total}")
    return match is not None
