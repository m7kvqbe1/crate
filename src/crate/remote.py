import contextlib
import errno
import hashlib
import ipaddress
import json
import math
import os
import secrets
import socket
import socketserver
import subprocess
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from crate.files import written
from crate.mix.outputs import MIX_ID

PORT = 7275
CODE_DIGITS = 6
TRIES = 5
PAUSE_SECONDS = 60.0
LOCAL_NAMES = {"localhost"}
COOKIE = "crate_remote"
COOKIE_SECONDS = 60 * 60 * 24 * 365
WAIT_SECONDS = 25.0
BEAT_SECONDS = 15.0
WINDOW_GONE_SECONDS = 40.0
QUEUED = 20
MAX_BODY = 64 * 1024
MAX_STATE = 512 * 1024
PAGE = Path(__file__).parent / "phone"
PAGE_FILES = {
    "/remote": ("index.html", "text/html; charset=utf-8"),
    "/remote/icon.png": ("icon.png", "image/png"),
    "/remote/manifest.json": ("manifest.json", "application/manifest+json"),
    "/remote/vga.woff": ("vga.woff", "font/woff"),
}

Json = dict[str, object]
Mixes = Callable[[], list[Json]]


def chosen_port() -> int:
    given = os.environ.get("CRATE_REMOTE_PORT", "")
    return int(given) if given.isdigit() else PORT


def not_started(port: int, error: OSError) -> str:
    if error.errno == errno.EADDRINUSE:
        return f"another app is using port {port}. Quit it, or set CRATE_REMOTE_PORT to another port"
    return str(error.strerror or error)


def fresh_code() -> str:
    return f"{secrets.randbelow(10**CODE_DIGITS):0{CODE_DIGITS}d}"


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Relay:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._changed = threading.Condition()
        self._state: Json | None = None
        self._version = 0
        self._commands: deque[Json] = deque(maxlen=QUEUED)
        self._clock = clock
        self._seen = -math.inf

    def nudge(self) -> None:
        with self._changed:
            self._version += 1
            self._changed.notify_all()

    def report(self, state: Json) -> None:
        with self._changed:
            self._state = state
            self._version += 1
            self._changed.notify_all()

    def latest(self, after: int, timeout: float) -> tuple[int, Json]:
        with self._changed:
            self._changed.wait_for(lambda: self._version != after, timeout)
            window = self._clock() - self._seen < WINDOW_GONE_SECONDS
            return self._version, {"window": window, "state": self._state}

    def send(self, command: Json) -> None:
        with self._changed:
            self._commands.append(command)
            self._changed.notify_all()

    def take(self, timeout: float) -> list[Json]:
        with self._changed:
            self._seen = self._clock()
            self._changed.wait_for(lambda: bool(self._commands), timeout)
            taken = list(self._commands)
            self._commands.clear()
            self._seen = self._clock()
            return taken


class Pairing:
    def __init__(
        self, path: Path, announce: Callable[[str], None] = lambda code: None, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._path = path
        self._announce = announce
        self._clock = clock
        self._lock = threading.Lock()
        self._phones = self._load()
        self._wrong = 0
        self._paused_until = -math.inf
        self.code = fresh_code()

    def _load(self) -> set[str]:
        with contextlib.suppress(OSError, ValueError):
            phones = json.loads(self._path.read_text(encoding="utf-8")).get("phones", [])
            return {phone for phone in phones if isinstance(phone, str)}
        return set()

    def paused(self) -> bool:
        return self._clock() < self._paused_until

    def pair(self, code: str) -> str | None:
        with self._lock:
            if self.paused():
                return None
            if secrets.compare_digest(code.encode(), self.code.encode()):
                token = secrets.token_urlsafe(32)
                self._phones.add(digest(token))
                self._wrong = 0
                written(self._path, json.dumps({"phones": sorted(self._phones)}, indent=1))
                return token
            self._wrong += 1
            if self._wrong >= TRIES:
                self._wrong = 0
                self._paused_until = self._clock() + PAUSE_SECONDS
                self.code = fresh_code()
                self._announce(self.code)
            return None

    def knows(self, token: str | None) -> bool:
        return bool(token) and digest(token or "") in self._phones

    def count(self) -> int:
        return len(self._phones)

    def forget(self) -> None:
        with self._lock:
            self._phones = set()
            self._wrong = 0
            self.code = fresh_code()
            written(self._path, json.dumps({"phones": []}, indent=1))


def host_name(host: str) -> str:
    if host.startswith("["):
        return host[1:].split("]", 1)[0]
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


def addressed_here(host: str) -> bool:
    name = host_name(host).lower()
    with contextlib.suppress(ValueError):
        return ipaddress.ip_address(name) is not None
    return name in LOCAL_NAMES or (name.endswith(".local") and len(name) > len(".local"))


def lan_name() -> str:
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        found = subprocess.run(["scutil", "--get", "LocalHostName"], capture_output=True, text=True, timeout=2, check=True).stdout.strip()
        if found:
            return f"{found}.local"
    return socket.gethostname()


def lan_address() -> str | None:
    with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))
        return probe.getsockname()[0]
    return None


def lan_hosts() -> tuple[str, str | None]:
    return lan_name(), lan_address()


@dataclass
class Remote:
    relay: Relay
    pairing: Pairing
    port: int
    mixes: Mixes
    hosts: Callable[[], tuple[str, str | None]] = lan_hosts
    name: str = ""
    address: str | None = None
    _running: ThreadingHTTPServer | None = field(default=None, init=False, repr=False)
    _switching: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    @property
    def on(self) -> bool:
        return self._running is not None

    def serving(self, server: socketserver.BaseServer) -> bool:
        return server is self._running

    def turn_on(self) -> None:
        with self._switching:
            if self._running:
                return
            self.name, self.address = self.hosts()
            running = DualStack(("::", self.port), partial(Phone, self))
            self.port = running.server_port
            self._running = running
            threading.Thread(target=running.serve_forever, name="phone-remote", daemon=True).start()

    def turn_off(self) -> None:
        with self._switching:
            running, self._running = self._running, None
            if running:
                running.shutdown()
                running.server_close()
                self.relay.nudge()

    def forget(self) -> None:
        self.pairing.forget()
        self.relay.nudge()

    def urls(self) -> list[str]:
        return [f"http://{host}:{self.port}/remote" for host in (self.name, self.address) if host] if self.on else []

    def summary(self) -> Json:
        return {"enabled": self.on, "urls": self.urls(), "code": self.pairing.code if self.on else None, "phones": self.pairing.count()}


def seconds(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def share(value: object) -> bool:
    return seconds(value) and isinstance(value, int | float) and value <= 1


def named(value: object) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 200


def mix_id(value: object) -> bool:
    return isinstance(value, str) and MIX_ID.fullmatch(value) is not None


COMMANDS: dict[str, dict[str, Callable[[object], bool]]] = {
    "toggle": {},
    "next": {},
    "previous": {},
    "seek": {"seconds": seconds},
    "volume": {"level": share},
    "crate": {"id": named},
    "mix": {"id": mix_id},
}


def command(payload: object) -> Json | None:
    action = payload.get("action") if isinstance(payload, dict) else None
    rules = COMMANDS.get(action) if isinstance(action, str) else None
    if rules is None or not isinstance(payload, dict):
        return None
    if not all(check(payload.get(field)) for field, check in rules.items()):
        return None
    return {"action": action, **{field: payload[field] for field in rules}}


def phone_mixes(summaries: list[Json]) -> list[Json]:
    return [{"id": mix["id"], "name": mix["name"], "seconds": mix.get("seconds"), "tracks": mix.get("tracks")} for mix in summaries if mix.get("file")]


class Phone(BaseHTTPRequestHandler):
    def __init__(self, remote: Remote, request: socket.socket, client_address: tuple[str, int], server: socketserver.BaseServer) -> None:
        self.remote = remote
        super().__init__(request, client_address, server)

    def log_message(self, format: str, *args: object) -> None:
        return None

    def send_body(self, body: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK, headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, payload: object, status: HTTPStatus = HTTPStatus.OK, headers: dict[str, str] | None = None) -> None:
        self.send_body(json.dumps(payload).encode(), "application/json", status, headers)

    def token(self) -> str | None:
        with contextlib.suppress(CookieError):
            morsel = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
            return morsel.value if morsel else None
        return None

    def paired(self) -> bool:
        if self.remote.pairing.knows(self.token()):
            return True
        self.send_json({"error": "pair this phone first"}, HTTPStatus.UNAUTHORIZED)
        return False

    def here(self) -> bool:
        if addressed_here(self.headers.get("Host", "")):
            return True
        self.send_json({"error": "open the address Crate shows on the Mac"}, HTTPStatus.MISDIRECTED_REQUEST)
        return False

    def same_origin(self) -> bool:
        origin = self.headers.get("Origin")
        return origin is None or origin.split("://", 1)[-1] == self.headers.get("Host", "")

    def do_GET(self) -> None:
        if not self.here():
            return
        routes: dict[str, Callable[[], None]] = {
            "/": lambda: self.send_body(b"", "text/plain", HTTPStatus.FOUND, {"Location": "/remote"}),
            "/remote/events": self.send_events,
            "/remote/mixes": self.send_mixes,
        }
        path = self.path.split("?", 1)[0]
        if path in PAGE_FILES:
            name, content_type = PAGE_FILES[path]
            self.send_body((PAGE / name).read_bytes(), content_type)
            return
        routes.get(path, lambda: self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND))()

    def send_mixes(self) -> None:
        if self.paired():
            self.send_json(phone_mixes(self.remote.mixes()))

    def send_events(self) -> None:
        if not self.paired():
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        version, token = -1, self.token()
        with contextlib.suppress(OSError):
            while True:
                version, update = self.remote.relay.latest(version, BEAT_SECONDS)
                if not (self.remote.serving(self.server) and self.remote.pairing.knows(token)):
                    return
                self.wfile.write(f"data: {json.dumps(update)}\n\n".encode())
                self.wfile.flush()

    def do_POST(self) -> None:
        if not self.here():
            return
        routes: dict[str, Callable[[object], None]] = {"/remote/pair": self.pair, "/remote/command": self.obey}
        if self.path not in routes:
            self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        if not self.same_origin() or self.headers.get_content_type() != "application/json":
            self.send_json({"error": "send JSON from the remote page"}, HTTPStatus.FORBIDDEN)
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(min(length, MAX_BODY)))
        except ValueError:
            self.send_json({"error": "send a JSON body"}, HTTPStatus.BAD_REQUEST)
            return
        routes[self.path](payload)

    def pair(self, payload: object) -> None:
        code = payload.get("code") if isinstance(payload, dict) else None
        token = self.remote.pairing.pair(code.strip()) if isinstance(code, str) else None
        if token is None and self.remote.pairing.paused():
            waiting = "too many wrong codes: wait a minute, then enter the new one Crate shows"
            self.send_json({"error": waiting}, HTTPStatus.TOO_MANY_REQUESTS)
            return
        if token is None:
            self.send_json({"error": "that code isn't right: check the one Crate shows"}, HTTPStatus.FORBIDDEN)
            return
        cookie = f"{COOKIE}={token}; Path=/remote; Max-Age={COOKIE_SECONDS}; HttpOnly; SameSite=Strict"
        self.send_json({"paired": True}, headers={"Set-Cookie": cookie})

    def obey(self, payload: object) -> None:
        if not self.paired():
            return
        found = command(payload)
        if found is None:
            self.send_json({"error": "Crate doesn't know that command"}, HTTPStatus.BAD_REQUEST)
            return
        self.remote.relay.send(found)
        self.send_json({"sent": found}, HTTPStatus.ACCEPTED)


class DualStack(ThreadingHTTPServer):
    address_family = socket.AF_INET6

    def server_bind(self) -> None:
        with contextlib.suppress(OSError):
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "crate", self.server_address[1]


def desktop_state(payload: object) -> Json | None:
    if not isinstance(payload, dict) or len(json.dumps(payload)) > MAX_STATE:
        return None
    return payload
