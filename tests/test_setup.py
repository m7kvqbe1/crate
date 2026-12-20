import json
import subprocess
import threading
import time
import urllib.error
from pathlib import Path

import fakes
import pytest

from crate import db, models, setup
from crate.config import Config
from crate.mix import grid, render

HEADS = [name for name in models.SOURCES if name != models.EXTRACTOR]
EVERY = [*models.SOURCES, *models.MIXING]
REST = EVERY[1:]
HOMEBREW = "Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg"
REINSTALL = "Crate can't find the ffmpeg it comes with. Reinstall Crate from the latest release"


def finished(downloads: setup.Downloads) -> setup.Download:
    for _ in range(500):
        job = downloads.status()
        if job.state != "running":
            return job
        time.sleep(0.01)
    raise AssertionError("the download never finished")


def test_downloads_only_the_missing_models_one_after_another(tmp_path: Path) -> None:
    fakes.model(tmp_path, models.EXTRACTOR)
    (tmp_path / "mood_sad-discogs-effnet-1.onnx").write_bytes(b"weights")
    fetched: list[str] = []

    def fetch(models_dir: Path, name: str) -> Path:
        fetched.append(name)
        return fakes.model(models_dir, name)

    downloads = setup.Downloads(fetch)
    assert downloads.start(tmp_path) == setup.Download("running", 0, len(REST), REST[0])
    assert finished(downloads) == setup.Download("done", len(REST), len(REST))
    assert fetched == REST
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(models.FILES)


def test_runs_one_download_at_a_time_and_reports_progress(tmp_path: Path) -> None:
    reached = threading.Event()
    release = threading.Event()

    def fetch(models_dir: Path, name: str) -> Path:
        if name == HEADS[1]:
            reached.set()
            release.wait(5)
        return fakes.model(models_dir, name)

    downloads = setup.Downloads(fetch)
    downloads.start(tmp_path)
    assert reached.wait(5)
    assert downloads.status() == setup.Download("running", 2, len(EVERY), HEADS[1])
    assert downloads.start(tmp_path) is None
    release.set()
    assert finished(downloads).state == "done"


def test_reports_a_failed_download_and_can_try_again(tmp_path: Path) -> None:
    attempts: list[str] = []

    def fetch(models_dir: Path, name: str) -> Path:
        attempts.append(name)
        if len(attempts) == 3:
            raise urllib.error.URLError("timed out")
        return fakes.model(models_dir, name)

    downloads = setup.Downloads(fetch)
    downloads.start(tmp_path)
    assert finished(downloads) == setup.Download("failed", 2, len(EVERY), HEADS[1], "<urlopen error timed out>")
    assert downloads.start(tmp_path) == setup.Download("running", 0, len(EVERY) - 2, HEADS[1])
    assert finished(downloads).state == "done"
    assert attempts == [*EVERY[:3], *EVERY[2:]]


def test_has_nothing_to_download_once_every_model_is_there(tmp_path: Path) -> None:
    for name in EVERY:
        fakes.model(tmp_path, name)
    downloads = setup.Downloads(lambda models_dir, name: pytest.fail(f"downloaded {name} again"))
    assert downloads.start(tmp_path) == setup.Download("done")


def test_fetches_every_listed_model_file_and_nothing_else(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    requested: list[str] = []

    def fetch(url: str, target: Path, sha256: str, report: object = None) -> Path:
        assert sha256 == models.CHECKSUMS[target.name]
        requested.append(url)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"weights")
        return target

    monkeypatch.setattr("crate.downloads.fetch", fetch)
    downloads = setup.Downloads()
    downloads.start(tmp_path / "models")
    assert finished(downloads).state == "done"
    assert requested == [
        *(f"{models.SOURCES[name]}/{name}{suffix}" for name in models.SOURCES for suffix in models.SUFFIXES),
        grid.checkpoint_url(),
        render.VOCAL_MODEL_URL,
    ]
    assert sorted(path.name for path in (tmp_path / "models").iterdir()) == sorted(models.FILES)


@pytest.mark.parametrize(
    ("stored", "discogs"),
    [
        (None, {"configured": False, "masked": None}),
        ("", {"configured": False, "masked": None}),
        (" \n", {"configured": False, "masked": None}),
        ("AbCdEfGhIjKlMnOpQrStUvWxYz0123456789wxyz\n", {"configured": True, "masked": "••••wxyz"}),
        ("  tok3n  ", {"configured": True, "masked": "••••ok3n"}),
        ("abcd", {"configured": True, "masked": "••••"}),
    ],
)
def test_shows_only_the_end_of_the_discogs_token(tmp_path: Path, stored: str | None, discogs: setup.Token) -> None:
    config = Config(home=tmp_path, roots=(), discogs_token=tmp_path / "discogs" / "token")
    if stored is not None:
        config.discogs_token.parent.mkdir()
        config.discogs_token.write_text(stored)
    assert setup.status(config, setup.Download())["discogs"] == discogs


@pytest.mark.parametrize(
    ("playlists", "tracks", "first_run"),
    [(False, 0, True), (True, 0, True), (False, 2, True), (True, 2, False)],
)
def test_counts_as_a_first_run_until_there_are_tracks_and_playlists(tmp_path: Path, playlists: bool, tracks: int, first_run: bool) -> None:
    config = Config(home=tmp_path, roots=(), discogs_token=tmp_path / "token")
    connection = db.connect(config.database_path)
    connection.executemany(
        "INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/music', 1, 0, 'r')", [(f"/music/{n}.flac",) for n in range(tracks)]
    )
    connection.commit()
    if playlists:
        config.playlists_path.write_text('{"vibes": [], "mixes": []}')
    assert setup.status(config, setup.Download())["first_run"] is first_run


def test_is_ready_once_every_model_file_is_there(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=(), discogs_token=tmp_path / "token")
    config.models_dir.mkdir()
    for name in EVERY:
        fakes.model(config.models_dir, name)
    found = setup.status(config, setup.Download("done", 10, 10))["models"]
    assert (found["ready"], found["analysis_ready"]) == (True, True)
    assert found["job"] == {"state": "done", "done": 10, "total": 10, "current": None, "error": None}
    assert found["files"] == [{"name": name, "present": True, "bytes": 7} for name in models.FILES]


@pytest.mark.parametrize(
    ("absent", "analysis_ready"),
    [(models.BEATS, True), (models.VOCALS, True), ("discogs-effnet-bsdynamic-1.onnx", False), ("mood_sad-discogs-effnet-1.json", False)],
)
def test_is_ready_to_analyse_without_the_mixing_models(tmp_path: Path, absent: str, analysis_ready: bool) -> None:
    config = Config(home=tmp_path, roots=(), discogs_token=tmp_path / "token")
    config.models_dir.mkdir()
    for name in EVERY:
        fakes.model(config.models_dir, name)
    (config.models_dir / absent).unlink()
    found = setup.status(config, setup.Download())["models"]
    assert (found["ready"], found["analysis_ready"]) == (False, analysis_ready)
    assert [file["name"] for file in found["files"] if not file["present"]] == [absent]


CHOOSE = ["osascript", "-e", 'POSIX path of (choose folder with prompt "Choose a music folder")']


def answering(outcome: subprocess.CompletedProcess[str] | Exception) -> setup.Run:
    def run(command: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return run


@pytest.mark.parametrize(
    ("chosen", "path"),
    [
        ("/Users/me/Music/Tunes/\n", "/Users/me/Music/Tunes"),
        ("/Volumes/DJ USB/\n", "/Volumes/DJ USB"),
        ("/Users/me/Música/Edits /\n", "/Users/me/Música/Edits "),
        ("/\n", "/"),
    ],
)
def test_reads_the_folder_chosen_without_its_trailing_slash(chosen: str, path: str) -> None:
    assert setup.pick_folder(answering(subprocess.CompletedProcess(CHOOSE, 0, chosen, ""))) == {"path": path}


@pytest.mark.parametrize(
    "outcome",
    [subprocess.CompletedProcess(CHOOSE, 1, "", "0:76: execution error: User canceled. (-128)\n"), subprocess.TimeoutExpired(CHOOSE, 300)],
)
def test_treats_a_chooser_closed_or_left_open_as_cancelled(outcome: subprocess.CompletedProcess[str] | Exception) -> None:
    assert setup.pick_folder(answering(outcome)) == {"cancelled": True}


@pytest.mark.parametrize(
    ("outcome", "reason"),
    [
        (subprocess.CompletedProcess(CHOOSE, 1, "", "0:76: execution error: Not authorised to send Apple events. (-1743)\n"), "Not authorised"),
        (subprocess.CompletedProcess(CHOOSE, 1, "", ""), "osascript stopped with exit code 1"),
    ],
)
def test_explains_a_chooser_that_failed(outcome: subprocess.CompletedProcess[str], reason: str) -> None:
    with pytest.raises(setup.CommandFailed, match=reason):
        setup.pick_folder(answering(outcome))


@pytest.fixture
def revealing(tmp_path: Path) -> Config:
    config = Config(home=tmp_path / "crate", roots=(), discogs_token=tmp_path / "token")
    connection = db.connect(config.database_path)
    connection.execute("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES ('/Music/Tunes/a.flac', '/Music/Tunes', 1, 0, 'r')")
    connection.commit()
    mix = config.mixes_dir / "20261213-2100-house-journey"
    mix.mkdir(parents=True)
    (mix / "mix.mp3").write_bytes(b"mp3")
    (tmp_path / "secret.txt").write_text("not for Finder")
    (config.mixes_dir / "escape.txt").symlink_to(tmp_path / "secret.txt")
    return config


@pytest.mark.parametrize(
    ("payload", "known"),
    [
        ({"path": "/Music/Tunes/a.flac"}, True),
        ({"path": "{mixes}/20261213-2100-house-journey/mix.mp3"}, True),
        ({"path": "{mixes}/20261213-2100-house-journey"}, True),
        ({"path": "{mixes}"}, False),
        ({"path": "{mixes}/20261213-2100-house-journey/missing.mp3"}, False),
        ({"path": "{mixes}/../state.db"}, False),
        ({"path": "{mixes}/escape.txt"}, False),
        ({"path": "mixes/20261213-2100-house-journey/mix.mp3"}, False),
        ({"path": "/Music/Tunes/b.flac"}, False),
        ({"path": "/Music/Tunes"}, False),
        ({"path": "{mixes}/20261213-2100-house-journey/mix.mp3\u0000"}, False),
        ({"path": "/Music/Tunes/\ud800.flac"}, False),
        ({"path": 42}, False),
        ({"file": "/Music/Tunes/a.flac"}, False),
        (["/Music/Tunes/a.flac"], False),
    ],
)
def test_only_reveals_tracks_and_what_is_inside_the_mixes_folder(revealing: Config, payload: object, known: bool) -> None:
    filled = json.loads(json.dumps(payload).replace("{mixes}", str(revealing.mixes_dir)))
    assert setup.known_path(revealing, filled) == (filled["path"] if known else None)


@pytest.mark.parametrize(
    ("installed", "found"),
    [
        (["ffmpeg", "ffprobe"], {"ready": True, "missing": [], "message": HOMEBREW}),
        (["ffmpeg"], {"ready": False, "missing": ["ffprobe"], "message": HOMEBREW}),
        ([], {"ready": False, "missing": ["ffmpeg", "ffprobe"], "message": HOMEBREW}),
    ],
)
def test_is_ready_once_ffmpeg_and_ffprobe_are_on_the_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, installed: list[str], found: setup.Ffmpeg
) -> None:
    tools = tmp_path / "bin"
    tools.mkdir()
    for name in installed:
        (tools / name).write_text("#!/bin/sh\n")
        (tools / name).chmod(0o755)
    monkeypatch.setenv("PATH", str(tools))
    config = Config(home=tmp_path, roots=(), discogs_token=tmp_path / "token")
    assert setup.status(config, setup.Download())["ffmpeg"] == found


def test_the_app_asks_for_a_reinstall_rather_than_homebrew(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("CRATE_BUNDLED_FFMPEG", "1")
    config = Config(home=tmp_path, roots=(), discogs_token=tmp_path / "token")
    assert setup.status(config, setup.Download())["ffmpeg"] == {"ready": False, "missing": ["ffmpeg", "ffprobe"], "message": REINSTALL}
