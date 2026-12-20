import http.client
import io
import json
import stat
import urllib.error
import urllib.request
from dataclasses import replace
from email.message import Message
from pathlib import Path

import pytest

from crate import db, discogs
from crate.config import Config
from crate.discogs import SearchResult

DEEP = SearchResult(id=1, title="Anton Zap - Pepper Exchange EP", catno="ES-001", genre=["Electronic"], style=["Deep House"])
WRONG = SearchResult(id=2, title="Somebody Else - Different Record", catno="XYZ 9", genre=["Rock"], style=["Punk"])


@pytest.fixture
def config(tmp_path: Path) -> Config:
    connection = db.connect(tmp_path / "state.db")
    connection.executemany(
        "INSERT INTO releases (key, artist, title, label, catno, source) VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("folder:anton zap - pepper exchange ep", "Anton Zap", "Pepper Exchange EP", "Ethereal Sound", "ES 001", "folder"),
            ("tags:a|b", "Christopher Ledger", "Lost with K", None, None, "tags"),
        ],
    )
    connection.executemany(
        "INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/', 0, 0, ?)",
        [("/a.flac", "folder:anton zap - pepper exchange ep"), ("/b.mp3", "tags:a|b")],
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
    stored = release(config, "folder:anton zap - pepper exchange ep")
    assert (stored["discogs_id"], json.loads(str(stored["styles"])), stored["lookup"]) == (1, ["Deep House"], "catno+artist")


def test_rejects_results_that_do_not_resemble_the_release(config: Config) -> None:
    calls: list[dict[str, str]] = []

    def always_wrong(params: dict[str, str]) -> list[SearchResult]:
        calls.append(params)
        return [WRONG]

    discogs.lookup(config, search=always_wrong)
    assert release(config, "tags:a|b")["lookup"] == "none"
    assert [list(params) for params in calls[-3:]] == [["artist", "release_title"], ["artist", "track"], ["q"]]


@pytest.mark.parametrize(
    ("switch", "reports"),
    [
        ("1", ["@progress 0.500 looking up 1/2", "@progress 1.000 looking up 2/2"]),
        ("0", []),
    ],
)
def test_reports_progress_between_lookups_when_asked(
    config: Config, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], switch: str, reports: list[str]
) -> None:
    monkeypatch.setenv("CRATE_PROGRESS", switch)
    discogs.lookup(config, search=fake_search({}, []))
    assert [line for line in capsys.readouterr().out.splitlines() if not line.startswith("[")] == reports


def test_leaves_releases_waiting_when_there_is_no_token(config: Config, tmp_path: Path) -> None:
    tokenless = replace(config, discogs_token=tmp_path / "no-token")
    assert discogs.lookup(tokenless) == {"looked up": 0, "matched": 0, "skipped": 2}
    assert [release(config, key)["looked_up_at"] for key in ("folder:anton zap - pepper exchange ep", "tags:a|b")] == [None, None]


def test_only_retries_unmatched_releases_when_asked(config: Config) -> None:
    calls: list[dict[str, str]] = []
    search = fake_search({}, calls)
    discogs.lookup(config, search=search)
    assert discogs.lookup(config, search=search)["looked up"] == 0
    assert discogs.lookup(config, retry_missing=True, search=search)["looked up"] == 2


def test_keeps_what_it_found_when_discogs_stops_answering_part_way(config: Config) -> None:
    found = fake_search({json.dumps({"artist": "Anton Zap", "catno": "ES 001"}, sort_keys=True): [DEEP]}, [])

    def search(params: dict[str, str]) -> list[SearchResult]:
        if params.get("artist") == "Christopher Ledger":
            raise discogs.Unavailable("unreachable")
        return found(params)

    assert discogs.lookup(config, search=search) == {"looked up": 1, "matched": 1, "unreachable": 1}
    assert (release(config, "folder:anton zap - pepper exchange ep")["discogs_id"], release(config, "tags:a|b")["looked_up_at"]) == (1, None)


@pytest.mark.parametrize("reason", ["unreachable", "refused"])
def test_stops_asking_once_discogs_cannot_help(config: Config, reason: discogs.Reason) -> None:
    calls: list[dict[str, str]] = []

    def search(params: dict[str, str]) -> list[SearchResult]:
        calls.append(params)
        raise discogs.Unavailable(reason)

    assert discogs.lookup(config, search=search) == {"looked up": 0, "matched": 0, reason: 2}
    assert len(calls) == 1
    assert [release(config, key)["looked_up_at"] for key in ("folder:anton zap - pepper exchange ep", "tags:a|b")] == [None, None]


def turned_down(params: dict[str, str], code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(f"https://api.discogs.com/database/search?{params}", code, "turned down", Message(), None)


@pytest.mark.parametrize("code", [400, 404, 422])
def test_counts_a_release_discogs_turns_the_search_down_for_as_not_found(config: Config, code: int) -> None:
    found = fake_search({json.dumps({"artist": "Anton Zap", "catno": "ES 001"}, sort_keys=True): [DEEP]}, [])

    def search(params: dict[str, str]) -> list[SearchResult]:
        if params.get("artist") == "Christopher Ledger":
            raise turned_down(params, code)
        return found(params)

    assert discogs.lookup(config, search=search) == {"looked up": 2, "matched": 1}
    assert (release(config, "folder:anton zap - pepper exchange ep")["discogs_id"], release(config, "tags:a|b")["lookup"]) == (1, "none")


def test_tries_the_next_search_when_discogs_turns_one_down(config: Config) -> None:
    calls: list[dict[str, str]] = []
    found = fake_search({json.dumps({"catno": "ES 001", "label": "Ethereal Sound"}, sort_keys=True): [DEEP]}, calls)

    def search(params: dict[str, str]) -> list[SearchResult]:
        if "artist" in params and "catno" in params:
            raise turned_down(params, 422)
        return found(params)

    discogs.lookup(config, search=search)
    assert release(config, "folder:anton zap - pepper exchange ep")["lookup"] == "catno+label"


def linked_by_tag(config: Config) -> None:
    connection = db.connect(config.database_path)
    connection.execute("UPDATE releases SET discogs_id = 77, lookup = 'tag' WHERE key = 'tags:a|b'")
    connection.commit()


def lacking(discogs_id: int) -> discogs.Release:
    raise urllib.error.HTTPError(f"https://api.discogs.com/releases/{discogs_id}", 404, "not found", Message(), None)


@pytest.mark.parametrize(
    ("fetch", "expected", "searched"),
    [
        (lambda discogs_id: discogs.Release(id=discogs_id, genres=["Electronic"], styles=["Acid House"]), (77, ["Acid House"], "tag"), False),
        (lacking, (None, None, "none"), True),
    ],
    ids=["by its id", "falls back to a search"],
)
def test_fetches_a_release_linked_by_its_tags_by_id(
    config: Config, fetch: discogs.Fetch, expected: tuple[object, ...], searched: bool
) -> None:
    linked_by_tag(config)
    calls: list[dict[str, str]] = []
    discogs.lookup(config, search=fake_search({}, calls), fetch=fetch)
    stored = release(config, "tags:a|b")
    assert (stored["discogs_id"], stored["styles"] and json.loads(str(stored["styles"])), stored["lookup"]) == expected
    assert any(params.get("artist") == "Christopher Ledger" for params in calls) == searched


class Page(io.BytesIO):
    def __init__(self, body: bytes, limit: int = 60, remaining: int = 5) -> None:
        super().__init__(body)
        self.headers = {"X-Discogs-Ratelimit": str(limit), "X-Discogs-Ratelimit-Remaining": str(remaining)}


RESULTS = json.dumps({"results": [DEEP]}).encode()
Outcome = int | bytes | Exception


class Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self.waits: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


def ticking(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(discogs.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(discogs.time, "sleep", clock.sleep)
    return clock


def answering(outcomes: list[Outcome], asked: list[str], monkeypatch: pytest.MonkeyPatch) -> list[float]:
    clock = ticking(monkeypatch)
    replies = iter(outcomes)

    def urlopen(request: urllib.request.Request, timeout: float) -> Page:
        asked.append(request.full_url)
        clock.now += 0.5
        outcome = next(replies)
        if isinstance(outcome, Exception):
            raise outcome
        if isinstance(outcome, bytes):
            return Page(outcome)
        if outcome != 200:
            raise urllib.error.HTTPError(request.full_url, outcome, "refused", Message(), None)
        return Page(RESULTS)

    monkeypatch.setattr(discogs.urllib.request, "urlopen", urlopen)
    return clock.waits


OFFLINE = urllib.error.URLError("nodename nor servname provided, or not known")
DROPPED = http.client.RemoteDisconnected("Remote end closed connection without response")
SIGN_IN_PAGE = b"<html>Sign in to the Wi-Fi</html>"
CUT_SHORT = http.client.IncompleteRead(b'{"results": [')


NOT_ANSWERING = "Discogs isn't answering, so trying again in {} s"
SLOW_DOWN = "Discogs asked Crate to slow down, so waiting {} s"


@pytest.mark.parametrize(
    ("outcomes", "waits", "said"),
    [
        ([200], [2.5], []),
        ([502, 200], [5, 2.5], [NOT_ANSWERING.format(5)]),
        ([429, 200], [15, 2.5], [SLOW_DOWN.format(15)]),
        (
            [OFFLINE, TimeoutError("timed out"), DROPPED, 503, 200],
            [5, 10, 15, 20, 2.5],
            [NOT_ANSWERING.format(seconds) for seconds in (5, 10, 15, 20)],
        ),
        ([SIGN_IN_PAGE, CUT_SHORT, 200], [5, 10, 2.5], [NOT_ANSWERING.format(5), NOT_ANSWERING.format(10)]),
    ],
)
def test_tries_again_while_discogs_is_busy_or_out_of_reach(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], outcomes: list[Outcome], waits: list[float], said: list[str]
) -> None:
    asked: list[str] = []
    slept = answering(outcomes, asked, monkeypatch)
    assert discogs.http_search("s3cr3t")({"q": "Pepper Exchange"}) == [DEEP]
    assert (slept, len(asked), capsys.readouterr().out.splitlines()) == (waits, len(outcomes), said)


@pytest.mark.parametrize(
    ("outcomes", "reason", "waits"),
    [
        ([401], "refused", []),
        ([403], "refused", []),
        ([OFFLINE] * 5, "unreachable", [5, 10, 15, 20]),
        ([502] * 5, "unreachable", [5, 10, 15, 20]),
        ([429] * 5, "unreachable", [15, 30, 45, 60]),
    ],
)
def test_gives_up_when_discogs_cannot_help(
    monkeypatch: pytest.MonkeyPatch, outcomes: list[Outcome], reason: discogs.Reason, waits: list[float]
) -> None:
    asked: list[str] = []
    slept = answering(outcomes, asked, monkeypatch)
    with pytest.raises(discogs.Unavailable) as raised:
        discogs.http_search("s3cr3t")({"q": "Pepper Exchange"})
    assert (raised.value.reason, slept, len(asked)) == (reason, waits, len(outcomes))


def test_fetches_a_release_by_id_and_tries_again_when_busy(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[str] = []
    answering([502, json.dumps({"id": 77, "styles": ["Acid House"]}).encode()], asked, monkeypatch)
    assert discogs.http_release("s3cr3t")(77) == {"id": 77, "styles": ["Acid House"]}
    assert asked == ["https://api.discogs.com/releases/77"] * 2


@pytest.mark.parametrize(
    ("limit", "remaining", "seconds"),
    [
        (60, 60, 0.25),
        (60, 30, 0.5),
        (60, 15, 1.0),
        (60, 5, 3.0),
        (60, 1, 15.0),
        (60, 0, 15.0),
        (25, 15, 2.4),
    ],
)
def test_spreads_what_is_left_of_the_rate_limit(limit: int, remaining: int, seconds: float) -> None:
    assert discogs.spacing(limit, remaining) == pytest.approx(seconds)


@pytest.mark.parametrize(
    ("remaining", "latency", "waits"),
    [
        (50, 0.5, []),
        (15, 0.25, [0.75]),
        (15, 1.5, []),
        (5, 1.0, [2.0]),
    ],
)
def test_counts_the_time_the_request_took_towards_the_pause(
    monkeypatch: pytest.MonkeyPatch, remaining: int, latency: float, waits: list[float]
) -> None:
    clock = ticking(monkeypatch)

    def urlopen(request: urllib.request.Request, timeout: float) -> Page:
        clock.now += latency
        return Page(RESULTS, remaining=remaining)

    monkeypatch.setattr(discogs.urllib.request, "urlopen", urlopen)
    assert discogs.http_search("s3cr3t")({"q": "Pepper Exchange"}) == [DEEP]
    assert clock.waits == pytest.approx(waits)


def busiest_minute(sent: list[float]) -> int:
    return max(sum(1 for later in sent if start <= later < start + discogs.WINDOW) for start in sent)


@pytest.mark.parametrize(("latency", "per_minute"), [(0.0, 48), (0.5, 48), (1.0, 48), (1.5, 40)])
def test_keeps_close_to_the_rate_limit_without_going_over(monkeypatch: pytest.MonkeyPatch, latency: float, per_minute: int) -> None:
    clock = ticking(monkeypatch)
    sent: list[float] = []
    turned_away: list[float] = []

    def urlopen(request: urllib.request.Request, timeout: float) -> Page:
        used = sum(1 for moment in sent if moment > clock.now - discogs.WINDOW)
        if used >= 60:
            turned_away.append(clock.now)
            raise urllib.error.HTTPError(request.full_url, 429, "slow down", Message(), None)
        sent.append(clock.now)
        clock.now += latency
        return Page(RESULTS, remaining=60 - used - 1)

    monkeypatch.setattr(discogs.urllib.request, "urlopen", urlopen)
    search = discogs.http_search("s3cr3t")
    found = [search({"q": "Pepper Exchange"}) for _ in range(300)]
    assert (len(found), turned_away, busiest_minute(sent) < 60) == (300, [], True)
    assert len(sent) * 60 / clock.now >= per_minute


class Identity(io.BytesIO):
    status = 200


@pytest.mark.parametrize(
    ("outcome", "verdict"),
    [
        (200, "accepted"),
        (401, "rejected"),
        (403, "rejected"),
        (429, "unchecked"),
        (502, "unchecked"),
        (urllib.error.URLError("nodename nor servname provided, or not known"), "unchecked"),
        (TimeoutError("timed out"), "unchecked"),
        (http.client.RemoteDisconnected("Remote end closed connection without response"), "unchecked"),
    ],
)
def test_checks_a_token_with_discogs(monkeypatch: pytest.MonkeyPatch, outcome: int | Exception, verdict: discogs.Verdict) -> None:
    asked: list[tuple[str, dict[str, str], float]] = []

    def urlopen(request: urllib.request.Request, timeout: float) -> Identity:
        asked.append((request.full_url, dict(request.header_items()), timeout))
        if isinstance(outcome, Exception):
            raise outcome
        if outcome != 200:
            raise urllib.error.HTTPError(request.full_url, outcome, "refused", Message(), None)
        return Identity(b'{"username": "someone"}')

    monkeypatch.setattr(discogs.urllib.request, "urlopen", urlopen)
    assert discogs.check_token("s3cr3t") == verdict
    assert asked == [("https://api.discogs.com/oauth/identity", {"Authorization": "Discogs token=s3cr3t", "User-agent": "Crate/0.1"}, 10)]


def modes(path: Path) -> tuple[int, int]:
    return stat.S_IMODE(path.stat().st_mode), stat.S_IMODE(path.parent.stat().st_mode)


def test_saves_the_token_where_only_you_can_read_it(tmp_path: Path) -> None:
    path = tmp_path / ".config" / "discogs" / "token"
    discogs.save_token(path, "s3cr3t")
    assert (path.read_text(), modes(path)) == ("s3cr3t\n", (0o600, 0o700))
    assert discogs.saved_token(path) == "s3cr3t"


def test_replaces_a_readable_token_file_but_leaves_its_folder_alone(tmp_path: Path) -> None:
    path = tmp_path / "discogs" / "token"
    path.parent.mkdir()
    path.parent.chmod(0o755)
    path.write_text("old")
    path.chmod(0o644)
    discogs.save_token(path, "n3w")
    assert (path.read_text(), modes(path)) == ("n3w\n", (0o600, 0o755))
    assert sorted(item.name for item in path.parent.iterdir()) == ["token"]
