import http.client
import json
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from crate import remote


def test_hands_commands_to_the_desktop_in_order() -> None:
    relay = remote.Relay()
    relay.send({"action": "next"})
    relay.send({"action": "toggle"})
    assert relay.take(0) == [{"action": "next"}, {"action": "toggle"}]
    assert relay.take(0) == []


def test_a_waiting_desktop_wakes_when_a_command_arrives() -> None:
    relay = remote.Relay()
    taken: list[list[remote.Json]] = []
    waiter = threading.Thread(target=lambda: taken.append(relay.take(5)))
    waiter.start()
    relay.send({"action": "toggle"})
    waiter.join(5)
    assert taken == [[{"action": "toggle"}]]


def test_says_whether_the_desktop_window_has_been_seen_lately() -> None:
    now = [100.0]
    relay = remote.Relay(clock=lambda: now[0])
    assert relay.latest(-1, 0)[1] == {"window": False, "state": None}
    relay.take(0)
    relay.report({"paused": True})
    version, update = relay.latest(0, 0)
    assert (version, update) == (1, {"window": True, "state": {"paused": True}})
    now[0] += remote.WINDOW_GONE_SECONDS
    assert relay.latest(1, 0)[1]["window"] is False


def test_pairs_with_the_right_code_and_keeps_only_a_digest(tmp_path: Path) -> None:
    pairing = remote.Pairing(tmp_path / "remote.json")
    token = pairing.pair(pairing.code)
    assert token and pairing.knows(token)
    saved = (tmp_path / "remote.json").read_text()
    assert token not in saved
    assert remote.Pairing(tmp_path / "remote.json").knows(token)


def test_changes_the_code_after_too_many_wrong_guesses(tmp_path: Path) -> None:
    announced: list[str] = []
    pairing = remote.Pairing(tmp_path / "remote.json", announced.append)
    wrong = "x" * remote.CODE_DIGITS
    assert all(pairing.pair(wrong) is None for _ in range(remote.TRIES))
    assert announced == [pairing.code]


@pytest.mark.parametrize("token", [None, "", "made-up"])
def test_does_not_know_strangers(tmp_path: Path, token: str | None) -> None:
    assert not remote.Pairing(tmp_path / "remote.json").knows(token)


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"action": "toggle"}, {"action": "toggle"}),
        ({"action": "seek", "seconds": 12.5, "extra": 1}, {"action": "seek", "seconds": 12.5}),
        ({"action": "volume", "level": 0.3}, {"action": "volume", "level": 0.3}),
        ({"action": "crate", "id": "deep-house"}, {"action": "crate", "id": "deep-house"}),
        ({"action": "mix", "id": "2026-12-20-warm-up"}, {"action": "mix", "id": "2026-12-20-warm-up"}),
        ({"action": "volume", "level": 2}, None),
        ({"action": "seek", "seconds": -1}, None),
        ({"action": "seek", "seconds": True}, None),
        ({"action": "mix", "id": "../../etc"}, None),
        ({"action": "reveal"}, None),
        (["toggle"], None),
    ],
)
def test_accepts_only_known_commands(payload: object, expected: remote.Json | None) -> None:
    assert remote.command(payload) == expected


MIXES = [{"id": "a", "name": "Warm-up", "seconds": 600, "tracks": 9, "file": "mix.mp3"}, {"id": "b", "name": "Unmade", "file": None}]


def switchable(home: Path, port: int = 0) -> remote.Remote:
    return remote.Remote(remote.Relay(), remote.Pairing(home / "remote.json"), port, lambda: MIXES, lambda: ("mac.local", None))


@pytest.fixture
def phone(tmp_path: Path) -> Iterator[remote.Remote]:
    found = switchable(tmp_path)
    found.turn_on()
    yield found
    found.turn_off()


def ask(phone: remote.Remote, method: str, path: str, body: object = None, headers: dict[str, str] | None = None) -> http.client.HTTPResponse:
    connection = http.client.HTTPConnection("127.0.0.1", phone.port, timeout=5)
    sent = {"Content-Type": "application/json", **(headers or {})}
    connection.request(method, path, json.dumps(body) if body is not None else None, sent)
    return connection.getresponse()


def paired(phone: remote.Remote) -> dict[str, str]:
    response = ask(phone, "POST", "/remote/pair", {"code": phone.pairing.code})
    cookie = response.getheader("Set-Cookie") or ""
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie
    return {"Cookie": cookie.split(";", 1)[0]}


def test_serves_the_page_to_anyone(phone: remote.Remote) -> None:
    response = ask(phone, "GET", "/remote")
    assert response.status == 200
    assert b"CRATE REMOTE" in response.read()


@pytest.mark.parametrize(("method", "path"), [("GET", "/remote/mixes"), ("GET", "/remote/events"), ("POST", "/remote/command")])
def test_refuses_an_unpaired_phone(phone: remote.Remote, method: str, path: str) -> None:
    assert ask(phone, method, path, {"action": "toggle"} if method == "POST" else None).status == 401


def test_refuses_a_wrong_code(phone: remote.Remote) -> None:
    assert ask(phone, "POST", "/remote/pair", {"code": "nope"}).status == 403


def test_a_paired_phone_sends_commands_and_sees_only_finished_mixes(phone: remote.Remote) -> None:
    cookie = paired(phone)
    assert ask(phone, "POST", "/remote/command", {"action": "next"}, cookie).status == 202
    assert phone.relay.take(0) == [{"action": "next"}]
    assert json.loads(ask(phone, "GET", "/remote/mixes", headers=cookie).read()) == [{"id": "a", "name": "Warm-up", "seconds": 600, "tracks": 9}]


def test_refuses_commands_from_another_site(phone: remote.Remote) -> None:
    cookie = paired(phone)
    response = ask(phone, "POST", "/remote/command", {"action": "toggle"}, {**cookie, "Origin": "http://evil.example"})
    assert response.status == 403
    assert phone.relay.take(0) == []


def test_streams_what_is_playing(phone: remote.Remote) -> None:
    cookie = paired(phone)
    phone.relay.report({"paused": False})
    response = ask(phone, "GET", "/remote/events", headers=cookie)
    assert response.getheader("Content-Type") == "text/event-stream"
    line = response.fp.readline()
    assert json.loads(line.removeprefix(b"data: ")) == {"window": False, "state": {"paused": False}}


def test_stops_taking_codes_for_a_while_after_too_many_wrong_guesses(tmp_path: Path) -> None:
    now = [100.0]
    pairing = remote.Pairing(tmp_path / "remote.json", clock=lambda: now[0])
    assert all(pairing.pair("x" * remote.CODE_DIGITS) is None for _ in range(remote.TRIES))
    assert (pairing.pair(pairing.code), pairing.paused()) == (None, True)
    now[0] += remote.PAUSE_SECONDS
    assert pairing.paused() is False
    assert pairing.pair(pairing.code)


def test_tells_a_phone_to_wait_after_too_many_wrong_codes(phone: remote.Remote) -> None:
    for _ in range(remote.TRIES):
        ask(phone, "POST", "/remote/pair", {"code": "x" * remote.CODE_DIGITS})
    response = ask(phone, "POST", "/remote/pair", {"code": phone.pairing.code})
    assert response.status == 429
    assert "wait a minute" in json.loads(response.read())["error"]


@pytest.mark.parametrize("host", ["evil.example", "evil.example:7275", "mac.local.evil.example", "local"])
def test_refuses_requests_addressed_to_another_site(phone: remote.Remote, host: str) -> None:
    assert ask(phone, "GET", "/remote/mixes", headers={"Host": host}).status == 421
    assert ask(phone, "POST", "/remote/pair", {"code": phone.pairing.code}, {"Host": host}).status == 421


@pytest.mark.parametrize("host", ["mac.local:7275", "Mac.Local", "192.168.1.9:7275", "[fe80::1]:7275", "localhost:7275", "127.0.0.1"])
def test_answers_requests_addressed_to_this_mac(phone: remote.Remote, host: str) -> None:
    assert ask(phone, "GET", "/remote/mixes", headers={"Host": host}).status == 401


def test_says_nothing_about_where_to_go_while_off(tmp_path: Path) -> None:
    assert switchable(tmp_path).summary() == {"enabled": False, "urls": [], "code": None, "phones": 0}


def test_turning_on_says_where_to_go_and_turning_off_closes_the_port(phone: remote.Remote) -> None:
    port = phone.port
    assert phone.summary() == {"enabled": True, "urls": [f"http://mac.local:{port}/remote"], "code": phone.pairing.code, "phones": 0}
    phone.turn_off()
    with pytest.raises(ConnectionRefusedError):
        ask(phone, "GET", "/remote")
    phone.turn_on()
    assert (phone.port, ask(phone, "GET", "/remote").status) == (port, 200)


def test_a_phone_stays_paired_when_the_remote_goes_off_and_on(phone: remote.Remote) -> None:
    cookie = paired(phone)
    phone.turn_off()
    phone.turn_on()
    assert ask(phone, "POST", "/remote/command", {"action": "next"}, cookie).status == 202


def watching(phone: remote.Remote, cookie: dict[str, str]) -> http.client.HTTPResponse:
    response = ask(phone, "GET", "/remote/events", headers=cookie)
    response.fp.readline()
    response.fp.readline()
    return response


def test_turning_off_ends_what_a_phone_is_watching(phone: remote.Remote) -> None:
    response = watching(phone, paired(phone))
    phone.turn_off()
    assert response.fp.readline() == b""


def test_forgetting_phones_unpairs_them_and_changes_the_code(phone: remote.Remote, tmp_path: Path) -> None:
    cookie = paired(phone)
    response = watching(phone, cookie)
    code = phone.pairing.code
    phone.forget()
    assert response.fp.readline() == b""
    assert ask(phone, "POST", "/remote/command", {"action": "next"}, cookie).status == 401
    assert (phone.pairing.code != code, phone.summary()["phones"]) == (True, 0)
    assert json.loads((tmp_path / "remote.json").read_text()) == {"phones": []}


def test_says_when_another_app_has_the_port(phone: remote.Remote, tmp_path: Path) -> None:
    second = switchable(tmp_path, phone.port)
    with pytest.raises(OSError) as raised:
        second.turn_on()
    assert remote.not_started(second.port, raised.value).startswith(f"another app is using port {phone.port}")
    assert not second.on
