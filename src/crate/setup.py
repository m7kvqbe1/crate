import os
import re
import sqlite3
import subprocess
import threading
import traceback
from collections.abc import Callable
from contextlib import closing
from dataclasses import asdict, dataclass, field, replace
from functools import partial
from pathlib import Path
from typing import Literal, TypedDict

from crate import analyse, db, discogs, ffmpeg, models, settings
from crate.config import Config, roots_from
from crate.mix import grid, render

MASK = "••••"
SHOWN = 4
ROOTS_SHAPE = 'send the music folders as {"roots": [...]}'
TOO_MANY_ROOTS = f"Crate can use up to {settings.MAX_ROOTS} music folders"
TOKEN = re.compile(r"[!-~]+")
NOT_A_TOKEN = "that doesn't look like a Discogs token"
REJECTED = "Discogs didn't accept that token"
WARNINGS: dict[discogs.Verdict, dict[str, str]] = {
    "unchecked": {"warning": "Couldn't reach Discogs to check the token, so it was saved unchecked"},
}
CHOOSE_FOLDER = ["osascript", "-e", 'POSIX path of (choose folder with prompt "Choose a music folder")']
CHOOSER_SECONDS = 300
CANCELLED = "(-128)"
REVEAL_SECONDS = 10
TRASH = "/usr/bin/trash"
TRASH_SECONDS = 30
TRASH_REASON = re.compile(r'Code=-?\d+ "([^"]+)"')

JobState = Literal["idle", "running", "done", "failed"]
Fetch = Callable[[Path, str], Path]
Run = Callable[[list[str], float], subprocess.CompletedProcess[str]]
FETCHERS: dict[str, Callable[[Path], Path]] = {models.BEATS: grid.ensure_checkpoint, models.VOCALS: render.ensure_vocal_model}


class CommandFailed(Exception):
    pass


class Folder(TypedDict):
    path: str
    exists: bool
    tracks: int


class Token(TypedDict):
    configured: bool
    masked: str | None


class ModelFile(TypedDict):
    name: str
    present: bool
    bytes: int | None


class ModelStatus(TypedDict):
    ready: bool
    analysis_ready: bool
    files: list[ModelFile]
    job: dict[str, object]


class Ffmpeg(TypedDict):
    ready: bool
    missing: list[str]
    message: str


class Library(TypedDict):
    tracks: int
    analysed: int
    playlists: bool


class Status(TypedDict):
    roots: list[Folder]
    discogs: Token
    models: ModelStatus
    ffmpeg: Ffmpeg
    library: Library
    first_run: bool


@dataclass(frozen=True)
class Download:
    state: JobState = "idle"
    done: int = 0
    total: int = 0
    current: str | None = None
    error: str | None = None


def download(models_dir: Path, name: str) -> Path:
    return FETCHERS[name](models_dir) if name in FETCHERS else analyse.download(models_dir, name)


class Downloads:
    def __init__(self, fetch: Fetch = download) -> None:
        self.fetch = fetch
        self.lock = threading.Lock()
        self.job = Download()

    def status(self) -> Download:
        with self.lock:
            return self.job

    def update(self, change: Callable[[Download], Download]) -> None:
        with self.lock:
            self.job = change(self.job)

    def start(self, models_dir: Path) -> Download | None:
        names = models.missing(models_dir)
        with self.lock:
            if self.job.state == "running":
                return None
            self.job = Download("running", 0, len(names), names[0]) if names else Download("done")
            started = self.job
        if names:
            threading.Thread(target=self.work, args=(models_dir, names), name="model-download", daemon=True).start()
        return started

    def work(self, models_dir: Path, names: list[str]) -> None:
        try:
            for index, name in enumerate(names):
                self.update(partial(replace, done=index, current=name))
                self.fetch(models_dir, name)
        except Exception as error:
            traceback.print_exc()
            self.update(partial(replace, state="failed", error=str(error) or type(error).__name__))
            return
        self.update(lambda _: Download("done", len(names), len(names)))


def run(command: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)


@dataclass(frozen=True)
class Helpers:
    downloads: Downloads = field(default_factory=Downloads)
    check_token: Callable[[str], discogs.Verdict] = discogs.check_token
    run: Run = run


def failure(finished: subprocess.CompletedProcess[str]) -> CommandFailed:
    return CommandFailed(finished.stderr.strip() or f"{finished.args[0]} stopped with exit code {finished.returncode}")


def pick_folder(run: Run) -> dict[str, str | bool]:
    try:
        finished = run(CHOOSE_FOLDER, CHOOSER_SECONDS)
    except subprocess.TimeoutExpired:
        return {"cancelled": True}
    if finished.returncode == 0:
        return {"path": str(Path(finished.stdout.removesuffix("\n")))}
    if CANCELLED in finished.stderr:
        return {"cancelled": True}
    raise failure(finished)


def known_track(database_path: Path, path: str) -> bool:
    with closing(db.connect(database_path)) as connection:
        try:
            return connection.execute("SELECT 1 FROM tracks WHERE path = ?", (path,)).fetchone() is not None
        except UnicodeEncodeError:
            return False


def inside(folder: Path, path: Path) -> bool:
    try:
        found, base = path.resolve(), folder.resolve()
        return found != base and found.is_relative_to(base) and found.exists()
    except (OSError, ValueError):
        return False


def known_path(config: Config, payload: object) -> str | None:
    path = payload.get("path") if isinstance(payload, dict) else None
    usable = isinstance(path, str) and Path(path).is_absolute()
    return path if usable and (known_track(config.database_path, path) or inside(config.mixes_dir, Path(path))) else None


def reveal(run: Run, path: str) -> None:
    finished = run(["open", "-R", path], REVEAL_SECONDS)
    if finished.returncode != 0:
        raise failure(finished)


def move_to_bin(run: Run, path: Path) -> None:
    finished = run([TRASH, "--stopOnError", str(path)], TRASH_SECONDS)
    if finished.returncode != 0:
        said = TRASH_REASON.search(finished.stderr)
        raise CommandFailed(said[1]) if said else failure(finished)


def token_in(payload: object) -> str | None:
    given = payload.get("token") if isinstance(payload, dict) else None
    token = given.strip() if isinstance(given, str) else ""
    return token if TOKEN.fullmatch(token) else None


def root_problems(payload: object, saved: list[str] | None) -> list[str]:
    if not isinstance(payload, dict) or "roots" not in payload:
        return [ROOTS_SHAPE]
    roots = payload["roots"]
    if isinstance(roots, list) and len(roots) > settings.MAX_ROOTS:
        return [TOO_MANY_ROOTS]
    problems = settings.problems({"roots": roots})
    if problems or roots is None:
        return problems
    kept = set(roots_from(saved))
    return [f"can't find the folder {root}" for root in roots if Path(root) not in kept and not os.path.isdir(root)]


def save_roots(config: Config, roots: list[str] | None) -> None:
    settings.update(config.settings_path, {"roots": None if roots is None else [str(Path(root)) for root in roots]})


def masked(token: str | None) -> str | None:
    return None if token is None else MASK + (token[-SHOWN:] if len(token) > SHOWN else "")


def tracks_under(connection: sqlite3.Connection, root: Path) -> int:
    prefix = os.path.join(root, "")
    return connection.execute("SELECT count(*) FROM tracks WHERE substr(path, 1, ?) = ?", (len(prefix), prefix)).fetchone()[0]


def folders(connection: sqlite3.Connection, roots: tuple[Path, ...]) -> list[Folder]:
    return [{"path": str(root), "exists": os.path.isdir(root), "tracks": tracks_under(connection, root)} for root in roots]


def model_file(path: Path) -> ModelFile:
    size = path.stat().st_size if path.is_file() else None
    return {"name": path.name, "present": size is not None, "bytes": size}


def library(connection: sqlite3.Connection, playlists_path: Path) -> Library:
    tracks, analysed = connection.execute(
        """
        SELECT (SELECT count(*) FROM tracks),
               (SELECT count(*) FROM tracks t JOIN analysis a ON a.path = t.path AND a.mtime = t.mtime WHERE a.error IS NULL)
        """
    ).fetchone()
    return {"tracks": tracks, "analysed": analysed, "playlists": playlists_path.exists()}


def status(config: Config, job: Download) -> Status:
    saved = settings.load(config.settings_path).get("roots")
    token = discogs.saved_token(config.discogs_token)
    files = [model_file(config.models_dir / name) for name in models.FILES]
    absent = ffmpeg.missing()
    with closing(db.connect(config.database_path)) as connection:
        roots = folders(connection, roots_from(saved))
        found = library(connection, config.playlists_path)
    return {
        "roots": roots,
        "discogs": {"configured": token is not None, "masked": masked(token)},
        "models": {
            "ready": all(file["present"] for file in files),
            "analysis_ready": all(file["present"] for file in files if file["name"] not in models.MIXING),
            "files": files,
            "job": asdict(job),
        },
        "ffmpeg": {"ready": not absent, "missing": absent, "message": ffmpeg.message()},
        "library": found,
        "first_run": not found["playlists"] or found["tracks"] == 0,
    }
