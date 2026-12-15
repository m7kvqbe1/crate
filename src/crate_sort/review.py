import hashlib
import json
import re
import subprocess
import urllib.parse
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path

import numpy as np

from crate_sort import cluster, db, runs, suggest
from crate_sort.analyse import style_classes
from crate_sort.cluster import Curated, Playlist, Track
from crate_sort.config import Config

SNIPPET_SECONDS = 30
SNIPPET_START = 0.35


def track_info(tracks: list[Track], classes: list[str], durations: dict[str, float]) -> dict[str, dict[str, object]]:
    energy = cluster.energies(tracks)
    return {
        track.path: {
            "artist": track.artist or "",
            "title": track.title or Path(track.path).stem,
            "bpm": round(track.bpm, 1),
            "key": track.key,
            "energy": round(float(level), 2),
            "styles": list(track.styles),
            "heard": [classes[i].split("---")[-1] for i in np.argsort(track.activations)[::-1][:3]],
            "folder": Path(track.path).parent.name,
            "duration": durations.get(track.path, 0),
        }
        for track, level in zip(tracks, energy)
    }


def library(config: Config) -> dict[str, object]:
    connection = db.connect(config.database_path)
    tracks = cluster.load_tracks(connection)
    durations = dict(connection.execute("SELECT path, duration FROM analysis WHERE error IS NULL").fetchall())
    playlists = json.loads(config.playlists_path.read_text())
    saved = [
        {**run, "folder": "Runs", "description": f"{len(run['tracks'])} tracks, in the order you built them"}
        for run in runs.load(config.runs_path)
    ]
    return {**playlists, "runs": saved, "tracks": track_info(tracks, style_classes(config.models_dir), durations)}


def curated_from(vibes: list[Playlist]) -> list[Curated]:
    return [
        {"name": vibe["name"].strip(), "folder": vibe["folder"].strip() or "Unfiled", "tracks": vibe["tracks"]}
        for vibe in vibes
        if vibe.get("id") != "unsorted" and vibe["tracks"] and vibe["name"].strip()
    ]


def save(config: Config, vibes: list[Playlist]) -> int:
    curated = curated_from(vibes)
    config.curated_path.write_text(json.dumps(curated, indent=1))
    playlists = json.loads(config.playlists_path.read_text())
    config.playlists_path.write_text(json.dumps({**playlists, "vibes": vibes}, indent=1))
    return len(curated)


def snippet(config: Config, path: str, duration: float) -> Path:
    config.snippets_dir.mkdir(parents=True, exist_ok=True)
    stat = Path(path).stat()
    target = config.snippets_dir / f"{hashlib.sha1(f'{path}:{stat.st_mtime}'.encode()).hexdigest()}.mp3"
    if not target.exists():
        start = max(duration * SNIPPET_START, 0) if duration > SNIPPET_SECONDS * 2 else 0
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.1f}", "-t", str(SNIPPET_SECONDS), "-i", path,
             "-vn", "-ac", "2", "-b:a", "160k", "-f", "mp3", str(target)],
            check=True,
            timeout=60,
        )
    return target


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header or "")
    if not match or not (match[1] or match[2]):
        return None
    start = int(match[1]) if match[1] else max(size - int(match[2]), 0)
    end = min(int(match[2]) if match[1] and match[2] else size - 1, size - 1)
    return (start, end) if start <= end else None


class Handler(BaseHTTPRequestHandler):
    def __init__(self, config: Config, *args, **kwargs) -> None:
        self.config = config
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: object) -> None:
        return None

    def send_body(self, body: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK, headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, payload: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        self.send_body(json.dumps(payload).encode(), "application/json", status)

    def do_GET(self) -> None:
        url = urllib.parse.urlparse(self.path)
        routes = {
            "/": lambda: self.send_body(resources.files("crate_sort").joinpath("review.html").read_bytes(), "text/html; charset=utf-8"),
            "/api/library": lambda: self.send_json(library(self.config)),
            "/snippet": lambda: self.send_snippet(urllib.parse.parse_qs(url.query).get("path", [""])[0]),
            "/api/next": lambda: self.send_next(urllib.parse.parse_qs(url.query).get("path", [""])[0]),
        }
        routes.get(url.path, lambda: self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND))()

    def send_next(self, path: str) -> None:
        library = suggest.load(self.config)
        if path not in library.positions:
            self.send_json({"error": "unknown track"}, HTTPStatus.NOT_FOUND)
            return
        self.send_json({"path": path, "suggestions": suggest.suggestions(library, path)})

    def send_snippet(self, path: str) -> None:
        row = db.connect(self.config.database_path).execute(
            "SELECT a.duration FROM tracks t JOIN analysis a ON a.path = t.path WHERE t.path = ?", (path,)
        ).fetchone()
        if row is None:
            self.send_json({"error": "unknown track"}, HTTPStatus.NOT_FOUND)
            return
        try:
            body = snippet(self.config, path, row["duration"] or 0).read_bytes()
        except (subprocess.SubprocessError, OSError) as error:
            self.send_json({"error": str(error)}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        requested = byte_range(self.headers.get("Range"), len(body))
        if requested is None:
            self.send_body(body, "audio/mpeg", headers={"Accept-Ranges": "bytes"})
            return
        start, end = requested
        self.send_body(
            body[start : end + 1],
            "audio/mpeg",
            HTTPStatus.PARTIAL_CONTENT,
            {"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{len(body)}"},
        )

    def do_POST(self) -> None:
        routes = {
            "/api/save": lambda payload: save(self.config, payload["vibes"]),
            "/api/runs": lambda payload: runs.save(self.config.runs_path, payload["runs"]),
        }
        if self.path not in routes:
            self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        self.send_json({"saved": routes[self.path](payload)})


def serve(config: Config, port: int) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, config))
    print(f"Review page: http://127.0.0.1:{port}/  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
