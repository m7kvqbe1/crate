import contextlib
import errno
import hashlib
import itertools
import json
import os
import re
import signal
import socket
import socketserver
import sqlite3
import subprocess
import threading
import traceback
import types
import urllib.parse
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import metadata
from pathlib import Path
from typing import Literal, Union, get_args, get_origin, get_type_hints

import numpy as np

from crate import cluster, db, deck, discogs, ffmpeg, grids, models, remote, resort, roles, runs, settings, setup, sticks, suggest
from crate.analyse import style_classes
from crate.cluster import AUTO, Playlist, Track
from crate.config import Config
from crate.files import fingerprint, save_json, staged, written
from crate.mix import outputs
from crate.mix.model import Json, MixOptions, decode, encode
from crate.pipeline import BEAT_GRIDS, GRIDS, InvalidSteps, Pipeline, Resuming, stamp
from crate.settings import DEFAULT_LENGTH, LENGTHS, Length

SNIPPET_START = 0.35
SNIPPET_CACHE_BYTES = 1024**3
SNIPPET_NAME = re.compile(r"[0-9a-f]{40}\.mp3")
SNIPPET_TRIM = threading.Lock()
TRANSCODE_SECONDS = 60
FAILURES_SHOWN = 100
BROWSER_TYPES = {".mp3": "audio/mpeg", ".flac": "audio/flac", ".wav": "audio/wav"}
MIX_ID = re.compile(r"[0-9A-Za-z-]+")
MIX_FILES = {"mix.mp3": "audio/mpeg", "mix.cue": "text/plain; charset=utf-8", "tracklist.txt": "text/plain; charset=utf-8"}
FAILURES = {HTTPStatus.BAD_REQUEST: "bad mix id", HTTPStatus.NOT_FOUND: "not found", HTTPStatus.FORBIDDEN: "wrong host"}
UNDELETABLE = {
    HTTPStatus.BAD_REQUEST: "bad mix id",
    HTTPStatus.NOT_FOUND: "that mix isn't there any more",
    HTTPStatus.CONFLICT: "that mix is still being made",
}
LOCAL_NAMES = ("127.0.0.1", "localhost")
WEB_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".json": "application/json",
    ".txt": "text/plain; charset=utf-8",
}
WEB_NAME = re.compile(r"[0-9A-Za-z][0-9A-Za-z._-]*")
PYTHON_BETA = re.compile(r"^(\d+\.\d+\.\d+)b0$")
IMMUTABLE = "public, max-age=31536000, immutable"
UNBUILT_LIBRARY: dict[str, list[object]] = {"vibes": [], "mixes": [], "roles": []}
UNBUILT = (
    "<!doctype html><html lang=\"en-GB\"><meta charset=\"utf-8\"><title>Crate</title>"
    "<body style=\"margin:0;padding:32px;background:#0000aa;color:#aaaaaa;font:16px/1.5 monospace\">"
    "<h1 style=\"color:#ffffff;font-size:16px\">Crate's review page hasn't been built yet</h1>"
    "<p>From the checkout, run:</p>"
    "<pre style=\"color:#ffff55\">npm --prefix ui ci &amp;&amp; npm --prefix ui run build</pre>"
    "<p>then reload this page.</p>"
    "</body></html>"
).encode()
STOPPED = "the review server stopped"
STOPPING = "stopping"
UPDATING = "your library is being updated: try again once that's done"
STARTING = threading.Lock()
TYPE_CHECKS: dict[object, Callable[[object], bool]] = {
    bool: lambda value: isinstance(value, bool),
    int: lambda value: isinstance(value, int) and not isinstance(value, bool),
    float: lambda value: isinstance(value, int | float) and not isinstance(value, bool),
    str: lambda value: isinstance(value, str),
    type(None): lambda value: value is None,
}
OPTION_RULES: dict[str, tuple[Callable[[object], bool], str]] = {
    "family": (lambda value: value is None or value in roles.FAMILIES, f"family must be one of {', '.join(roles.FAMILIES)}"),
    "minutes": (lambda value: isinstance(value, int | float) and value > 0, "minutes must be more than 0"),
    "seed": (lambda value: isinstance(value, int) and value >= 0, "seed must be 0 or more"),
}

JobState = Literal["idle", "running", "done", "failed", "stopped"]
JobKind = Literal["mix", "prepare"]
Progress = Callable[[str, float], None]
Runner = Callable[[Config, MixOptions, Progress], Path]
Preparer = Callable[[Config, str | None, Progress], str]
Task = Callable[[Progress], "Job"]


def release_version(installed: str) -> str:
    return PYTHON_BETA.sub(r"\1-beta", installed)


def stick_busy(job: sticks.Job) -> str:
    return f"a stick is being {'checked' if job.check else 'written'}: try again once that's done"


def heard(track: Track, classes: list[str]) -> list[str]:
    if not classes:
        return []
    return list(dict.fromkeys(classes[i].split("---")[-1] for i in np.argsort(track.activations)[::-1][:6]))[:3]


def track_info(
    tracks: list[Track], classes: list[str], durations: dict[str, float], tempos: Mapping[str, float]
) -> dict[str, dict[str, object]]:
    energy = cluster.energies(tracks)
    return {
        track.path: {
            "artist": track.artist or "",
            "title": track.title or Path(track.path).stem,
            "bpm": round(track.bpm, 1),
            "tempo": tempos.get(track.path),
            "key": track.key,
            "energy": round(float(level), 2),
            "styles": list(track.styles),
            "style_source": track.style_source,
            "heard": heard(track, classes),
            "family": roles.family(track, classes),
            "folder": Path(track.path).parent.name,
            "duration": durations.get(track.path, 0),
        }
        for track, level in zip(tracks, energy)
    }


def known_styles(models_dir: Path) -> list[str]:
    return style_classes(models_dir) if (models_dir / f"{models.EXTRACTOR}.json").exists() else []


def library(config: Config) -> dict[str, object]:
    connection = db.connect(config.database_path)
    tracks = cluster.load_tracks(connection)
    durations = dict(connection.execute("SELECT path, duration FROM analysis WHERE error IS NULL").fetchall())
    built = json.loads(config.playlists_path.read_text()) if config.playlists_path.exists() else UNBUILT_LIBRARY
    marked = built.get("curated_hash") == fingerprint(config.curated_path)
    playlists = {
        **{key: value for key, value in built.items() if key not in ("tempos", "merge_coherence", "curated_hash")},
        "vibes": [vibe if marked else {key: value for key, value in vibe.items() if key not in AUTO} for vibe in built.get("vibes", [])],
    }
    saved = [
        {**run, "folder": "Runs", "description": f"{len(run['tracks'])} tracks, in the order you built them"}
        for run in runs.load(config.runs_path, config.backups_dir)
    ]
    classes = known_styles(config.models_dir)
    families = [roles.family(track, classes) for track in tracks]
    return {
        **playlists,
        "runs": saved,
        "tracks": track_info(tracks, classes, durations, built.get("tempos", {})),
        "families": roles.offered(families),
        "default_family": roles.default_family(families),
    }


def modified(path: Path) -> str | None:
    return stamp(datetime.fromtimestamp(path.stat().st_mtime)) if path.exists() else None


def shown(path: Path) -> str:
    return f"~/{path.relative_to(Path.home())}" if path.is_relative_to(Path.home()) else str(path)


def analysis_failures(connection: sqlite3.Connection) -> list[Json]:
    rows = connection.execute("SELECT path, error FROM analysis WHERE error IS NOT NULL ORDER BY path LIMIT ?", (FAILURES_SHOWN,))
    return [{"path": row["path"], "error": row["error"]} for row in rows]


def library_status(config: Config) -> dict[str, Json]:
    connection = db.connect(config.database_path)
    return {
        **db.counts(connection),
        "playlists": config.playlists_path.exists(),
        "last_export": modified(config.rekordbox_xml_path),
        "rekordbox": shown(config.rekordbox_xml_path),
        "analysis_failures": analysis_failures(connection),
    }


def save(config: Config, vibes: list[Playlist]) -> int:
    curated = cluster.curated_from(vibes)
    save_json(config.curated_path, config.backups_dir, curated)
    playlists = json.loads(config.playlists_path.read_text())
    written(config.playlists_path, json.dumps({**playlists, "vibes": vibes, "curated_hash": fingerprint(config.curated_path)}, indent=1))
    return len(curated)


def window(duration: float, length: Length) -> list[str]:
    if length == "full":
        return []
    start = max(duration * SNIPPET_START, 0) if duration > length * 2 else 0
    return ["-ss", f"{start:.1f}", "-t", str(length)]


def transcode(path: str, duration: float, target: Path, length: Length) -> None:
    with staged(target, ".mp3") as temp:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", *window(duration, length), "-i", path,
             "-vn", "-ac", "2", "-b:a", "160k", "-f", "mp3", str(temp)],
            check=True,
            timeout=TRANSCODE_SECONDS if length != "full" else max(TRANSCODE_SECONDS, duration),
        )


def trim_snippets(folder: Path, kept: Path) -> None:
    with SNIPPET_TRIM:
        clips = [(clip.stat(), clip) for clip in folder.iterdir() if SNIPPET_NAME.fullmatch(clip.name) and clip != kept]
        newest = sorted(clips, key=lambda found: found[0].st_mtime_ns, reverse=True)
        room = SNIPPET_CACHE_BYTES - kept.stat().st_size
        for (_, clip), total in zip(newest, itertools.accumulate(stat.st_size for stat, _ in newest)):
            if total > room:
                clip.unlink(missing_ok=True)


def snippet(config: Config, path: str, duration: float, length: Length = DEFAULT_LENGTH) -> Path:
    config.snippets_dir.mkdir(parents=True, exist_ok=True)
    stat = Path(path).stat()
    target = config.snippets_dir / f"{hashlib.sha1(f'{path}:{stat.st_mtime}:{length}'.encode()).hexdigest()}.mp3"
    if target.exists():
        os.utime(target)
        return target
    transcode(path, duration, target, length)
    trim_snippets(config.snippets_dir, target)
    return target


def playable(config: Config, path: str, duration: float, length: Length) -> tuple[Path, str]:
    native = BROWSER_TYPES.get(Path(path).suffix.lower())
    if length == "full" and native:
        return Path(path), native
    return snippet(config, path, duration, length), "audio/mpeg"


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header or "")
    if not match or not (match[1] or match[2]):
        return None
    start = int(match[1]) if match[1] else max(size - int(match[2]), 0)
    end = min(int(match[2]) if match[1] and match[2] else size - 1, size - 1)
    return (start, end) if start <= end else None


def read_document(path: Path) -> dict[str, Json] | None:
    try:
        document = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    return document if isinstance(document, dict) else None


def summary(mix_id: str, document: dict[str, Json]) -> dict[str, Json]:
    report = document.get("report")
    tracks = document.get("tracks")
    return {
        "id": mix_id,
        "name": document.get("name") or mix_id,
        "created": document.get("created"),
        "seconds": document.get("seconds"),
        "tracks": len(tracks) if isinstance(tracks, list) else 0,
        "clipped": outputs.clipped(report),
        "file": document.get("file"),
    }


def mix_list(mixes_dir: Path) -> list[dict[str, Json]]:
    documents = {path.parent.name: read_document(path) for path in mixes_dir.glob("*/mix.json") if MIX_ID.fullmatch(path.parent.name)}
    summaries = [summary(mix_id, document) for mix_id, document in documents.items() if document is not None]
    return sorted(summaries, key=lambda item: (str(item["created"] or ""), str(item["id"])), reverse=True)


def locate(mixes_dir: Path, mix_id: str, name: str) -> Path | HTTPStatus:
    if not MIX_ID.fullmatch(mix_id):
        return HTTPStatus.BAD_REQUEST
    path = mixes_dir / mix_id / name
    return path if path.is_file() else HTTPStatus.NOT_FOUND


def deletable(mixes_dir: Path, mix_id: object) -> Path | HTTPStatus:
    if not isinstance(mix_id, str) or not MIX_ID.fullmatch(mix_id):
        return HTTPStatus.BAD_REQUEST
    folder = outputs.folder_named(mixes_dir, mix_id)
    if folder is not None and outputs.being_made(folder):
        return HTTPStatus.CONFLICT
    if folder is None or not (folder / outputs.DOCUMENT).is_file():
        return HTTPStatus.NOT_FOUND
    return folder


def fits(kind: object, value: object) -> bool:
    if get_origin(kind) is Literal:
        return value in get_args(kind)
    if get_origin(kind) in (Union, types.UnionType):
        return any(fits(option, value) for option in get_args(kind))
    return TYPE_CHECKS.get(kind, lambda _: False)(value)


def option_problem(name: str, value: object, kind: object) -> str | None:
    if not fits(kind, value):
        return f"{name} can't be {json.dumps(value)}"
    check, message = OPTION_RULES.get(name, (lambda _: True, ""))
    return None if check(value) else message


def option_errors(payload: Json) -> list[str]:
    if not isinstance(payload, dict):
        return ["send the mix options as a JSON object"]
    hints = get_type_hints(MixOptions)
    unknown = [f"unknown option {name}" for name in payload if name not in hints]
    problems = (option_problem(name, value, hints[name]) for name, value in payload.items() if name in hints)
    return unknown + [problem for problem in problems if problem]


@dataclass(frozen=True)
class Job:
    state: JobState = "idle"
    stage: str = ""
    share: float = 0.0
    mix: str | None = None
    error: str | None = None
    kind: JobKind = "mix"


def generate_mix(config: Config, options: MixOptions, progress: Progress) -> Path:
    from crate.mix.generate import generate

    return generate(config, options, progress)


def prepare_family(config: Config, family: str | None, progress: Progress) -> str:
    from crate.mix.generate import prepare, tally, tally_line

    return tally_line(tally(prepare(config, family, None, progress)))


def family_of(payload: Json) -> str | None:
    family = payload.get("family") if isinstance(payload, dict) else None
    return family if isinstance(family, str) else None


def prepare_problem(payload: Json) -> str | None:
    if not isinstance(payload, dict):
        return "send the family to prepare as a JSON object"
    return option_problem("family", payload.get("family"), get_type_hints(MixOptions)["family"])


class Cancelled(Exception):
    pass


class Jobs:
    def __init__(self, runner: Runner = generate_mix, preparer: Preparer = prepare_family) -> None:
        self.runner = runner
        self.preparer = preparer
        self.lock = threading.Lock()
        self.job = Job()
        self.cancelled = threading.Event()
        self.halted = threading.Event()
        self.worker: threading.Thread | None = None

    def status(self) -> Job:
        with self.lock:
            return self.job

    def update(self, change: Callable[[Job], Job]) -> None:
        with self.lock:
            self.job = change(self.job)

    def start(self, config: Config, options: MixOptions) -> Job | None:
        return self.begin("mix", lambda progress: Job("done", "done", 1.0, Path(self.runner(config, options, progress)).name))

    def prepare(self, config: Config, family: str | None) -> Job | None:
        return self.begin("prepare", lambda progress: Job("done", self.preparer(config, family, progress), 1.0, kind="prepare"))

    def begin(self, kind: JobKind, task: Task) -> Job | None:
        with self.lock:
            if self.job.state == "running":
                return None
            self.halted.clear()
            self.job = Job("running", "starting", kind=kind)
            started = self.job
            self.worker = threading.Thread(target=self.work, args=(task,), name="mix-job", daemon=True)
        self.worker.start()
        return started

    def progress(self, stage: str, share: float) -> None:
        if stage != "done" and (self.cancelled.is_set() or self.halted.is_set()):
            raise Cancelled(STOPPED)
        level = round(min(max(float(share), 0.0), 1.0), 3)
        self.update(lambda job: replace(job, stage=stage, share=level) if job.state == "running" else job)

    def halt(self) -> Job:
        with self.lock:
            if self.job.state == "running":
                self.halted.set()
                self.job = replace(self.job, stage=STOPPING)
            return self.job

    def stop(self) -> None:
        self.cancelled.set()
        with self.lock:
            worker = self.worker
        if worker is not None:
            worker.join()

    def work(self, task: Task) -> None:
        try:
            finished = task(self.progress)
        except Cancelled:
            self.update(self.interrupted)
            return
        except Exception as error:
            traceback.print_exc()
            message = str(error) or type(error).__name__
            self.update(lambda job: replace(job, state="failed", error=message))
            return
        self.update(lambda _: finished)

    def interrupted(self, job: Job) -> Job:
        return replace(job, state="failed", error=STOPPED) if self.cancelled.is_set() else replace(job, state="stopped")


class Handler(BaseHTTPRequestHandler):
    def __init__(
        self,
        config: Config,
        jobs: Jobs,
        pipeline: Pipeline,
        helpers: setup.Helpers,
        usb: sticks.Sticks,
        beats: Resuming,
        phone: remote.Remote,
        request: socket.socket,
        client_address: tuple[str, int],
        server: socketserver.BaseServer,
    ) -> None:
        self.config = config
        self.jobs = jobs
        self.pipeline = pipeline
        self.helpers = helpers
        self.usb = usb
        self.beats = beats
        self.phone = phone
        super().__init__(request, client_address, server)

    def log_message(self, format: str, *args: object) -> None:
        return None

    def send_headers(self, status: HTTPStatus, content_type: str, length: int, headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()

    def send_body(self, body: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK, headers: dict[str, str] | None = None) -> None:
        self.send_headers(status, content_type, len(body), headers)
        self.wfile.write(body)

    def send_json(self, payload: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        self.send_body(json.dumps(payload).encode(), "application/json", status)

    def send_failure(self, status: HTTPStatus) -> None:
        self.send_json({"error": FAILURES[status]}, status)

    def send_file(self, path: Path, content_type: str, headers: dict[str, str] | None = None) -> None:
        size = path.stat().st_size
        requested = byte_range(self.headers.get("Range"), size)
        start, end = requested or (0, size - 1)
        ranged = {"Content-Range": f"bytes {start}-{end}/{size}"} if requested else {}
        status = HTTPStatus.PARTIAL_CONTENT if requested else HTTPStatus.OK
        self.send_headers(status, content_type, end - start + 1, {"Accept-Ranges": "bytes", **ranged, **(headers or {})})
        if end >= start:
            with path.open("rb") as handle, contextlib.suppress(ConnectionError):
                self.connection.sendfile(handle, start, end - start + 1)

    def addressed_here(self) -> bool:
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in {f"{name}:{port}" for name in LOCAL_NAMES}

    def parse_request(self) -> bool:
        if not super().parse_request():
            return False
        if self.addressed_here():
            return True
        self.send_failure(HTTPStatus.FORBIDDEN)
        return False

    def do_GET(self) -> None:
        url = urllib.parse.urlparse(self.path)
        routes = {
            "/": self.send_ui,
            "/api/library": lambda: self.send_json(library(self.config)),
            "/snippet": lambda: self.send_snippet(urllib.parse.parse_qs(url.query, keep_blank_values=True)),
            "/api/next": lambda: self.send_next(urllib.parse.parse_qs(url.query)),
            "/api/mixes": lambda: self.send_json(mix_list(self.config.mixes_dir)),
            "/api/mixes/job": lambda: self.send_json(encode(self.jobs.status())),
            "/api/settings": lambda: self.send_json(settings.load(self.config.settings_path)),
            "/api/deck": lambda: self.send_json(deck.load(self.config.deck_path)),
            "/api/setup": self.send_setup,
            "/api/pipeline": lambda: self.send_json(encode(self.pipeline.status())),
            "/api/status": lambda: self.send_json(library_status(self.config)),
            "/api/usb": lambda: self.send_json(self.usb.status(self.config)),
            "/api/grids": lambda: self.send_json({**encode(self.beats.job.status()), "waiting": grids.waiting(self.config)}),
            "/api/version": lambda: self.send_json({"version": release_version(metadata.version("crate"))}),
            "/api/remote": lambda: self.send_json(self.phone.summary()),
            "/api/remote/commands": self.send_remote_commands,
            "/api/resort": lambda: self.send_json({"undo": resort.undo_point(self.config)}),
        }
        patterns = {
            r"/api/mixes/([^/]+)": lambda found: self.send_document(found[1]),
            r"/mixes/([^/]+)/([^/]+)": lambda found: self.send_mix_file(found[1], found[2]),
            r"/assets/([^/]+)": lambda found: self.send_web(("assets", found[1]), IMMUTABLE),
            r"/([^/]+)": lambda found: self.send_web((found[1],), "no-cache"),
        }
        matched = [partial(handler, found) for pattern, handler in patterns.items() for found in [re.fullmatch(pattern, url.path)] if found]
        routes.get(url.path, matched[0] if matched else lambda: self.send_failure(HTTPStatus.NOT_FOUND))()

    def send_ui(self) -> None:
        if not (self.config.web_root / "index.html").is_file():
            self.send_body(UNBUILT, "text/html; charset=utf-8", HTTPStatus.SERVICE_UNAVAILABLE)
            return
        self.send_web(("index.html",), "no-cache")

    def send_web(self, parts: tuple[str, ...], cache: str) -> None:
        target = self.config.web_root.joinpath(*parts)
        servable = all(WEB_NAME.fullmatch(part) for part in parts) and target.suffix in WEB_TYPES and target.is_file()
        if not servable:
            self.send_failure(HTTPStatus.NOT_FOUND)
            return
        self.send_file(target, WEB_TYPES[target.suffix], {"Cache-Control": cache})

    def setup_status(self) -> setup.Status:
        return setup.status(self.config, self.helpers.downloads.status())

    def send_setup(self, status: HTTPStatus = HTTPStatus.OK) -> None:
        self.send_json(self.setup_status(), status)

    def send_next(self, query: dict[str, list[str]]) -> None:
        path = query.get("path", [""])[0]
        library = suggest.load(self.config)
        if path not in library.positions:
            self.send_json({"error": "unknown track"}, HTTPStatus.NOT_FOUND)
            return
        self.send_json({"path": path, "suggestions": suggest.suggestions(library, path, leaving_out=frozenset(query.get("run", [])))})

    def send_snippet(self, query: dict[str, list[str]]) -> None:
        path = query.get("path", [""])[0]
        length = LENGTHS.get(query.get("length", [str(DEFAULT_LENGTH)])[0])
        if length is None:
            self.send_json({"error": f"length must be one of {', '.join(LENGTHS)}"}, HTTPStatus.BAD_REQUEST)
            return
        row = db.connect(self.config.database_path).execute(
            "SELECT a.duration FROM tracks t JOIN analysis a ON a.path = t.path WHERE t.path = ?", (path,)
        ).fetchone()
        if row is None:
            self.send_json({"error": "unknown track"}, HTTPStatus.NOT_FOUND)
            return
        try:
            target, content_type = playable(self.config, path, row["duration"] or 0, length)
        except (subprocess.SubprocessError, OSError) as error:
            self.send_json({"error": ffmpeg.explained(error)}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        self.send_file(target, content_type)

    def send_remote_commands(self) -> None:
        if not self.phone.on:
            self.send_failure(HTTPStatus.NOT_FOUND)
            return
        commands = self.phone.relay.take(remote.WAIT_SECONDS)
        self.send_json({"commands": commands, **self.phone.summary()})

    def switch_remote(self, payload: Json) -> None:
        wanted = payload.get("on") if isinstance(payload, dict) else None
        if not isinstance(wanted, bool):
            self.send_json({"error": "on must be true or false"}, HTTPStatus.BAD_REQUEST)
            return
        if not wanted:
            self.phone.turn_off()
            settings.update(self.config.settings_path, {"phone": False})
            self.send_json(self.phone.summary())
            return
        try:
            self.phone.turn_on()
        except OSError as error:
            self.send_json({"error": remote.not_started(self.phone.port, error)}, HTTPStatus.CONFLICT)
            return
        settings.update(self.config.settings_path, {"phone": True})
        self.send_json(self.phone.summary())

    def save_remote_state(self, payload: Json) -> None:
        state = remote.desktop_state(payload)
        if not self.phone.on or state is None:
            self.send_json({"error": "the phone remote is off, or that isn't a state"}, HTTPStatus.BAD_REQUEST)
            return
        self.phone.relay.report(state)
        self.send_json({"sent": True})

    def send_document(self, mix_id: str) -> None:
        found = locate(self.config.mixes_dir, mix_id, "mix.json")
        document = read_document(found) if isinstance(found, Path) else None
        if document is None:
            self.send_failure(found if isinstance(found, HTTPStatus) else HTTPStatus.NOT_FOUND)
            return
        self.send_json({**document, "folder": str(found.parent), "clipped": outputs.clipped(document.get("report"))})

    def send_mix_file(self, mix_id: str, name: str) -> None:
        found = locate(self.config.mixes_dir, mix_id, name) if name in MIX_FILES else HTTPStatus.NOT_FOUND
        if isinstance(found, HTTPStatus):
            self.send_failure(found)
            return
        self.send_file(found, MIX_FILES[name])

    def start_mix(self, payload: Json) -> None:
        problems = option_errors(payload)
        if problems:
            self.send_json({"error": "; ".join(problems)}, HTTPStatus.BAD_REQUEST)
            return
        started = self.jobs.start(self.config, decode(MixOptions, payload))
        self.send_json(encode(started or self.jobs.status()), HTTPStatus.CONFLICT if started is None else HTTPStatus.ACCEPTED)

    def prepare_mixes(self, payload: Json) -> None:
        problem = prepare_problem(payload)
        if problem:
            self.send_json({"error": problem}, HTTPStatus.BAD_REQUEST)
            return
        started = self.jobs.prepare(self.config, family_of(payload))
        self.send_json(encode(started or self.jobs.status()), HTTPStatus.CONFLICT if started is None else HTTPStatus.ACCEPTED)

    def delete_mix(self, payload: Json) -> None:
        found = deletable(self.config.mixes_dir, payload.get("id") if isinstance(payload, dict) else None)
        if isinstance(found, HTTPStatus):
            self.send_json({"error": UNDELETABLE[found]}, found)
            return
        try:
            setup.move_to_bin(self.helpers.run, found)
        except (setup.CommandFailed, subprocess.SubprocessError, OSError) as error:
            self.send_json({"error": f"couldn't move it to the Bin: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        self.send_json({"deleted": found.name, "mixes": mix_list(self.config.mixes_dir)})

    def start_usb(self, payload: Json) -> None:
        asked = sticks.request_from(payload)
        if isinstance(asked, str):
            self.send_json({"error": asked}, HTTPStatus.BAD_REQUEST)
            return
        target = self.usb.find(asked.target)
        if target is None:
            self.send_json({"error": sticks.NOT_PLUGGED_IN}, HTTPStatus.NOT_FOUND)
            return
        with STARTING:
            updating = self.pipeline.status().state == "running"
            started = None if updating else self.usb.start(self.config, target, asked.format, asked.check, asked.prune, asked.stick)
        if updating:
            self.send_json({"error": UPDATING}, HTTPStatus.CONFLICT)
            return
        self.send_json(encode(started or self.usb.current()), HTTPStatus.CONFLICT if started is None else HTTPStatus.ACCEPTED)

    def eject_stick(self, payload: Json) -> None:
        target = self.usb.find(payload.get("target") if isinstance(payload, dict) else None)
        if target is None:
            self.send_json({"error": sticks.NOT_PLUGGED_IN}, HTTPStatus.NOT_FOUND)
            return
        if self.usb.busy_with(target):
            self.send_json({"error": "wait until the stick has been written before ejecting it"}, HTTPStatus.CONFLICT)
            return
        try:
            sticks.eject(self.helpers.run, target)
        except (setup.CommandFailed, subprocess.SubprocessError, OSError) as error:
            self.send_json({"error": f"couldn't eject it: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        self.send_json({"ejected": str(target)})

    def save_runs(self, payload: Json) -> None:
        merged = runs.update(self.config.runs_path, self.config.backups_dir, payload["runs"], payload.get("deleted", []))
        self.send_json({"saved": len(merged), "runs": merged})

    def save_settings(self, payload: Json) -> None:
        problems = settings.problems(payload)
        if problems:
            self.send_json({"error": "; ".join(problems)}, HTTPStatus.BAD_REQUEST)
            return
        self.send_json(settings.update(self.config.settings_path, payload))

    def save_deck(self, payload: Json) -> None:
        if deck.clearing(payload):
            deck.forget(self.config.deck_path)
            self.send_json(None)
            return
        problems = deck.problems(payload)
        if problems:
            self.send_json({"error": "; ".join(problems)}, HTTPStatus.BAD_REQUEST)
            return
        self.send_json(deck.save(self.config.deck_path, payload))

    def save_roots(self, payload: Json) -> None:
        problems = setup.root_problems(payload, settings.load(self.config.settings_path).get("roots"))
        if problems:
            self.send_json({"error": "; ".join(problems)}, HTTPStatus.BAD_REQUEST)
            return
        setup.save_roots(self.config, payload["roots"])
        self.send_setup()

    def save_token(self, payload: Json) -> None:
        token = setup.token_in(payload)
        if token is None:
            self.send_json({"error": setup.NOT_A_TOKEN}, HTTPStatus.BAD_REQUEST)
            return
        verdict = self.helpers.check_token(token)
        if verdict == "rejected":
            self.send_json({"error": setup.REJECTED}, HTTPStatus.BAD_REQUEST)
            return
        discogs.save_token(self.config.discogs_token, token)
        settings.update(self.config.settings_path, {"discogs": True})
        self.send_json({**self.setup_status(), **setup.WARNINGS.get(verdict, {})})

    def download_models(self, payload: Json) -> None:
        started = self.helpers.downloads.start(self.config.models_dir)
        self.send_setup(HTTPStatus.CONFLICT if started is None else HTTPStatus.ACCEPTED)

    def pick_folder(self, payload: Json) -> None:
        try:
            picked = setup.pick_folder(self.helpers.run)
        except (setup.CommandFailed, OSError) as error:
            self.send_json({"error": f"couldn't show the folder chooser: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        self.send_json(picked)

    def reveal(self, payload: Json) -> None:
        path = setup.known_path(self.config, payload)
        if path is None:
            self.send_json({"error": "unknown path"}, HTTPStatus.NOT_FOUND)
            return
        try:
            setup.reveal(self.helpers.run, path)
        except (setup.CommandFailed, subprocess.SubprocessError, OSError) as error:
            self.send_json({"error": f"couldn't show it in Finder: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        self.send_json({"revealed": path})

    def start_pipeline(self, payload: Json) -> None:
        steps, retry = (payload.get("steps"), payload.get("retry", False)) if isinstance(payload, dict) else (None, False)
        try:
            with STARTING:
                self.pipeline.check(steps, retry)
                stick = self.usb.current()
                if stick.state != "running" and self.pipeline.status().state != "running":
                    self.beats.pause()
                started = None if stick.state == "running" else self.pipeline.start(steps, retry)
        except InvalidSteps as error:
            self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if stick.state == "running":
            self.send_json({"error": stick_busy(stick)}, HTTPStatus.CONFLICT)
            return
        if started is None:
            self.send_json(encode(self.pipeline.status()), HTTPStatus.CONFLICT)
            return
        self.usb.outdate()
        self.send_json(encode(started), HTTPStatus.ACCEPTED)

    def save_crates(self, payload: Json) -> None:
        with STARTING:
            saved = save(self.config, payload["vibes"])
        self.send_json({"saved": saved})

    def preview_resort(self, _: Json) -> None:
        try:
            found = resort.preview(self.config)
        except resort.Refused as refused:
            self.send_json({"error": str(refused)}, HTTPStatus.CONFLICT)
            return
        self.send_json(found)

    def apply_resort(self, payload: Json) -> None:
        asked = resort.request_from(payload)
        if isinstance(asked, str):
            self.send_json({"error": asked}, HTTPStatus.BAD_REQUEST)
            return
        self.resorted(lambda: resort.apply(self.config, *asked))

    def undo_resort(self, _: Json) -> None:
        if not self.config.resort_path.exists():
            self.send_json({"error": resort.NOTHING_TO_UNDO}, HTTPStatus.NOT_FOUND)
            return
        self.resorted(lambda: resort.undo(self.config))

    def resorted(self, change: Callable[[], int]) -> None:
        with STARTING:
            stick = self.usb.current()
            busy = UPDATING if self.pipeline.status().state == "running" else stick_busy(stick) if stick.state == "running" else None
            try:
                saved = change() if busy is None else 0
            except resort.Refused as refused:
                busy = str(refused)
        if busy is not None:
            self.send_json({"error": busy}, HTTPStatus.CONFLICT)
            return
        self.usb.outdate()
        self.send_json({"saved": saved})

    def stop_pipeline(self, _: Json) -> None:
        self.pipeline.stop()
        self.send_json(encode(self.pipeline.status()))

    def start_grids(self, _: Json) -> None:
        with STARTING:
            updating = self.pipeline.status().state == "running"
            started = None if updating else self.beats.job.start([GRIDS])
        if updating:
            self.send_json({"error": UPDATING}, HTTPStatus.CONFLICT)
            return
        self.send_json(encode(started or self.beats.job.status()), HTTPStatus.CONFLICT if started is None else HTTPStatus.ACCEPTED)

    def stop_grids(self, _: Json) -> None:
        self.beats.job.stop()
        self.send_json(encode(self.beats.job.status()))

    def do_POST(self) -> None:
        routes: dict[str, Callable[[Json], None]] = {
            "/api/save": self.save_crates,
            "/api/resort": self.preview_resort,
            "/api/resort/apply": self.apply_resort,
            "/api/resort/undo": self.undo_resort,
            "/api/runs": self.save_runs,
            "/api/mixes": self.start_mix,
            "/api/mixes/delete": self.delete_mix,
            "/api/mixes/stop": lambda _: self.send_json(encode(self.jobs.halt())),
            "/api/mixes/prepare": self.prepare_mixes,
            "/api/settings": self.save_settings,
            "/api/deck": self.save_deck,
            "/api/setup/roots": self.save_roots,
            "/api/setup/discogs": self.save_token,
            "/api/setup/models": self.download_models,
            "/api/pick-folder": self.pick_folder,
            "/api/reveal": self.reveal,
            "/api/pipeline": self.start_pipeline,
            "/api/pipeline/stop": self.stop_pipeline,
            "/api/grids": self.start_grids,
            "/api/grids/stop": self.stop_grids,
            "/api/usb": self.start_usb,
            "/api/usb/stop": lambda payload: self.send_json(encode(self.usb.halt())),
            "/api/usb/eject": self.eject_stick,
            "/api/remote": self.switch_remote,
            "/api/remote/forget": lambda _: (self.phone.forget(), self.send_json(self.phone.summary())),
            "/api/remote/state": self.save_remote_state,
        }
        if self.path not in routes:
            self.send_failure(HTTPStatus.NOT_FOUND)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json({"error": "send JSON"}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
            return
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        except ValueError:
            self.send_json({"error": "send a JSON body"}, HTTPStatus.BAD_REQUEST)
            return
        routes[self.path](payload)


def server(
    config: Config,
    port: int,
    jobs: Jobs,
    pipeline: Pipeline,
    helpers: setup.Helpers | None = None,
    usb: sticks.Sticks | None = None,
    beats: Resuming | None = None,
    phone: remote.Remote | None = None,
) -> ThreadingHTTPServer:
    handler = partial(
        Handler,
        config,
        jobs,
        pipeline,
        helpers or setup.Helpers(),
        usb or sticks.Sticks(),
        beats or Resuming(Pipeline(plan=BEAT_GRIDS)),
        phone or phone_remote(config),
    )
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


class PortInUse(Exception):
    pass


def bound(
    config: Config, port: int, jobs: Jobs, pipeline: Pipeline, usb: sticks.Sticks, beats: Resuming, phone: remote.Remote
) -> ThreadingHTTPServer:
    try:
        return server(config, port, jobs, pipeline, usb=usb, beats=beats, phone=phone)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        raise PortInUse from error


def tell(message: str) -> None:
    with contextlib.suppress(BrokenPipeError):
        print(message, flush=True)


def stop_at_end_of(stream: int, running: ThreadingHTTPServer) -> None:
    while os.read(stream, 4096):
        pass
    running.shutdown()


def wind_down(jobs: Jobs, pipeline: Pipeline, usb: sticks.Sticks, beats: Resuming) -> None:
    if pipeline.status().state == "running":
        tell("Stopping the pipeline…")
    pipeline.stop()
    if beats.job.status().state == "running":
        tell("Stopping the beat grids; the next run carries on from here…")
    beats.job.stop()
    if jobs.status().state == "running":
        tell("Stopping the mix being made…")
    jobs.stop()
    if usb.current().state == "running":
        tell("Stopping the stick being written, once the tracks already converting finish…")
    usb.stop()


def stop_on_signals(running: ThreadingHTTPServer) -> None:
    def stop(signum: int, frame: types.FrameType | None) -> None:
        threading.Thread(target=running.shutdown, name="stop-on-signal", daemon=True).start()

    if threading.current_thread() is threading.main_thread():
        for number in (signal.SIGINT, signal.SIGTERM):
            signal.signal(number, stop)


def phone_remote(config: Config) -> remote.Remote:
    pairing = remote.Pairing(config.home / "remote.json", lambda code: tell(f"Phone remote: new pairing code {code}"))
    return remote.Remote(remote.Relay(), pairing, remote.chosen_port(), lambda: mix_list(config.mixes_dir))


def start_phone_remote(phone: remote.Remote, config: Config) -> None:
    if not settings.load(config.settings_path).get("phone", False):
        return
    try:
        phone.turn_on()
    except OSError as error:
        tell(f"Phone remote didn't start: {remote.not_started(phone.port, error)}")
        return
    tell(f"Phone remote: open {' or '.join(phone.urls())} on your phone and enter {phone.pairing.code}")


def serve(
    config: Config, port: int, stop_with: int | None = None, jobs: Jobs | None = None, pipeline: Pipeline | None = None
) -> None:
    mixing = jobs or Jobs()
    beats = Resuming(Pipeline(plan=BEAT_GRIDS))
    steps = pipeline or Pipeline(then=beats.resume)
    writing = sticks.Sticks()
    phone = phone_remote(config)
    start_phone_remote(phone, config)
    running = bound(config, port, mixing, steps, writing, beats, phone)
    stop_on_signals(running)
    if stop_with is not None:
        threading.Thread(target=stop_at_end_of, args=(stop_with, running), name="stop-with-input", daemon=True).start()
    print(f"Review page: http://127.0.0.1:{running.server_port}/  (Ctrl+C to stop)", flush=True)
    running.serve_forever()
    running.server_close()
    phone.turn_off()
    wind_down(mixing, steps, writing, beats)
