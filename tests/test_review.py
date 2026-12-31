import errno
import http.client
import io
import json
import os
import re
import signal
import stat
import subprocess
import sys
import threading
import time
import urllib.parse
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import fake_grids
import fake_steps
import fake_sticks
import fakes
import numpy as np
import pytest
import seeded
from fake_steps import STAMP, printing
from scipy.io import wavfile

from crate import cli, cluster, db, discogs, heads, models, remote, resort, review, roles, runs, settings, setup, sticks
from crate.cluster import Playlist, Track
from crate.config import Config
from crate.device.usb import ExportError, Options
from crate.mix import analysis, generate
from crate.mix.model import Json, MixOptions, encode
from crate.pipeline import GRACE_SECONDS, Pipeline, Resuming, Status

MP3 = bytes(range(256)) * 8192
CUE = 'PERFORMER "Crate"\nTITLE "House journey"\nFILE "mix.mp3" MP3\n'
TRACKLIST = "00:00  Artist A – Opener  (8A, 124.0 → 124.0 BPM)\n"
HOUSE = "20261213-2100-house-journey"
TECHNO = "20261214-2315-techno-rise"
Response = tuple[int, dict[str, str], bytes]


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (None, None),
        ("bytes=0-1", (0, 1)),
        ("bytes=100-", (100, 999)),
        ("bytes=-200", (800, 999)),
        ("bytes=900-5000", (900, 999)),
        ("bytes=1000-", None),
        ("bytes=-", None),
        ("items=0-1", None),
        ("bytes=5-3", None),
    ],
)
def test_parses_range_requests(header: str | None, expected: tuple[int, int] | None) -> None:
    assert review.byte_range(header, 1000) == expected


def test_saves_edited_vibes_as_curated_playlists(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    config.playlists_path.write_text(json.dumps({"vibes": [], "mixes": [{"name": "120–123 BPM"}]}))
    vibes: list[Playlist] = [
        {"id": "vibe-1", "name": " Sunday Dub ", "folder": "", "tracks": ["/a.flac"]},
        {"id": "vibe-2", "name": "Emptied", "folder": "House", "tracks": []},
        {"id": "unsorted", "name": "Unsorted", "folder": "Unsorted", "tracks": ["/b.flac"]},
    ]
    assert review.save(config, vibes) == 1
    assert json.loads(config.curated_path.read_text()) == [{"name": "Sunday Dub", "folder": "Unfiled", "tracks": ["/a.flac"]}]
    assert json.loads(config.playlists_path.read_text())["mixes"] == [{"name": "120–123 BPM"}]


def test_saves_which_names_and_folders_crate_gave(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    config.playlists_path.write_text(json.dumps({"vibes": [], "merge_coherence": 0.8}))
    vibes: list[Playlist] = [
        {"id": "vibe-1", "name": "Deep House", "folder": "House", "tracks": ["/a.flac"], "auto_name": True, "auto_folder": True},
        {"id": "vibe-2", "name": "Sunday", "folder": "House", "tracks": ["/b.flac"], "auto_name": False, "auto_folder": True},
    ]
    review.save(config, vibes)
    assert json.loads(config.curated_path.read_text()) == [
        {"name": "Deep House", "folder": "House", "tracks": ["/a.flac"], "auto_name": True, "auto_folder": True},
        {"name": "Sunday", "folder": "House", "tracks": ["/b.flac"], "auto_folder": True},
    ]
    assert json.loads(config.playlists_path.read_text())["merge_coherence"] == 0.8


def test_forgets_which_names_crate_gave_once_an_older_version_saves_the_crates(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.analysed(config, range(1))
    config.playlists_path.write_text(json.dumps(review.UNBUILT_LIBRARY))
    review.save(config, [{"id": "curated-0", "name": "Sunday", "folder": "House", "tracks": ["/music/0.flac"], "auto_name": True, "auto_folder": True}])
    assert [vibe.get("auto_name") for vibe in review.library(config)["vibes"]] == [True]
    config.curated_path.write_text(json.dumps([{"name": "Sunday", "folder": "House", "tracks": ["/music/0.flac"]}]))
    found = review.library(config)
    assert ([sorted(vibe) for vibe in found["vibes"]], "curated_hash" in found) == ([["folder", "id", "name", "tracks"]], False)


def test_keeps_the_crates_when_saving_them_fails_part_way(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    config.playlists_path.write_text(json.dumps({"vibes": [], "mixes": []}))
    review.save(config, [{"id": "vibe-1", "name": "Sunday Dub", "folder": "Dub", "tracks": ["/a.flac"]}])
    saved = fakes.contents(tmp_path)
    fakes.disk_full_half_way(monkeypatch)
    with pytest.raises(OSError, match="No space left"):
        review.save(config, [{"id": "vibe-1", "name": "Sunday Dub", "folder": "Dub", "tracks": ["/a.flac", "/b.flac"]}])
    assert fakes.contents(tmp_path) == saved


def test_falls_back_to_the_last_saved_crates_when_the_file_is_damaged(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    config.playlists_path.write_text(json.dumps({"vibes": [], "mixes": []}))
    review.save(config, [{"id": "vibe-1", "name": "Sunday Dub", "folder": "Dub", "tracks": ["/a.flac"]}])
    config.curated_path.write_bytes(b"\xff\xfe")
    assert cluster.load_curated(config.curated_path, config.backups_dir) == [{"name": "Sunday Dub", "folder": "Dub", "tracks": ["/a.flac"]}]
    assert [path.read_bytes() for path in tmp_path.glob("curated.json.broken-*")] == [b"\xff\xfe"]


def track(path: str, activations: list[float]) -> Track:
    return Track(
        path=path, artist="Artist", title=path, bpm=124, key="8A", rms_db=-10, danceability=1, onset_rate=4,
        styles=(), activations=np.array(activations, dtype=np.float32), embedding=np.zeros(2, dtype=np.float32),
    )


def test_tags_each_track_with_its_dance_family() -> None:
    classes = ["Electronic---Techno", "Electronic---Ambient", "Electronic---Deep House"]
    tracks = [track("/a", [0.9, 0.1, 0.0]), track("/b", [0.1, 0.8, 0.1]), track("/c", [0.0, 0.2, 0.7])]
    info = review.track_info(tracks, classes, {}, {})
    assert [info[path]["family"] for path in ("/a", "/b", "/c")] == ["Techno", None, "House"]


def test_names_each_heard_style_once() -> None:
    classes = ["Electronic---Electro", "Hip Hop---Electro", "Electronic---Freestyle", "Electronic---Techno"]
    info = review.track_info([track("/a", [0.9, 0.7, 0.5, 0.3])], classes, {}, {})
    assert info["/a"]["heard"] == ["Electro", "Freestyle", "Techno"]


@pytest.mark.parametrize("source", ["discogs", "genre"])
def test_says_where_each_track_got_its_styles(source: cluster.StyleSource) -> None:
    info = review.track_info([replace(track("/a", [0.9]), styles=("Electro",), style_source=source)], ["Electronic---Electro"], {}, {})
    assert (info["/a"]["styles"], info["/a"]["style_source"]) == (["Electro"], source)


def test_sends_each_tracks_tempo_from_the_last_cluster(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.analysed(config, range(3))
    with closing(db.connect(config.database_path)) as connection:
        analysis.store(connection, "/music/1.flac", 1.0, fake_grids.steady("/music/1.flac"))
    config.playlists_path.write_text(json.dumps({**review.UNBUILT_LIBRARY, "tempos": {"/music/0.flac": 126.0}}))
    found = review.library(config)
    assert [(info["bpm"], info["tempo"]) for info in found["tracks"].values()] == [(124.0, 126.0), (124.0, None), (124.0, None)]
    assert "tempos" not in found


def document(mix_id: str, name: str, created: str, peak: float | None) -> dict[str, Json]:
    rendered = peak is not None
    check = {
        "index": 1, "alignment_ms": 1.2, "drift_ms": 0.4, "double_bass_beats": 3, "loudness_dev_lu": 0.6, "peak_dbtp": -1.1,
        "beat_rms_ms": None, "notes": ["two basslines for 3 beats"],
    }
    report = {"seconds": 612.5, "lufs": -14.0, "peak_dbtp": peak, "transitions": [check]}
    return {
        "id": mix_id,
        "name": name,
        "created": created,
        "options": encode(MixOptions(family=name.split()[0])),
        "seconds": 612.5,
        "file": "mix.mp3" if rendered else None,
        "tracks": [
            {"index": 1, "path": "/music/a.flac", "artist": "Artist A", "title": "Opener", "key": "8A", "played_key": "8A", "shift": 0,
             "bpm": 124.0, "tempo": 124.0, "stretch": 0.0, "enters": 0.0, "start": 0.0, "leaves": 330.0, "phase": "warm-up",
             "energy": 0.3, "reason": "start"},
            {"index": 2, "path": "/music/b.flac", "artist": "Artist B", "title": "Lifter", "key": "10A", "played_key": "9A", "shift": -1,
             "bpm": 124.6, "tempo": 124.0, "stretch": -0.5, "enters": 299.0, "start": 314.5, "leaves": 612.5, "phase": "build",
             "energy": 0.5, "reason": "+1 key, sound 0.86, lifts"},
        ],
        "transitions": [
            {"index": 1, "kind": "blend", "label": "bass swap", "origin": 299.0, "swap": 314.5, "end": 330.0, "bars": 16,
             "reasons": ["B's bass drops on the swap"], "check": check if rendered else None},
        ],
        "report": report if rendered else None,
    }


@pytest.fixture
def mixes(tmp_path: Path) -> Config:
    config = Config(home=tmp_path, roots=())
    folders = {name: config.mixes_dir / name for name in (HOUSE, TECHNO, "20261214-2330-broken", "20261214-2340-rendering", "not a mix")}
    for folder in folders.values():
        folder.mkdir(parents=True)
    (folders[HOUSE] / "mix.json").write_text(json.dumps(document(HOUSE, "House journey", "2026-12-13T21:00:00", -0.3)))
    (folders[HOUSE] / "mix.mp3").write_bytes(MP3)
    (folders[HOUSE] / "mix.cue").write_text(CUE)
    (folders[HOUSE] / "tracklist.txt").write_text(TRACKLIST)
    (folders[TECHNO] / "mix.json").write_text(json.dumps(document(TECHNO, "Techno rise", "2026-12-14T23:15:00", None)))
    (folders["20261214-2330-broken"] / "mix.json").write_text('{"id": "20261214-2330-broken", "name": ')
    (folders["not a mix"] / "mix.json").write_text(json.dumps(document("not a mix", "House peak", "2026-12-15T09:00:00", -1.1)))
    (tmp_path / "secret.txt").write_text("not for the page")
    return config


def unused(config: Config, options: MixOptions, progress: review.Progress) -> Path:
    raise AssertionError("no mix should be made")


@contextmanager
def serving(
    config: Config,
    jobs: review.Jobs,
    pipeline: Pipeline | None = None,
    helpers: setup.Helpers | None = None,
    usb: sticks.Sticks | None = None,
    beats: Resuming | None = None,
    phone: remote.Remote | None = None,
) -> Iterator[int]:
    server = review.server(config, 0, jobs, pipeline or Pipeline(fake_steps.unexpected), helpers, usb, beats or fake_steps.beats(), phone)
    thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def request(port: int, path: str, method: str = "GET", body: bytes | None = None, headers: dict[str, str] | None = None) -> Response:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        return response.status, {name.lower(): value for name, value in response.getheaders()}, response.read()
    finally:
        connection.close()


def get_json(port: int, path: str) -> Json:
    return json.loads(request(port, path)[2])


def post(port: int, payload: Json, path: str = "/api/mixes") -> tuple[int, Json]:
    status, _, body = request(port, path, "POST", json.dumps(payload).encode(), {"Content-Type": "application/json"})
    return status, json.loads(body)


def settled(port: int) -> Json:
    for _ in range(500):
        job = get_json(port, "/api/mixes/job")
        if job["state"] != "running":
            return job
        time.sleep(0.01)
    raise AssertionError("the mix job never finished")


def test_lists_mixes_newest_first(mixes: Config) -> None:
    with serving(mixes, review.Jobs(unused)) as port:
        assert get_json(port, "/api/mixes") == [
            {"id": TECHNO, "name": "Techno rise", "created": "2026-12-14T23:15:00", "seconds": 612.5, "tracks": 2, "clipped": False, "file": None},
            {"id": HOUSE, "name": "House journey", "created": "2026-12-13T21:00:00", "seconds": 612.5, "tracks": 2, "clipped": True, "file": "mix.mp3"},
        ]


def test_describes_an_empty_library_before_the_first_run(tmp_path: Path) -> None:
    assert review.library(Config(home=tmp_path, roots=())) == {
        "vibes": [], "mixes": [], "roles": [], "runs": [], "tracks": {}, "families": [], "default_family": None,
    }


@pytest.mark.parametrize(
    ("minimum", "families", "default"),
    [(2, ["House", "Techno"], "House"), (3, ["House"], "House"), (4, [], None)],
)
def test_offers_the_families_the_library_has_enough_tracks_of(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, minimum: int, families: list[str], default: str | None
) -> None:
    monkeypatch.setattr(roles, "MIN_FAMILY_TRACKS", minimum)
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(5))
    found = review.library(config)
    assert (found["families"], found["default_family"]) == (families, default)


def test_lists_the_tracks_while_the_style_model_is_missing(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.analysed(config, range(3))
    found = review.library(config)
    assert [(info["heard"], info["family"]) for info in found["tracks"].values()] == [([], None)] * 3
    assert (found["families"], found["default_family"]) == ([], None)
    assert not config.models_dir.exists()


def test_lists_no_mixes_before_the_first_is_made(tmp_path: Path) -> None:
    assert review.mix_list(tmp_path / "mixes") == []


def test_sends_a_mix_document(mixes: Config) -> None:
    with serving(mixes, review.Jobs(unused)) as port:
        assert get_json(port, f"/api/mixes/{HOUSE}") == {
            **document(HOUSE, "House journey", "2026-12-13T21:00:00", -0.3),
            "folder": str(mixes.mixes_dir / HOUSE),
            "clipped": True,
        }


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("/api/mixes/20261201-0000-missing", 404),
        ("/api/mixes/20261214-2330-broken", 404),
        ("/api/mixes/20261214-2340-rendering", 404),
        ("/api/mixes/bad.id", 400),
        ("/api/mixes/..", 400),
        ("/api/mixes/not%20a%20mix", 400),
        (f"/api/mixes/{HOUSE}/tracks", 404),
        (f"/mixes/{HOUSE}/mix.json", 404),
        (f"/mixes/{HOUSE}/..%2F..%2Fsecret.txt", 404),
        (f"/mixes/{HOUSE}/mix.mp3/more", 404),
        ("/mixes/../mix.mp3", 400),
        ("/mixes/%2E%2E/mix.mp3", 400),
        ("/mixes/..%2F..%2Fsecret.txt/mix.mp3", 400),
        ("/mixes/20261201-0000-missing/mix.mp3", 404),
        (f"/mixes/{TECHNO}/mix.mp3", 404),
    ],
)
def test_rejects_bad_mix_paths(mixes: Config, path: str, status: int) -> None:
    with serving(mixes, review.Jobs(unused)) as port:
        found, _, body = request(port, path)
    assert found == status
    assert "error" in json.loads(body)


@pytest.mark.parametrize(
    ("header", "status", "span", "content_range"),
    [
        (None, 200, slice(None), None),
        ("bytes=0-99", 206, slice(0, 100), "bytes 0-99/2097152"),
        ("bytes=2000000-", 206, slice(2000000, None), "bytes 2000000-2097151/2097152"),
        ("bytes=-240", 206, slice(-240, None), "bytes 2096912-2097151/2097152"),
        ("bytes=1048576-1048576", 206, slice(1048576, 1048577), "bytes 1048576-1048576/2097152"),
        ("bytes=3000000-", 200, slice(None), None),
    ],
)
def test_streams_the_mix_with_byte_ranges(mixes: Config, header: str | None, status: int, span: slice, content_range: str | None) -> None:
    with serving(mixes, review.Jobs(unused)) as port:
        found, headers, body = request(port, f"/mixes/{HOUSE}/mix.mp3", headers={"Range": header} if header else {})
    assert (found, headers.get("content-range"), headers["content-type"], headers["accept-ranges"]) == (status, content_range, "audio/mpeg", "bytes")
    assert int(headers["content-length"]) == len(MP3[span])
    assert body == MP3[span]


@pytest.mark.parametrize(("name", "text"), [("mix.cue", CUE), ("tracklist.txt", TRACKLIST)])
def test_serves_the_cue_sheet_and_tracklist_as_text(mixes: Config, name: str, text: str) -> None:
    with serving(mixes, review.Jobs(unused)) as port:
        status, headers, body = request(port, f"/mixes/{HOUSE}/{name}")
    assert (status, headers["content-type"], body.decode()) == (200, "text/plain; charset=utf-8", text)


def test_runs_one_mix_job_at_a_time(mixes: Config) -> None:
    reported = threading.Event()
    release = threading.Event()
    received: list[tuple[Config, MixOptions]] = []

    def runner(config: Config, options: MixOptions, progress: review.Progress) -> Path:
        received.append((config, options))
        progress("rendering 3/15", 0.5)
        reported.set()
        release.wait(5)
        return config.mixes_dir / "20261215-0100-techno-rise"

    with serving(mixes, review.Jobs(runner)) as port:
        assert get_json(port, "/api/mixes/job") == {"state": "idle", "stage": "", "share": 0.0, "mix": None, "error": None, "kind": "mix"}
        assert post(port, {"family": "Techno", "minutes": 30, "arc": "rise"}) == (
            202,
            {"state": "running", "stage": "starting", "share": 0.0, "mix": None, "error": None, "kind": "mix"},
        )
        assert reported.wait(5)
        running = {"state": "running", "stage": "rendering 3/15", "share": 0.5, "mix": None, "error": None, "kind": "mix"}
        assert get_json(port, "/api/mixes/job") == running
        assert post(port, {"family": "House"}) == (409, running)
        release.set()
        assert settled(port) == {"state": "done", "stage": "done", "share": 1.0, "mix": "20261215-0100-techno-rise", "error": None, "kind": "mix"}
        assert post(port, {"run": "run-1734210000000", "minutes": 600})[0] == 202
        assert settled(port)["state"] == "done"
    assert received == [(mixes, MixOptions(family="Techno", minutes=30.0, arc="rise")), (mixes, MixOptions(run="run-1734210000000", minutes=600.0))]
    assert all(isinstance(options.minutes, float) for _, options in received)


def test_reports_a_failed_mix_job(mixes: Config) -> None:
    def runner(config: Config, options: MixOptions, progress: review.Progress) -> Path:
        progress("analysing 2/15", 0.12)
        raise RuntimeError("no House tracks left to mix")

    with serving(mixes, review.Jobs(runner)) as port:
        assert post(port, {"family": "House", "start": "/music/a.flac", "seed": 3, "preview": True, "name": "Friday"})[0] == 202
        assert settled(port) == {
            "state": "failed",
            "stage": "analysing 2/15",
            "share": 0.12,
            "mix": None,
            "error": "no House tracks left to mix",
            "kind": "mix",
        }
        assert post(port, {})[0] == 202
        assert settled(port)["state"] == "failed"


@pytest.mark.parametrize(
    ("body", "content_type", "status", "error"),
    [
        (b'{"arc": "sideways"}', "application/json", 400, 'arc can\'t be "sideways"'),
        (b'{"minutes": "long"}', "application/json", 400, 'minutes can\'t be "long"'),
        (b'{"minutes": 0}', "application/json", 400, "minutes must be more than 0"),
        (b'{"family": "Jazz"}', "application/json", 400, f"family must be one of {', '.join(roles.FAMILIES)}"),
        (b'{"seed": 1.5}', "application/json", 400, "seed can't be 1.5"),
        (b'{"seed": -1}', "application/json", 400, "seed must be 0 or more"),
        (b'{"preview": "yes", "plan_only": 1}', "application/json", 400, 'preview can\'t be "yes"; plan_only can\'t be 1'),
        (b'{"bpm": 128}', "application/json", 400, "unknown option bpm"),
        (b"[1, 2]", "application/json", 400, "send the mix options as a JSON object"),
        (b'{"family": ', "application/json", 400, "send a JSON body"),
        (b"{}", "text/plain", 415, "send JSON"),
    ],
)
def test_rejects_bad_mix_options(mixes: Config, body: bytes, content_type: str, status: int, error: str) -> None:
    jobs = review.Jobs(unused)
    with serving(mixes, jobs) as port:
        found, _, answer = request(port, "/api/mixes", "POST", body, {"Content-Type": content_type})
    assert (found, json.loads(answer)) == (status, {"error": error})
    assert jobs.status() == review.Job()


def test_still_serves_snippets_with_byte_ranges(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    source = tmp_path / "tune.wav"
    wavfile.write(source, 44100, (0.3 * np.sin(np.arange(3 * 44100) * 2 * np.pi * 220 / 44100)).astype(np.float32))
    connection = db.connect(config.database_path)
    connection.execute("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, ?, 1, 0, 'r')", (str(source), str(tmp_path)))
    connection.execute("INSERT INTO analysis (path, mtime, duration) VALUES (?, 0, 3.0)", (str(source),))
    connection.commit()
    with serving(config, review.Jobs(unused)) as port:
        status, headers, body = request(port, f"/snippet?path={urllib.parse.quote(str(source))}", headers={"Range": "bytes=0-9"})
        missing = request(port, "/snippet?path=/nowhere.flac")[0]
    size = next(config.snippets_dir.glob("*.mp3")).stat().st_size
    assert (status, headers["content-range"], headers["content-type"], len(body), missing) == (206, f"bytes 0-9/{size}", "audio/mpeg", 10, 404)


def listed_tune(config: Config, name: str, seconds: float = 3.0) -> Path:
    source = config.home / name
    wavfile.write(source, 44100, (0.3 * np.sin(np.arange(int(seconds * 44100)) * 2 * np.pi * 220 / 44100)).astype(np.float32))
    connection = db.connect(config.database_path)
    connection.execute("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, ?, 1, 0, 'r')", (str(source), str(config.home)))
    connection.execute("INSERT INTO analysis (path, mtime, duration) VALUES (?, 0, ?)", (str(source), seconds))
    connection.commit()
    return source


@pytest.mark.parametrize(
    ("duration", "length", "window"),
    [
        (300.0, 30, ["-ss", "105.0", "-t", "30"]),
        (300.0, 120, ["-ss", "105.0", "-t", "120"]),
        (200.0, 120, ["-ss", "0.0", "-t", "120"]),
        (300.0, "full", []),
    ],
)
def test_cuts_clips_of_the_chosen_length(duration: float, length: review.Length, window: list[str]) -> None:
    assert review.window(duration, length) == window


def test_keeps_each_clip_length_apart_in_the_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    source = tmp_path / "tune.flac"
    source.write_bytes(b"audio")
    monkeypatch.setattr(review.subprocess, "run", lambda command, **_: Path(command[-1]).write_bytes(" ".join(command).encode()))
    clips = {length: review.snippet(config, str(source), 300.0, length) for length in (30, 60, "full")}
    assert len(set(clips.values())) == 3
    assert [b"-t 60" in clip.read_bytes() for clip in clips.values()] == [False, True, False]


def test_clears_the_clips_played_longest_ago_once_the_cache_is_full(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    monkeypatch.setattr(review, "SNIPPET_CACHE_BYTES", 35)
    monkeypatch.setattr(review.subprocess, "run", lambda command, **_: Path(command[-1]).write_bytes(b"0123456789"))
    sources = {name: tmp_path / f"{name}.flac" for name in "abcd"}
    for source in sources.values():
        source.write_bytes(b"audio")
    clips = {name: review.snippet(config, str(source), 300.0) for name, source in sources.items() if name != "d"}
    for stamp, clip in enumerate(clips.values(), 1):
        os.utime(clip, (stamp, stamp))
    review.snippet(config, str(sources["a"]), 300.0)
    clips["d"] = review.snippet(config, str(sources["d"]), 300.0)
    assert {name for name, clip in clips.items() if clip.exists()} == {"a", "c", "d"}


def test_keeps_a_clip_bigger_than_the_whole_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    monkeypatch.setattr(review, "SNIPPET_CACHE_BYTES", 5)
    monkeypatch.setattr(review.subprocess, "run", lambda command, **_: Path(command[-1]).write_bytes(b"0123456789"))
    source = tmp_path / "tune.flac"
    source.write_bytes(b"audio")
    assert review.snippet(config, str(source), 300.0, "full").read_bytes() == b"0123456789"


@pytest.mark.parametrize(("name", "content_type", "cached"), [("tune.wav", "audio/wav", 0), ("tune.aiff", "audio/mpeg", 1)])
def test_plays_whole_tracks_from_disk_when_the_browser_can(tmp_path: Path, name: str, content_type: str, cached: int) -> None:
    config = Config(home=tmp_path, roots=())
    source = listed_tune(config, name, 70.0)
    with serving(config, review.Jobs(unused)) as port:
        status, headers, body = request(port, f"/snippet?path={urllib.parse.quote(str(source))}&length=full")
    played = list(config.snippets_dir.glob("*.mp3")) if config.snippets_dir.exists() else []
    assert (status, headers["content-type"], len(played)) == (200, content_type, cached)
    assert body == (source.read_bytes() if cached == 0 else played[0].read_bytes())


@pytest.mark.parametrize("length", ["45", "forever", ""])
def test_refuses_clip_lengths_it_does_not_offer(tmp_path: Path, length: str) -> None:
    config = Config(home=tmp_path, roots=())
    source = listed_tune(config, "tune.wav")
    with serving(config, review.Jobs(unused)) as port:
        status, _, answer = request(port, f"/snippet?path={urllib.parse.quote(str(source))}&length={length}")
    assert (status, json.loads(answer)) == (400, {"error": "length must be one of 15, 30, 60, 120, full"})


@pytest.mark.parametrize(
    ("bundled", "message"),
    [
        ("", "Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg"),
        ("1", "Crate can't find the ffmpeg it comes with. Reinstall Crate from the latest release"),
    ],
)
def test_says_ffmpeg_is_missing_when_a_clip_cannot_be_cut(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bundled: str, message: str) -> None:
    config = Config(home=tmp_path, roots=())
    source = listed_tune(config, "tune.wav")
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    monkeypatch.setenv("CRATE_BUNDLED_FFMPEG", bundled)
    with serving(config, review.Jobs(unused)) as port:
        status, _, answer = request(port, f"/snippet?path={urllib.parse.quote(str(source))}")
    assert (status, json.loads(answer)) == (500, {"error": message})


def test_saves_settings_from_the_page(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    with serving(config, review.Jobs(unused)) as port:
        before = request(port, "/api/settings")
        saved = request(port, "/api/settings", "POST", b'{"clip": "full"}', {"Content-Type": "application/json"})
        refused = request(port, "/api/settings", "POST", b'{"clip": 45}', {"Content-Type": "application/json"})
        after = request(port, "/api/settings")
    assert [(status, json.loads(body)) for status, _, body in (before, saved, refused, after)] == [
        (200, {"clip": 30}),
        (200, {"clip": "full"}),
        (400, {"error": "clip must be one of 15, 30, 60, 120, full"}),
        (200, {"clip": "full"}),
    ]


def test_keeps_the_deck_from_the_page(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    mix = {"kind": "mix", "id": "warm-up", "at": 95.5}
    with serving(config, review.Jobs(unused)) as port:
        before = get_json(port, "/api/deck")
        saved = post(port, mix, "/api/deck")
        kept = get_json(port, "/api/deck")
        refused = post(port, {**mix, "at": -1}, "/api/deck")
        still = get_json(port, "/api/deck")
    assert (before, saved[0], kept, refused, still) == (
        None,
        200,
        saved[1],
        (400, {"error": "at must be a number of seconds from 0"}),
        saved[1],
    )
    assert saved[1] == {**mix, "saved": saved[1]["saved"]}


@pytest.mark.parametrize("cleared", [None, {}])
def test_clears_the_deck_from_the_page(tmp_path: Path, cleared: Json) -> None:
    config = Config(home=tmp_path, roots=())
    with serving(config, review.Jobs(unused)) as port:
        post(port, {"kind": "track", "path": "/Music/a.mp3", "queue": ["/Music/a.mp3"], "clip": "full", "at": 3}, "/api/deck")
        answer = post(port, cleared, "/api/deck")
        after = get_json(port, "/api/deck")
    assert (answer, after, config.deck_path.exists()) == ((200, None), None, False)


def setup_config(tmp_path: Path) -> Config:
    return Config(home=tmp_path / "crate", roots=(), discogs_token=tmp_path / "discogs" / "token")


def test_describes_a_fresh_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("ffmpeg", "ffprobe"):
        fakes.tool(tmp_path, monkeypatch, name, "")
    with serving(setup_config(tmp_path), review.Jobs(unused)) as port:
        status, headers, body = request(port, "/api/setup")
    assert (status, headers["content-type"]) == (200, "application/json")
    assert json.loads(body) == {
        "roots": [],
        "discogs": {"configured": False, "masked": None},
        "models": {
            "ready": False,
            "analysis_ready": False,
            "files": [{"name": name, "present": False, "bytes": None} for name in models.FILES],
            "job": {"state": "idle", "done": 0, "total": 0, "current": None, "error": None},
        },
        "ffmpeg": {"ready": True, "missing": [], "message": "Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg"},
        "library": {"tracks": 0, "analysed": 0, "playlists": False},
        "first_run": True,
    }


def test_describes_an_install_that_is_set_up(tmp_path: Path) -> None:
    config = setup_config(tmp_path)
    tunes, extra = tmp_path / "Tunes", tmp_path / "Tunes Extra"
    tunes.mkdir()
    settings.update(config.settings_path, {"roots": [str(tunes), "/Volumes/Unplugged/Music"]})
    config.discogs_token.parent.mkdir()
    config.discogs_token.write_text("AbCdEfGhIjKlMnOpQrStUvWxYz0123456789wxyz\n")
    config.models_dir.mkdir()
    (config.models_dir / models.FILES[0]).write_bytes(b"w" * 1234)
    config.playlists_path.write_text('{"vibes": [], "mixes": []}')
    connection = db.connect(config.database_path)
    listed = [(str(tunes / "a.flac"), str(tunes), 5, None), (str(tunes / "Deep" / "b.mp3"), str(tunes), 5, "decoder crashed"), (str(extra / "c.wav"), str(extra), 4, None)]
    connection.executemany("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, ?, 1, 5, 'r')", [row[:2] for row in listed])
    connection.executemany("INSERT INTO analysis (path, mtime, error) VALUES (?, ?, ?)", [(path, mtime, error) for path, _, mtime, error in listed])
    connection.commit()
    with serving(config, review.Jobs(unused)) as port:
        found = get_json(port, "/api/setup")
    assert found["roots"] == [{"path": str(tunes), "exists": True, "tracks": 2}, {"path": "/Volumes/Unplugged/Music", "exists": False, "tracks": 0}]
    assert (found["discogs"], found["library"], found["first_run"]) == (
        {"configured": True, "masked": "••••wxyz"},
        {"tracks": 3, "analysed": 1, "playlists": True},
        False,
    )
    assert found["models"]["files"][:2] == [{"name": models.FILES[0], "present": True, "bytes": 1234}, {"name": models.FILES[1], "present": False, "bytes": None}]
    assert found["models"]["ready"] is False
    assert "AbCdEf" not in json.dumps(found)


def post_json(port: int, path: str, payload: Json) -> tuple[int, Json]:
    status, _, body = request(port, path, "POST", json.dumps(payload).encode(), {"Content-Type": "application/json"})
    return status, json.loads(body)


def test_saves_the_music_folders_chosen_in_setup(tmp_path: Path) -> None:
    config = setup_config(tmp_path)
    tunes, crates = tmp_path / "Tunes", tmp_path / "Crates"
    tunes.mkdir()
    crates.mkdir()
    settings.update(config.settings_path, {"clip": 60})
    with serving(config, review.Jobs(unused)) as port:
        status, found = post_json(port, "/api/setup/roots", {"roots": [f"{tunes}/", str(crates)]})
        again = get_json(port, "/api/setup")
    assert (status, found["roots"]) == (
        200,
        [{"path": str(tunes), "exists": True, "tracks": 0}, {"path": str(crates), "exists": True, "tracks": 0}],
    )
    assert again == found
    assert settings.load(config.settings_path) == {"clip": 60, "roots": [str(tunes), str(crates)]}


def test_forgets_the_music_folders_when_asked(tmp_path: Path) -> None:
    config = setup_config(tmp_path)
    settings.update(config.settings_path, {"roots": [str(tmp_path)]})
    with serving(config, review.Jobs(unused)) as port:
        status, found = post_json(port, "/api/setup/roots", {"roots": None})
    assert (status, found["roots"]) == (200, [])


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        (
            {"roots": ["{tmp}/Tunes", "{tmp}/Unplugged", "{tmp}/Tunes/a.flac"]},
            "can't find the folder {tmp}/Unplugged; can't find the folder {tmp}/Tunes/a.flac",
        ),
        ({"roots": []}, "roots must be a list of 1 to 20 different absolute folder paths"),
        ({"roots": ["Music/Tunes"]}, "roots must be a list of 1 to 20 different absolute folder paths"),
        ({"roots": ["{tmp}/Tunes", "{tmp}/Tunes/"]}, "roots must be a list of 1 to 20 different absolute folder paths"),
        ({"roots": "{tmp}/Tunes"}, "roots must be a list of 1 to 20 different absolute folder paths"),
        ({"roots": [42]}, "roots must be a list of 1 to 20 different absolute folder paths"),
        ({"roots": [f"{{tmp}}/{number}" for number in range(21)]}, "Crate can use up to 20 music folders"),
        ({"folders": ["{tmp}/Tunes"]}, 'send the music folders as {"roots": [...]}'),
        (["{tmp}/Tunes"], 'send the music folders as {"roots": [...]}'),
    ],
)
def test_refuses_to_save_music_folders_it_cannot_use(tmp_path: Path, payload: Json, error: str) -> None:
    config = setup_config(tmp_path)
    (tmp_path / "Tunes").mkdir()
    (tmp_path / "Tunes" / "a.flac").write_bytes(b"")
    body = json.dumps(payload).replace("{tmp}", str(tmp_path)).encode()
    with serving(config, review.Jobs(unused)) as port:
        status, _, answer = request(port, "/api/setup/roots", "POST", body, {"Content-Type": "application/json"})
    assert (status, json.loads(answer)) == (400, {"error": error.replace("{tmp}", str(tmp_path))})
    assert not config.settings_path.exists()


@pytest.mark.parametrize(
    ("saved", "posted"),
    [
        (["Unplugged", "Tunes"], ["Unplugged", "Tunes", "Crates"]),
        (["Unplugged", "Tunes", "Crates"], ["Unplugged", "Tunes"]),
        (["Unplugged", "Gone"], ["Unplugged", "Gone", "Tunes"]),
        (["Unplugged"], ["Unplugged", "Tunes"]),
        (["Tunes/Gone"], ["Tunes/Gone", "Tunes"]),
        (["Tunes/House"], ["Tunes/House", "Tunes"]),
        (["Tunes"], ["Tunes", "Tunes/House"]),
    ],
    ids=[
        "adding one",
        "removing another",
        "adding one while two are missing",
        "adding one beside the only folder",
        "adding the folder that holds the missing one",
        "adding the folder that holds the only one",
        "adding a folder inside the only one",
    ],
)
def test_changes_the_music_folders(tmp_path: Path, saved: list[str], posted: list[str]) -> None:
    config = setup_config(tmp_path)
    (tmp_path / "Tunes" / "House").mkdir(parents=True)
    (tmp_path / "Crates").mkdir()
    settings.update(config.settings_path, {"roots": [str(tmp_path / name) for name in saved]})
    with serving(config, review.Jobs(unused)) as port:
        status, _ = post_json(port, "/api/setup/roots", {"roots": [str(tmp_path / name) for name in posted]})
    assert (status, settings.load(config.settings_path)["roots"]) == (200, [str(tmp_path / name) for name in posted])


def test_still_refuses_to_add_a_folder_it_cannot_find_while_another_is_missing(tmp_path: Path) -> None:
    config = setup_config(tmp_path)
    unplugged, gone = str(tmp_path / "Unplugged"), str(tmp_path / "Gone")
    settings.update(config.settings_path, {"roots": [unplugged]})
    with serving(config, review.Jobs(unused)) as port:
        refused = post_json(port, "/api/setup/roots", {"roots": [unplugged, gone]})
    assert refused == (400, {"error": f"can't find the folder {gone}"})
    assert settings.load(config.settings_path)["roots"] == [unplugged]


UNREACHABLE = ["{locked}/Music", "/" + "a" * 2000]


@pytest.fixture
def locked(tmp_path: Path) -> Iterator[Path]:
    folder = tmp_path / "locked"
    folder.mkdir()
    folder.chmod(0)
    yield folder
    folder.chmod(0o700)


@pytest.mark.parametrize("root", UNREACHABLE)
def test_refuses_music_folders_it_cannot_reach(tmp_path: Path, locked: Path, root: str) -> None:
    config = setup_config(tmp_path)
    path = root.replace("{locked}", str(locked))
    with serving(config, review.Jobs(unused)) as port:
        refused = post_json(port, "/api/setup/roots", {"roots": [path]})
    assert refused == (400, {"error": f"can't find the folder {path}"})
    assert not config.settings_path.exists()


@pytest.mark.parametrize("root", UNREACHABLE)
def test_shows_saved_music_folders_it_cannot_reach_as_missing(tmp_path: Path, locked: Path, root: str) -> None:
    config = setup_config(tmp_path)
    path = root.replace("{locked}", str(locked))
    settings.update(config.settings_path, {"roots": [path]})
    with serving(config, review.Jobs(unused)) as port:
        found = get_json(port, "/api/setup")
    assert found["roots"] == [{"path": path, "exists": False, "tracks": 0}]


TOKEN = "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789wxyz"
UNCHECKED = "Couldn't reach Discogs to check the token, so it was saved unchecked"


class Discogs:
    def __init__(self, verdict: discogs.Verdict) -> None:
        self.verdict = verdict
        self.checked: list[str] = []

    def __call__(self, token: str) -> discogs.Verdict:
        self.checked.append(token)
        return self.verdict


@pytest.mark.parametrize(("verdict", "warning"), [("accepted", None), ("unchecked", UNCHECKED)])
def test_saves_a_discogs_token_without_sending_it_back(tmp_path: Path, verdict: discogs.Verdict, warning: str | None) -> None:
    config = setup_config(tmp_path)
    check = Discogs(verdict)
    with serving(config, review.Jobs(unused), helpers=setup.Helpers(check_token=check)) as port:
        status, found = post_json(port, "/api/setup/discogs", {"token": f"  {TOKEN}\n"})
    assert (status, found["discogs"], found.get("warning")) == (200, {"configured": True, "masked": "••••wxyz"}, warning)
    assert (check.checked, config.discogs_token.read_text(), stat.S_IMODE(config.discogs_token.stat().st_mode)) == ([TOKEN], f"{TOKEN}\n", 0o600)
    assert TOKEN[:-4] not in json.dumps(found)
    assert settings.load(config.settings_path)["discogs"] is True


def test_keeps_the_old_token_when_discogs_refuses_the_new_one(tmp_path: Path) -> None:
    config = setup_config(tmp_path)
    config.discogs_token.parent.mkdir()
    config.discogs_token.write_text("0ld-t0ken-1234\n")
    with serving(config, review.Jobs(unused), helpers=setup.Helpers(check_token=Discogs("rejected"))) as port:
        refused = post_json(port, "/api/setup/discogs", {"token": TOKEN})
    assert refused == (400, {"error": "Discogs didn't accept that token"})
    assert config.discogs_token.read_text() == "0ld-t0ken-1234\n"
    assert not settings.discogs_on(config.settings_path)


@pytest.mark.parametrize("payload", [{"token": ""}, {"token": "  "}, {"token": "two words"}, {"token": "tökén"}, {"token": 42}, {"key": TOKEN}, [TOKEN]])
def test_refuses_what_cannot_be_a_discogs_token(tmp_path: Path, payload: Json) -> None:
    config = setup_config(tmp_path)
    check = Discogs("accepted")
    with serving(config, review.Jobs(unused), helpers=setup.Helpers(check_token=check)) as port:
        refused = post_json(port, "/api/setup/discogs", payload)
    assert (refused, check.checked, config.discogs_token.exists()) == ((400, {"error": "that doesn't look like a Discogs token"}), [], False)


def settled_setup(port: int) -> Json:
    for _ in range(500):
        found = get_json(port, "/api/setup")
        if found["models"]["job"]["state"] != "running":
            return found
        time.sleep(0.01)
    raise AssertionError("the model download never finished")


def test_downloads_the_missing_models_in_the_background(tmp_path: Path) -> None:
    config = setup_config(tmp_path)
    release = threading.Event()
    fetched: list[str] = []

    def fetch(models_dir: Path, name: str) -> Path:
        release.wait(5)
        fetched.append(name)
        return fakes.model(models_dir, name)

    with serving(config, review.Jobs(unused), helpers=setup.Helpers(downloads=setup.Downloads(fetch))) as port:
        started = post_json(port, "/api/setup/models", {})
        again = post_json(port, "/api/setup/models", {})
        release.set()
        finished = settled_setup(port)
    every = [*models.SOURCES, *models.MIXING]
    first = {"state": "running", "done": 0, "total": len(every), "current": models.EXTRACTOR, "error": None}
    assert [(status, found["models"]["job"]) for status, found in (started, again)] == [(202, first), (409, first)]
    assert (finished["models"]["ready"], finished["models"]["job"]) == (
        True,
        {"state": "done", "done": len(every), "total": len(every), "current": None, "error": None},
    )
    assert fetched == every


class Commands:
    def __init__(self, outcome: subprocess.CompletedProcess[str] | Exception) -> None:
        self.outcome = outcome
        self.ran: list[tuple[list[str], float]] = []

    def __call__(self, command: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        self.ran.append((command, timeout))
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


CHOOSE = ["osascript", "-e", 'POSIX path of (choose folder with prompt "Choose a music folder")']


@pytest.mark.parametrize(
    ("outcome", "status", "answer"),
    [
        (subprocess.CompletedProcess(CHOOSE, 0, "/Volumes/DJ USB/Music/\n", ""), 200, {"path": "/Volumes/DJ USB/Music"}),
        (subprocess.CompletedProcess(CHOOSE, 1, "", "0:76: execution error: User canceled. (-128)\n"), 200, {"cancelled": True}),
        (subprocess.TimeoutExpired(CHOOSE, 300), 200, {"cancelled": True}),
        (
            subprocess.CompletedProcess(CHOOSE, 1, "", "0:76: execution error: Not authorised to send Apple events. (-1743)\n"),
            500,
            {"error": "couldn't show the folder chooser: 0:76: execution error: Not authorised to send Apple events. (-1743)"},
        ),
        (FileNotFoundError(2, "No such file or directory"), 500, {"error": "couldn't show the folder chooser: [Errno 2] No such file or directory"}),
    ],
)
def test_asks_which_music_folder_to_add(tmp_path: Path, outcome: subprocess.CompletedProcess[str] | Exception, status: int, answer: Json) -> None:
    commands = Commands(outcome)
    with serving(setup_config(tmp_path), review.Jobs(unused), helpers=setup.Helpers(run=commands)) as port:
        assert post_json(port, "/api/pick-folder", {}) == (status, answer)
    assert commands.ran == [(CHOOSE, 300)]


@pytest.fixture
def revealing(mixes: Config) -> Config:
    connection = db.connect(mixes.database_path)
    connection.execute("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES ('/Music/Tunes/a.flac', '/Music/Tunes', 1, 0, 'r')")
    connection.commit()
    return mixes


@pytest.mark.parametrize("shown", ["/Music/Tunes/a.flac", "{mixes}/" + HOUSE + "/mix.mp3", "{mixes}/" + HOUSE])
def test_reveals_a_track_or_a_mix_in_finder(revealing: Config, shown: str) -> None:
    path = shown.replace("{mixes}", str(revealing.mixes_dir))
    commands = Commands(subprocess.CompletedProcess(["open"], 0, "", ""))
    with serving(revealing, review.Jobs(unused), helpers=setup.Helpers(run=commands)) as port:
        assert post_json(port, "/api/reveal", {"path": path}) == (200, {"revealed": path})
    assert commands.ran == [(["open", "-R", path], 10)]


@pytest.mark.parametrize(
    "payload",
    [{"path": "/Music/Tunes/b.flac"}, {"path": "{home}/secret.txt"}, {"path": "{home}/mixes/../secret.txt"}, {"path": "/Music/Tunes/\ud800.flac"}, {"path": 42}, {}],
)
def test_refuses_to_reveal_anything_else(revealing: Config, payload: dict[str, Json]) -> None:
    filled = json.loads(json.dumps(payload).replace("{home}", str(revealing.home)))
    commands = Commands(subprocess.CompletedProcess(["open"], 0, "", ""))
    with serving(revealing, review.Jobs(unused), helpers=setup.Helpers(run=commands)) as port:
        assert post_json(port, "/api/reveal", filled) == (404, {"error": "unknown path"})
    assert commands.ran == []


def test_explains_when_finder_cannot_show_a_track(revealing: Config) -> None:
    commands = Commands(subprocess.CompletedProcess(["open"], 1, "", "The file /Music/Tunes/a.flac does not exist.\n"))
    with serving(revealing, review.Jobs(unused), helpers=setup.Helpers(run=commands)) as port:
        refused = post_json(port, "/api/reveal", {"path": "/Music/Tunes/a.flac"})
    assert refused == (500, {"error": "couldn't show it in Finder: The file /Music/Tunes/a.flac does not exist."})


@pytest.mark.parametrize(("path", "payload"), [("/api/pick-folder", {}), ("/api/reveal", {"path": "/Music/Tunes/a.flac"})])
def test_runs_nothing_for_requests_addressed_to_another_host(revealing: Config, path: str, payload: Json) -> None:
    commands = Commands(subprocess.CompletedProcess(["open"], 0, "/Music/\n", ""))
    with serving(revealing, review.Jobs(unused), helpers=setup.Helpers(run=commands)) as port:
        headers = {"Host": f"rebind.example:{port}", "Content-Type": "application/json"}
        found = request(port, path, "POST", json.dumps(payload).encode(), headers)
    assert (found[0], commands.ran) == (403, [])


BINNED = subprocess.CompletedProcess(["/usr/bin/trash"], 0, "", "")
GONE = "that mix isn't there any more"
REFUSED = (
    "2026-12-16 18:57:57.832 trash[79358:3756245] # Error attempting to move /Users/dj/.crate/mixes/20261213-2100-house-journey to the"
    ' trash folder, Error Domain=NSCocoaErrorDomain Code=513 "“20261213-2100-house-journey” couldn’t be moved to the trash because you'
    ' don’t have permission to access it." UserInfo={NSURL=file:///Users/dj/.crate/mixes/20261213-2100-house-journey,'
    ' NSUserStringVariant=Trash, NSUnderlyingError=0x8d906c990 {Error Domain=NSOSStatusErrorDomain Code=-5000 "afpAccessDenied:'
    ' Insufficient access privileges for operation"}}\nTerminating due to errors.\n'
)


class Binning(Commands):
    def __init__(self, bin_dir: Path) -> None:
        super().__init__(BINNED)
        self.bin_dir = bin_dir

    def __call__(self, command: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        self.bin_dir.mkdir(exist_ok=True)
        Path(command[-1]).rename(self.bin_dir / Path(command[-1]).name)
        return super().__call__(command, timeout)


def test_moves_a_mix_to_the_bin(mixes: Config, tmp_path: Path) -> None:
    binning = Binning(tmp_path / "Bin")
    with serving(mixes, review.Jobs(unused), helpers=setup.Helpers(run=binning)) as port:
        deleted = post_json(port, "/api/mixes/delete", {"id": HOUSE})
    techno = {"id": TECHNO, "name": "Techno rise", "created": "2026-12-14T23:15:00", "seconds": 612.5, "tracks": 2, "clipped": False, "file": None}
    assert deleted == (200, {"deleted": HOUSE, "mixes": [techno]})
    assert binning.ran == [(["/usr/bin/trash", "--stopOnError", str(mixes.mixes_dir / HOUSE)], 30)]
    assert (tmp_path / "Bin" / HOUSE / "mix.mp3").read_bytes() == MP3


@pytest.mark.parametrize(
    ("payload", "status", "error"),
    [
        ({"id": "20261201-0000-missing"}, 404, GONE),
        ({"id": "20261214-2340-rendering"}, 404, GONE),
        ({"id": HOUSE.upper()}, 404, GONE),
        ({"id": "20261215-0000-linked"}, 404, GONE),
        ({"id": "20261215-0001-file"}, 404, GONE),
        ({"id": ".."}, 400, "bad mix id"),
        ({"id": "bad.id"}, 400, "bad mix id"),
        ({"id": f"{HOUSE}/mix.mp3"}, 400, "bad mix id"),
        ({"id": "not a mix"}, 400, "bad mix id"),
        ({"id": 42}, 400, "bad mix id"),
        ({}, 400, "bad mix id"),
        ([HOUSE], 400, "bad mix id"),
    ],
)
def test_moves_only_finished_mixes_to_the_bin(mixes: Config, payload: Json, status: int, error: str) -> None:
    (mixes.mixes_dir / "20261215-0000-linked").symlink_to(mixes.mixes_dir / HOUSE)
    (mixes.mixes_dir / "20261215-0001-file").write_text("{}")
    commands = Commands(BINNED)
    with serving(mixes, review.Jobs(unused), helpers=setup.Helpers(run=commands)) as port:
        assert post_json(port, "/api/mixes/delete", payload) == (status, {"error": error})
    assert commands.ran == []


@pytest.mark.parametrize("mix_id", ["20261214-2340-rendering", HOUSE])
def test_leaves_a_mix_alone_while_it_is_being_made(mixes: Config, mix_id: str) -> None:
    (mixes.mixes_dir / mix_id / ".owner").write_text(str(os.getpid()))
    commands = Commands(BINNED)
    with serving(mixes, review.Jobs(unused), helpers=setup.Helpers(run=commands)) as port:
        assert post_json(port, "/api/mixes/delete", {"id": mix_id}) == (409, {"error": "that mix is still being made"})
    assert commands.ran == []


@pytest.mark.parametrize(
    ("outcome", "error"),
    [
        (
            subprocess.CompletedProcess(["/usr/bin/trash"], 5, "", REFUSED),
            "“20261213-2100-house-journey” couldn’t be moved to the trash because you don’t have permission to access it.",
        ),
        (subprocess.CompletedProcess(["/usr/bin/trash"], 5, "", ""), "/usr/bin/trash stopped with exit code 5"),
        (FileNotFoundError(2, "No such file or directory"), "[Errno 2] No such file or directory"),
        (subprocess.TimeoutExpired(["/usr/bin/trash"], 30), "Command '['/usr/bin/trash']' timed out after 30 seconds"),
    ],
)
def test_explains_when_a_mix_cannot_go_in_the_bin(mixes: Config, outcome: subprocess.CompletedProcess[str] | Exception, error: str) -> None:
    with serving(mixes, review.Jobs(unused), helpers=setup.Helpers(run=Commands(outcome))) as port:
        refused = post_json(port, "/api/mixes/delete", {"id": HOUSE})
    assert refused == (500, {"error": f"couldn't move it to the Bin: {error}"})
    assert (mixes.mixes_dir / HOUSE / "mix.json").is_file()


@pytest.mark.parametrize(("host", "content_type", "status"), [("rebind.example:{port}", "application/json", 403), ("127.0.0.1:{port}", "text/plain", 415)])
def test_bins_nothing_for_requests_another_site_could_send(mixes: Config, host: str, content_type: str, status: int) -> None:
    commands = Commands(BINNED)
    with serving(mixes, review.Jobs(unused), helpers=setup.Helpers(run=commands)) as port:
        headers = {"Host": host.format(port=port), "Content-Type": content_type}
        found = request(port, "/api/mixes/delete", "POST", json.dumps({"id": HOUSE}).encode(), headers)
    assert (found[0], commands.ran) == (status, [])


def built_ui(tmp_path: Path) -> Config:
    web = tmp_path / "web"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text('<!doctype html><div id="app"></div><script type="module" src="/assets/index-Ab12.js"></script>')
    (web / "assets" / "index-Ab12.js").write_text("console.log('crate')")
    (web / "assets" / "index-Cd34.css").write_text("body{}")
    (web / "assets" / "vga-Ef56.woff").write_bytes(b"wOFF")
    (web / "favicon.svg").write_text("<svg/>")
    (tmp_path / "secret.txt").write_text("not for the page")
    return Config(home=tmp_path, roots=(), web_root=web)


@pytest.mark.parametrize(
    ("path", "content_type", "cache"),
    [
        ("/", "text/html; charset=utf-8", "no-cache"),
        ("/assets/index-Ab12.js", "text/javascript; charset=utf-8", "public, max-age=31536000, immutable"),
        ("/assets/index-Cd34.css", "text/css; charset=utf-8", "public, max-age=31536000, immutable"),
        ("/assets/vga-Ef56.woff", "font/woff", "public, max-age=31536000, immutable"),
        ("/favicon.svg", "image/svg+xml", "no-cache"),
    ],
)
def test_serves_the_built_ui(tmp_path: Path, path: str, content_type: str, cache: str) -> None:
    config = built_ui(tmp_path)
    with serving(config, review.Jobs(unused)) as port:
        status, headers, body = request(port, path)
    assert (status, headers["content-type"], headers["cache-control"]) == (200, content_type, cache)
    assert body == (config.web_root / ("index.html" if path == "/" else path.lstrip("/"))).read_bytes()


@pytest.mark.parametrize("path", ["/assets/missing.js", "/assets/..%2Fsecret.txt", "/assets/.hidden", "/..%2Fsecret.txt", "/secret.txt", "/assets/", "/classic"])
def test_serves_nothing_outside_the_built_ui(tmp_path: Path, path: str) -> None:
    with serving(built_ui(tmp_path), review.Jobs(unused)) as port:
        status, _, body = request(port, path)
    assert status == 404
    assert b"not for the page" not in body


def test_explains_how_to_build_the_ui_when_it_is_missing(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=(), web_root=tmp_path / "web")
    with serving(config, review.Jobs(unused)) as port:
        status, headers, body = request(port, "/")
    assert (status, headers["content-type"]) == (503, "text/html; charset=utf-8")
    assert b"Crate's review page hasn't been built yet" in body
    assert b"npm --prefix ui run build" in body
    assert b"classic" not in body


@pytest.mark.parametrize("host", ["rebind.example:{port}", "192.168.1.5:{port}", "localhost:1", ""])
def test_refuses_requests_addressed_to_another_host(mixes: Config, host: str) -> None:
    pipeline = Pipeline(fake_steps.unexpected)
    with serving(mixes, review.Jobs(unused), pipeline) as port:
        found = request(port, "/api/mixes", headers={"Host": host.format(port=port)})
        sent = {"Host": host.format(port=port), "Content-Type": "application/json"}
        posted = request(port, "/api/runs", "POST", b'{"runs": []}', sent)
        started = request(port, "/api/pipeline", "POST", b'{"steps": ["scan"]}', sent)
    assert (found[0], posted[0], started[0], pipeline.status()) == (403, 403, 403, Status())


@pytest.mark.parametrize("host", ["127.0.0.1:{port}", "localhost:{port}"])
def test_answers_requests_addressed_to_the_review_server(mixes: Config, host: str) -> None:
    with serving(mixes, review.Jobs(unused)) as port:
        assert request(port, "/api/mixes", headers={"Host": host.format(port=port)})[0] == 200


def test_leaves_no_partial_snippet_behind_when_transcoding_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    source = tmp_path / "tune.flac"
    source.write_bytes(b"not really audio")

    def interrupted(command: list[str], **_: object) -> None:
        Path(command[-1]).write_bytes(b"half an mp3")
        raise subprocess.TimeoutExpired(command, 60)

    monkeypatch.setattr(review.subprocess, "run", interrupted)
    with pytest.raises(subprocess.TimeoutExpired):
        review.snippet(config, str(source), 300.0)
    assert list(config.snippets_dir.iterdir()) == []


def test_merges_run_saves_with_runs_saved_elsewhere(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    friday: runs.Run = {"id": "run-1", "name": "Friday", "tracks": ["/1", "/2"]}
    late: runs.Run = {"id": "mix-20261215-0300-late-one", "name": "Late one", "tracks": ["/3"]}
    runs.save(config.runs_path, config.backups_dir, [friday, late])
    body = json.dumps({"runs": [{**friday, "name": "Friday night"}], "deleted": []}).encode()
    with serving(config, review.Jobs(unused)) as port:
        status, _, answer = request(port, "/api/runs", "POST", body, {"Content-Type": "application/json"})
    assert (status, json.loads(answer)) == (200, {"saved": 2, "runs": [{**friday, "name": "Friday night"}, late]})


def test_stopping_cancels_a_running_mix_and_waits_for_it_to_clean_up(mixes: Config) -> None:
    started = threading.Event()
    unwound = threading.Event()

    def runner(config: Config, options: MixOptions, progress: review.Progress) -> Path:
        started.set()
        try:
            while True:
                progress("rendering 1/15", 0.4)
                time.sleep(0.01)
        finally:
            unwound.set()

    jobs = review.Jobs(runner)
    jobs.start(mixes, MixOptions())
    assert started.wait(5)
    jobs.stop()
    assert unwound.is_set()
    assert (jobs.status().state, jobs.status().error) == ("failed", "the review server stopped")


def test_stops_the_mix_being_made_when_asked_and_makes_the_next_one(mixes: Config) -> None:
    reported = threading.Event()
    unwound = threading.Event()

    def runner(config: Config, options: MixOptions, progress: review.Progress) -> Path:
        if options.name == "next":
            return config.mixes_dir / "20261215-0100-next"
        try:
            while True:
                progress("rendering 1/15", 0.4)
                reported.set()
                time.sleep(0.01)
        finally:
            unwound.set()

    with serving(mixes, review.Jobs(runner)) as port:
        assert post(port, {"family": "House"})[0] == 202
        assert reported.wait(5)
        assert post(port, {}, "/api/mixes/stop") == (200, {"state": "running", "stage": "stopping", "share": 0.4, "mix": None, "error": None, "kind": "mix"})
        assert settled(port) == {"state": "stopped", "stage": "stopping", "share": 0.4, "mix": None, "error": None, "kind": "mix"}
        assert unwound.is_set()
        assert post(port, {"name": "next"})[0] == 202
        assert settled(port) == {"state": "done", "stage": "done", "share": 1.0, "mix": "20261215-0100-next", "error": None, "kind": "mix"}


def test_prepares_a_family_ahead_as_a_job_that_can_be_stopped(mixes: Config) -> None:
    received: list[tuple[Config, str | None]] = []
    reported = threading.Event()

    def preparer(config: Config, family: str | None, progress: review.Progress) -> str:
        received.append((config, family))
        if family == "Techno":
            progress("analysing 2/40", 0.05)
            return "40 tracks: 38 ready, 2 unsteady"
        reported.set()
        while True:
            progress("analysing 1/40", 0.0)
            time.sleep(0.01)

    with serving(mixes, review.Jobs(unused, preparer)) as port:
        assert post(port, {"family": "Techno"}, "/api/mixes/prepare") == (
            202,
            {"state": "running", "stage": "starting", "share": 0.0, "mix": None, "error": None, "kind": "prepare"},
        )
        assert settled(port) == {"state": "done", "stage": "40 tracks: 38 ready, 2 unsteady", "share": 1.0, "mix": None, "error": None, "kind": "prepare"}
        assert post(port, {"family": None}, "/api/mixes/prepare")[0] == 202
        assert reported.wait(5)
        assert post(port, {"family": "House"}, "/api/mixes/prepare")[0] == 409
        assert post(port, {}, "/api/mixes/stop")[0] == 200
        assert settled(port)["state"] == "stopped"
    assert received == [(mixes, "Techno"), (mixes, None)]


def test_prepares_the_family_asked_for_and_sums_up_what_it_found(mixes: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[tuple[str | None, int | None]] = []
    heard: list[str] = []

    def prepare(config: Config, family: str | None, limit: int | None, progress: review.Progress) -> dict[str, None]:
        asked.append((family, limit))
        progress("analysing 1/2", 0.0)
        return {"/music/a.mp3": None, "/music/b.mp3": None}

    monkeypatch.setattr(generate, "prepare", prepare)
    assert review.prepare_family(mixes, "House", lambda stage, _: heard.append(stage)) == "2 tracks: 2 unanalysable"
    assert (asked, heard) == ([("House", None)], ["analysing 1/2"])


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        ({"family": "Jazz"}, f"family must be one of {', '.join(roles.FAMILIES)}"),
        ({"family": 3}, "family can't be 3"),
        ([1], "send the family to prepare as a JSON object"),
    ],
)
def test_rejects_a_family_it_cannot_prepare(mixes: Config, payload: Json, error: str) -> None:
    jobs = review.Jobs(unused)
    with serving(mixes, jobs) as port:
        assert post(port, payload, "/api/mixes/prepare") == (400, {"error": error})
    assert jobs.status() == review.Job()


def test_keeps_a_mix_that_was_written_before_the_stop_arrived(mixes: Config) -> None:
    written = threading.Event()
    asked = threading.Event()

    def runner(config: Config, options: MixOptions, progress: review.Progress) -> Path:
        progress("writing the tracklist", 0.95)
        written.set()
        assert asked.wait(5)
        progress("done", 1.0)
        return config.mixes_dir / "20261215-0100-house-journey"

    with serving(mixes, review.Jobs(runner)) as port:
        assert post(port, {"family": "House"})[0] == 202
        assert written.wait(5)
        assert post(port, {}, "/api/mixes/stop") == (200, {"state": "running", "stage": "stopping", "share": 0.95, "mix": None, "error": None, "kind": "mix"})
        asked.set()
        assert settled(port) == {"state": "done", "stage": "done", "share": 1.0, "mix": "20261215-0100-house-journey", "error": None, "kind": "mix"}


def test_stopping_when_no_mix_is_being_made_changes_nothing(mixes: Config) -> None:
    with serving(mixes, review.Jobs(unused)) as port:
        assert post(port, {}, "/api/mixes/stop") == (200, {"state": "idle", "stage": "", "share": 0.0, "mix": None, "error": None, "kind": "mix"})


def step(name: str, label: str, state: str = "waiting", **fields: Json) -> dict[str, Json]:
    blank: dict[str, Json] = {"share": None, "message": None, "summary": None, "started": None, "finished": None}
    return {"name": name, "label": label, "state": state, **blank, **fields}


def watched(port: int, check: Callable[[Json], bool]) -> Json:
    for _ in range(500):
        status = get_json(port, "/api/pipeline")
        if check(status):
            return status
        time.sleep(0.01)
    raise AssertionError("the pipeline never got there")


def test_runs_the_pipeline_from_the_page(tmp_path: Path) -> None:
    release = tmp_path / "release"
    scripts = {"scan": printing("@progress 0.500 scanning 1/2", "scanned 2 tracks"), "cluster": fake_steps.WAITING}
    scanned = step("scan", "Scan", "done", share=1.0, message="scanning 1/2", summary="scanned 2 tracks", started=STAMP, finished=STAMP)
    clustering = step("cluster", "Cluster", "running", share=0.5, message="grouping vibes", started=STAMP)
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), fake_steps.pipeline(scripts, str(release))) as port:
        assert get_json(port, "/api/pipeline") == {"state": "idle", "steps": [], "log": [], "error": None}
        assert post(port, {"steps": ["cluster", "scan"]}, "/api/pipeline") == (
            202,
            {"state": "running", "steps": [step("scan", "Scan"), step("cluster", "Cluster")], "log": [], "error": None},
        )
        running = {"state": "running", "steps": [scanned, clustering], "log": ["scanned 2 tracks"], "error": None}
        assert watched(port, lambda status: status["steps"][1]["share"] is not None) == running
        assert post(port, {"steps": ["export"]}, "/api/pipeline") == (409, running)
        release.touch()
        assert watched(port, lambda status: status["state"] != "running") == {
            "state": "done",
            "steps": [scanned, {**clustering, "state": "done", "share": 1.0, "summary": "6 vibe playlists", "finished": STAMP}],
            "log": ["scanned 2 tracks", "6 vibe playlists"],
            "error": None,
        }


@pytest.mark.parametrize(("body", "log"), [({"steps": ["analyse"]}, ["analyse"]), ({"steps": ["analyse"], "retry": True}, ["analyse --retry-errors"])])
def test_retries_failed_tracks_from_the_page_when_asked(tmp_path: Path, body: Json, log: list[str]) -> None:
    pipeline = Pipeline(lambda name: [sys.executable, "-c", "import sys; print(*sys.argv[1:])", name], clock=lambda: STAMP)
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), pipeline) as port:
        assert post(port, body, "/api/pipeline")[0] == 202
        assert watched(port, lambda status: status["state"] != "running")["log"] == log


def test_stops_the_pipeline_from_the_page(tmp_path: Path) -> None:
    pipeline = fake_steps.pipeline({"scan": fake_steps.SLEEPER, "discogs": printing("never")})
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), pipeline) as port:
        assert post(port, {"steps": ["scan", "discogs"]}, "/api/pipeline")[0] == 202
        line = watched(port, lambda status: bool(status["log"]))["log"][0]
        assert post(port, {}, "/api/pipeline/stop") == (
            200,
            {
                "state": "stopped",
                "steps": [
                    step("scan", "Scan", "stopped", summary=line, started=STAMP, finished=STAMP),
                    step("discogs", "Discogs", "skipped"),
                ],
                "log": [line],
                "error": None,
            },
        )
    assert all(fake_steps.gone(int(pid)) for pid in line.split())


def test_stopping_an_idle_pipeline_answers_with_its_status(tmp_path: Path) -> None:
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused)) as port:
        assert post(port, {}, "/api/pipeline/stop") == (200, {"state": "idle", "steps": [], "log": [], "error": None})


def grids_watched(port: int, check: Callable[[Json], bool]) -> Json:
    for _ in range(500):
        status = get_json(port, "/api/grids")
        if check(status):
            return status
        time.sleep(0.01)
    raise AssertionError("the beat grids never got there")


def test_finds_beat_grids_from_the_page(tmp_path: Path) -> None:
    beats = fake_steps.beats(printing("@progress 0.500 analysing 1/2 tracks", "Analysed 2 tracks, 1 with a beat grid"))
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), beats=beats) as port:
        assert get_json(port, "/api/grids") == {"state": "idle", "steps": [], "log": [], "error": None, "waiting": 0}
        assert post(port, {}, "/api/grids") == (
            202,
            {"state": "running", "steps": [step("grids", "Beat grids")], "log": [], "error": None},
        )
        done = grids_watched(port, lambda status: status["state"] != "running")
    assert (done["state"], done["steps"][0]["summary"]) == ("done", "Analysed 2 tracks, 1 with a beat grid")


def test_waits_for_a_library_update_before_finding_beat_grids(tmp_path: Path) -> None:
    pipeline = fake_steps.pipeline({"scan": fake_steps.SLEEPER})
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), pipeline) as port:
        assert post(port, {"steps": ["scan"]}, "/api/pipeline")[0] == 202
        assert post(port, {}, "/api/grids") == (409, {"error": review.UPDATING})
        post(port, {}, "/api/pipeline/stop")


def test_has_no_re_sort_to_undo_at_first(tmp_path: Path) -> None:
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused)) as port:
        assert get_json(port, "/api/resort") == {"undo": None}
        assert post(port, {}, "/api/resort/undo") == (404, {"error": resort.NOTHING_TO_UNDO})


def test_holds_off_re_sorting_while_the_library_is_being_updated(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    pipeline = fake_steps.pipeline({"scan": fake_steps.SLEEPER})
    try:
        with serving(config, review.Jobs(unused), pipeline) as port:
            assert post(port, {"steps": ["scan"]}, "/api/pipeline")[0] == 202
            refused = post(port, {"token": "", "vibes": [], "merge_coherence": 0.8}, "/api/resort/apply")
    finally:
        pipeline.stop()
    assert (refused, config.curated_path.exists()) == ((409, {"error": review.UPDATING}), False)


@pytest.mark.parametrize(
    ("payload", "status", "error"),
    [({"token": "stale", "vibes": [], "merge_coherence": 0.8}, 409, resort.CHANGED), ({"vibes": []}, 400, resort.SEND_PREVIEW)],
)
def test_re_sorts_only_from_a_current_preview(tmp_path: Path, payload: Json, status: int, error: str) -> None:
    config = Config(home=tmp_path, roots=())
    config.playlists_path.write_text(json.dumps(review.UNBUILT_LIBRARY))
    with serving(config, review.Jobs(unused)) as port:
        assert post(port, payload, "/api/resort/apply") == (status, {"error": error})


def test_holds_off_re_sorting_a_library_that_has_never_been_sorted(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    with serving(config, review.Jobs(unused)) as port:
        assert post(port, {}, "/api/resort") == (409, {"error": resort.NOT_BUILT})
        assert post(port, {"token": "", "vibes": [], "merge_coherence": 0.8}, "/api/resort/apply") == (409, {"error": resort.NOT_BUILT})
    assert not config.playlists_path.exists()


def test_re_sorts_and_undoes_from_the_page(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(36))
    monkeypatch.setattr(heads, "predict", lambda models_dir, tracks, head: np.zeros(len(tracks), dtype=np.float32))
    saved = [{"name": "Sunday", "folder": "Mine", "tracks": ["/music/0.flac"]}]
    config.curated_path.write_text(json.dumps(saved))
    config.playlists_path.write_text(json.dumps({"vibes": [{"id": "curated-0", **saved[0]}], "mixes": [], "merge_coherence": 0.8}))
    with serving(config, review.Jobs(unused)) as port:
        preview = post(port, {}, "/api/resort")[1]
        assert post(port, {key: preview[key] for key in ("token", "vibes", "merge_coherence")}, "/api/resort/apply") == (200, {"saved": 2})
        assert get_json(port, "/api/resort")["undo"]["crates"] == 1
        assert post(port, {}, "/api/resort/undo") == (200, {"saved": 1})
        assert get_json(port, "/api/resort") == {"undo": None}
    assert json.loads(config.curated_path.read_text()) == saved


def test_a_library_update_pauses_the_beat_grids_and_carries_them_on_after(tmp_path: Path) -> None:
    release = tmp_path / "release"
    beats = fake_steps.beats(fake_steps.SLEEPER)
    pipeline = fake_steps.pipeline({"cluster": fake_steps.WAITING}, str(release), then=beats.resume)
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), pipeline, beats=beats) as port:
        assert post(port, {}, "/api/grids")[0] == 202
        pids = [int(pid) for pid in grids_watched(port, lambda status: bool(status["log"]))["log"][0].split()]
        assert post(port, {"steps": ["cluster"]}, "/api/pipeline")[0] == 202
        assert get_json(port, "/api/grids")["state"] == "stopped"
        assert all(fake_steps.gone(pid) for pid in pids)
        release.touch()
        resumed = grids_watched(port, lambda status: status["state"] == "running" and bool(status["log"]))
        assert resumed["steps"] == [step("grids", "Beat grids", "running", summary=resumed["log"][0], started=STAMP)]
        post(port, {}, "/api/grids/stop")


def test_a_bad_library_update_leaves_the_beat_grids_running(tmp_path: Path) -> None:
    beats = fake_steps.beats(fake_steps.SLEEPER)
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), beats=beats) as port:
        assert post(port, {}, "/api/grids")[0] == 202
        assert post(port, {"steps": ["tidy"]}, "/api/pipeline")[0] == 400
        assert get_json(port, "/api/grids")["state"] == "running"
        post(port, {}, "/api/grids/stop")


def test_stops_the_beat_grids_from_the_page(tmp_path: Path) -> None:
    beats = fake_steps.beats(fake_steps.SLEEPER)
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), beats=beats) as port:
        assert post(port, {}, "/api/grids")[0] == 202
        line = grids_watched(port, lambda status: bool(status["log"]))["log"][0]
        assert post(port, {}, "/api/grids/stop")[1]["state"] == "stopped"
    assert all(fake_steps.gone(int(pid)) for pid in line.split())


CHOOSE_STEPS = "choose one or more steps: scan, discogs, analyse, cluster, export"


@pytest.mark.parametrize(
    ("path", "body", "content_type", "status", "error"),
    [
        ("/api/pipeline", b'{"steps": []}', "application/json", 400, CHOOSE_STEPS),
        ("/api/pipeline", b"{}", "application/json", 400, CHOOSE_STEPS),
        ("/api/pipeline", b'["scan"]', "application/json", 400, CHOOSE_STEPS),
        ("/api/pipeline", b'{"steps": ["scan", "tidy"]}', "application/json", 400, 'unknown step "tidy"'),
        ("/api/pipeline", b'{"steps": ["scan", "scan"]}', "application/json", 400, "scan is listed more than once"),
        ("/api/pipeline", b'{"steps": ["analyse"], "retry": "yes"}', "application/json", 400, "retry must be true or false"),
        ("/api/pipeline", b'{"steps": ', "application/json", 400, "send a JSON body"),
        ("/api/pipeline", b'{"steps": ["scan"]}', "text/plain", 415, "send JSON"),
        ("/api/pipeline/stop", b"", "application/json", 400, "send a JSON body"),
        ("/api/pipeline/stop", b"{}", "text/plain", 415, "send JSON"),
    ],
)
def test_rejects_bad_pipeline_requests(tmp_path: Path, path: str, body: bytes, content_type: str, status: int, error: str) -> None:
    pipeline = Pipeline(fake_steps.unexpected)
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), pipeline) as port:
        found, _, answer = request(port, path, "POST", body, {"Content-Type": content_type})
    assert (found, json.loads(answer)) == (status, {"error": error})
    assert pipeline.status() == Status()


def test_winding_down_stops_the_running_pipeline(capsys: pytest.CaptureFixture[str]) -> None:
    pipeline = fake_steps.pipeline({"scan": fake_steps.SLEEPER})
    pipeline.start(["scan"])
    pids = [int(pid) for pid in fake_steps.logged(pipeline).log[0].split()]
    review.wind_down(review.Jobs(unused), pipeline, sticks.Sticks(), fake_steps.beats())
    assert (pipeline.status().state, capsys.readouterr().out) == ("stopped", "Stopping the pipeline…\n")
    assert all(fake_steps.gone(pid) for pid in pids)


def test_winds_down_quietly_when_nothing_runs(capsys: pytest.CaptureFixture[str]) -> None:
    review.wind_down(review.Jobs(unused), Pipeline(fake_steps.unexpected), sticks.Sticks(), fake_steps.beats())
    assert capsys.readouterr().out == ""


def test_winding_down_stops_the_beat_grids(capsys: pytest.CaptureFixture[str]) -> None:
    beats = fake_steps.beats(fake_steps.SLEEPER)
    beats.job.start(["grids"])
    pids = [int(pid) for pid in fake_steps.logged(beats.job).log[0].split()]
    review.wind_down(review.Jobs(unused), Pipeline(fake_steps.unexpected), sticks.Sticks(), beats)
    assert (beats.job.status().state, capsys.readouterr().out) == ("stopped", "Stopping the beat grids; the next run carries on from here…\n")
    assert all(fake_steps.gone(pid) for pid in pids)


class ClosedPipe(io.StringIO):
    def write(self, text: str) -> int:
        raise BrokenPipeError(errno.EPIPE, "Broken pipe")


def endless(config: Config, options: MixOptions, progress: review.Progress) -> Path:
    while True:
        progress("rendering 1/15", 0.4)
        time.sleep(0.01)


def test_winds_down_even_when_no_one_reads_its_output(mixes: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    pipeline = fake_steps.pipeline({"scan": fake_steps.SLEEPER})
    pipeline.start(["scan"])
    pids = [int(pid) for pid in fake_steps.logged(pipeline).log[0].split()]
    jobs = review.Jobs(endless)
    jobs.start(mixes, MixOptions())
    monkeypatch.setattr(sys, "stdout", ClosedPipe())
    review.wind_down(jobs, pipeline, sticks.Sticks(), fake_steps.beats())
    assert (pipeline.status().state, jobs.status().error) == ("stopped", review.STOPPED)
    assert all(fake_steps.gone(pid) for pid in pids)


SERVING = """
import signal, sys
from pathlib import Path

import fake_steps
from crate import review
from crate.config import Config

signal.signal(signal.SIGINT, signal.default_int_handler)
pipeline = fake_steps.pipeline({"scan": getattr(fake_steps, sys.argv[2])}, grace=float(sys.argv[3]))
pipeline.start(["scan"])
print(fake_steps.logged(pipeline).log[0], flush=True)
review.serve(Config(home=Path(sys.argv[1]), roots=()), 0, sys.stdin.fileno(), pipeline=pipeline)
print(pipeline.status().state, flush=True)
"""
STOPS: dict[str, Callable[[subprocess.Popen[str]], None]] = {
    "SIGINT": lambda server: server.send_signal(signal.SIGINT),
    "SIGTERM": lambda server: server.send_signal(signal.SIGTERM),
    "closed input": lambda server: server.stdin.close() if server.stdin else None,
}


@contextmanager
def review_server(home: Path, step: str = "SLEEPER", grace: float = GRACE_SECONDS) -> Iterator[subprocess.Popen[str]]:
    command = [sys.executable, "-c", SERVING, str(home), step, str(grace)]
    with subprocess.Popen(command, cwd=Path(__file__).parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
        try:
            yield process
        finally:
            process.kill()


@contextmanager
def review_process(home: Path, *flags: str) -> Iterator[subprocess.Popen[str]]:
    command = [sys.executable, "-c", "from crate import cli; cli.main()", "review", "--port", "0", *flags]
    environment = {**os.environ, "CRATE_HOME": str(home)}
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=environment) as process:
        try:
            yield process
        finally:
            process.kill()


@pytest.mark.parametrize("stop", STOPS)
def test_stopping_the_server_stops_the_pipeline(tmp_path: Path, stop: str) -> None:
    with review_server(tmp_path) as server:
        assert server.stdout is not None
        pids = [int(pid) for pid in server.stdout.readline().split()]
        address = re.search(r"http://127\.0\.0\.1:(\d+)/", server.stdout.readline())
        assert address is not None
        assert get_json(int(address[1]), "/api/pipeline")["state"] == "running"
        STOPS[stop](server)
        assert (server.wait(10), server.stdout.read()) == (0, "Stopping the pipeline…\nstopped\n")
    assert all(fake_steps.gone(pid) for pid in pids)


@pytest.mark.parametrize("name", ["SIGINT", "SIGTERM"])
def test_stops_cleanly_when_told_to_stop_as_soon_as_it_says_where_it_is(tmp_path: Path, name: str) -> None:
    with review_server(tmp_path, "STUBBORN", grace=1.0) as server:
        assert server.stdout is not None
        pids = [int(pid) for pid in server.stdout.readline().split()]
        assert re.search(r"http://127\.0\.0\.1:(\d+)/", server.stdout.readline())
        server.send_signal(signal.Signals[name])
        assert (server.wait(10), server.stdout.read()) == (0, "Stopping the pipeline…\nstopped\n")
    assert all(fake_steps.gone(pid) for pid in pids)


@pytest.mark.parametrize("name", ["SIGINT", "SIGTERM"])
def test_a_second_signal_lets_the_server_finish_stopping(tmp_path: Path, name: str) -> None:
    with review_server(tmp_path, "STUBBORN", grace=1.0) as server:
        assert server.stdout is not None
        pids = [int(pid) for pid in server.stdout.readline().split()]
        address = re.search(r"http://127\.0\.0\.1:(\d+)/", server.stdout.readline())
        assert address is not None
        assert get_json(int(address[1]), "/api/pipeline")["state"] == "running"
        server.send_signal(signal.Signals[name])
        assert server.stdout.readline() == "Stopping the pipeline…\n"
        server.send_signal(signal.Signals[name])
        assert (server.wait(10), server.stdout.read()) == (0, "stopped\n")
    assert all(fake_steps.gone(pid) for pid in pids)


def test_leaves_the_run_so_far_out_of_what_goes_next(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(6))
    with serving(config, review.Jobs(unused)) as port:
        everything = [item["path"] for item in get_json(port, "/api/next?path=/music/0.flac")["suggestions"]]
        query = urllib.parse.urlencode([("path", "/music/0.flac"), ("run", "/music/0.flac"), ("run", everything[0])])
        rest = [item["path"] for item in get_json(port, f"/api/next?{query}")["suggestions"]]
    assert (len(everything), rest) == (5, everything[1:])


def test_counts_the_library_like_crate_status(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("CRATE_HOME", str(tmp_path))
    seeded.database(tmp_path / "state.db")
    cli.main(["status"])
    printed = {
        label.strip().replace(" ", "_"): int(count) for label, count in (line.split(":") for line in capsys.readouterr().out.splitlines())
    }
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused)) as port:
        counted = get_json(port, "/api/status")
    assert {name: counted[name] for name in printed} == printed == seeded.COUNTS


@pytest.mark.parametrize(("installed", "shown"), [("1.12.0", "1.12.0"), ("1.29.0b0", "1.29.0-beta"), ("0.1.0", "0.1.0")])
def test_names_the_installed_version_as_its_release_does(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, installed: str, shown: str) -> None:
    monkeypatch.setattr(review.metadata, "version", {"crate": installed}.__getitem__)
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused)) as port:
        assert get_json(port, "/api/version") == {"version": shown}


def test_reports_playlists_and_the_last_export(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    with serving(config, review.Jobs(unused)) as port:
        before = get_json(port, "/api/status")
        config.playlists_path.write_text('{"vibes": [], "mixes": []}')
        config.rekordbox_xml_path.write_text("<DJ_PLAYLISTS/>")
        os.utime(config.rekordbox_xml_path, (1765836000, 1765836000))
        after = get_json(port, "/api/status")
    exported = datetime.fromisoformat(after["last_export"])
    assert before == {
        **dict.fromkeys(seeded.COUNTS, 0),
        "playlists": False,
        "last_export": None,
        "rekordbox": str(config.rekordbox_xml_path),
        "analysis_failures": [],
    }
    assert (after["playlists"], exported.timestamp(), exported.utcoffset() is not None) == (True, 1765836000, True)


@pytest.mark.parametrize(
    ("shown", "failures"),
    [
        (100, [{"path": "/music/b.flac", "error": "decoder crashed"}, {"path": "/music/d.wav", "error": "shorter than 10 seconds"}]),
        (1, [{"path": "/music/b.flac", "error": "decoder crashed"}]),
    ],
)
def test_names_the_first_tracks_that_could_not_be_analysed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, shown: int, failures: list[Json]) -> None:
    config = Config(home=tmp_path, roots=())
    seeded.database(config.database_path)
    connection = db.connect(config.database_path)
    connection.execute("UPDATE analysis SET error = 'decoder crashed' WHERE path = '/music/b.flac'")
    connection.commit()
    monkeypatch.setattr(review, "FAILURES_SHOWN", shown)
    with serving(config, review.Jobs(unused)) as port:
        assert get_json(port, "/api/status")["analysis_failures"] == failures


@pytest.mark.parametrize(
    ("path", "shown"),
    [
        (Path.home() / ".crate" / "rekordbox.xml", "~/.crate/rekordbox.xml"),
        (Path("/Volumes/Music/rekordbox.xml"), "/Volumes/Music/rekordbox.xml"),
    ],
)
def test_shows_paths_in_the_home_folder_with_a_tilde(path: Path, shown: str) -> None:
    assert review.shown(path) == shown


def test_stops_when_its_input_closes(tmp_path: Path) -> None:
    with review_process(tmp_path, "--stop-with-stdin") as process:
        assert process.stdin and process.stdout
        address = re.search(r"http://127\.0\.0\.1:(\d+)/", process.stdout.readline())
        assert address is not None
        assert request(int(address[1]), "/api/settings")[0] == 200
        process.stdin.close()
        assert process.wait(10) == 0


class PipeClosedAfterFirstLine(io.StringIO):
    def write(self, text: str) -> int:
        if "\n" in self.getvalue():
            raise BrokenPipeError(errno.EPIPE, "Broken pipe")
        return super().write(text)


def test_stops_the_mix_being_made_when_its_input_closes_with_no_one_reading(mixes: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    started = threading.Event()
    unwound = threading.Event()

    def runner(config: Config, options: MixOptions, progress: review.Progress) -> Path:
        started.set()
        try:
            while True:
                progress("rendering 1/15", 0.4)
                time.sleep(0.01)
        finally:
            unwound.set()

    jobs = review.Jobs(runner)
    monkeypatch.setattr(sys, "stdout", PipeClosedAfterFirstLine())
    reading, writing = os.pipe()
    serving = threading.Thread(target=review.serve, args=(mixes, 0, reading, jobs))
    serving.start()
    jobs.start(mixes, MixOptions())
    assert started.wait(5)
    os.close(writing)
    serving.join(5)
    os.close(reading)
    assert not serving.is_alive()
    assert (unwound.is_set(), jobs.status().error) == (True, review.STOPPED)


def test_lists_the_sticks_plugged_in(tmp_path: Path) -> None:
    config = fake_sticks.library(tmp_path, {"/music/a.mp3": (fake_sticks.MP3_BYTES, 240.0)})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    usb = sticks.Sticks(inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), usb=usb) as port:
        found = get_json(port, "/api/usb")
    assert isinstance(found, dict)
    assert sorted(found) == ["estimates", "job", "last", "playlists", "volumes"]
    assert [(shown["name"], shown["usable"]) for shown in found["volumes"]] == [("TOMDJ", True)]
    assert found["estimates"]["mp3"] > found["estimates"]["aiff"] > fake_sticks.MP3_BYTES
    assert found["job"]["state"] == "idle"


def test_checks_a_stick_from_the_page(tmp_path: Path) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport()
    fake.carry_on.set()
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), usb=usb) as port:
        status, started = post_json(port, "/api/usb", {"target": str(path), "format": "mp3", "check": True})
        assert isinstance(started, dict)
        assert (status, started["state"], started["check"], started["format"], started["target"]) == (202, "running", True, "mp3", str(path))
        assert fake_sticks.settle(usb).state == "done"
        job = get_json(port, "/api/usb")["job"]
    assert (job["state"], job["plan"]["format"]) == ("done", "mp3")


def test_forgets_a_check_once_the_library_starts_updating(tmp_path: Path) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport()
    fake.carry_on.set()
    pipeline = fake_steps.pipeline({"scan": printing("Found 2 tracks")})
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), pipeline, usb=usb) as port:
        assert post_json(port, "/api/usb", {"target": str(path), "format": "aiff", "check": True})[0] == 202
        assert fake_sticks.settle(usb).plan is not None
        assert post(port, {"steps": ["scan"]}, "/api/pipeline")[0] == 202
        job = get_json(port, "/api/usb")["job"]
    fake_steps.settled(pipeline)
    assert (job["state"], job["check"], job["plan"]) == ("done", True, None)


def test_forgets_how_many_tracks_a_refused_write_would_take_off_once_the_library_starts_updating(tmp_path: Path) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport(failure=ExportError(["this would remove 480 of the 4264 tracks on TOMDJ"], dropping=480))
    fake.carry_on.set()
    pipeline = fake_steps.pipeline({"scan": printing("Found 2 tracks")})
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), pipeline, usb=usb) as port:
        assert post_json(port, "/api/usb", {"target": str(path), "format": "aiff"})[0] == 202
        assert fake_sticks.settle(usb).dropping == 480
        assert post(port, {"steps": ["scan"]}, "/api/pipeline")[0] == 202
        job = get_json(port, "/api/usb")["job"]
    fake_steps.settled(pipeline)
    assert (job["state"], job["dropping"]) == ("failed", 0)


def test_takes_tracks_off_a_stick_when_the_page_says_so(tmp_path: Path) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport()
    fake.carry_on.set()
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), usb=usb) as port:
        assert post_json(port, "/api/usb", {"target": str(path), "format": "aiff", "prune": 480})[0] == 202
        assert fake_sticks.settle(usb).state == "done"
    assert fake.ran == [(path, Options(format="aiff", prune_up_to=480))]


def test_writes_only_the_stick_the_page_picked(tmp_path: Path) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport()
    fake.carry_on.set()
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), usb=usb) as port:
        status, job = post_json(port, "/api/usb", {"target": str(path), "format": "aiff", "stick": "6E5F-1A2B"})
        assert fake_sticks.settle(usb).state == "done"
    assert (status, isinstance(job, dict) and job["stick"]) == (202, "6E5F-1A2B")
    assert fake.ran == [(path, Options(format="aiff", stick="6E5F-1A2B"))]


def test_writes_one_stick_at_a_time_from_the_page(tmp_path: Path) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport()
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), usb=usb) as port:
        assert post_json(port, "/api/usb", {"target": str(path), "format": "aiff"})[0] == 202
        assert fake.reached.wait(5)
        status, busy = post_json(port, "/api/usb", {"target": str(path), "format": "mp3", "check": True})
        fake.carry_on.set()
    assert isinstance(busy, dict)
    assert (status, busy["state"], busy["check"], busy["format"]) == (409, "running", False, "aiff")
    assert fake_sticks.settle(usb).state == "done"


@pytest.mark.parametrize(("check", "doing"), [(False, "written"), (True, "checked")])
def test_holds_off_updating_the_library_while_a_stick_is_in_use(tmp_path: Path, check: bool, doing: str) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport()
    pipeline = Pipeline(fake_steps.unexpected)
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), pipeline, usb=usb) as port:
        assert post_json(port, "/api/usb", {"target": str(path), "format": "aiff", "check": check})[0] == 202
        assert fake.reached.wait(5)
        refused = post(port, {"steps": ["scan"]}, "/api/pipeline")
        fake.carry_on.set()
    assert refused == (409, {"error": f"a stick is being {doing}: try again once that's done"})
    assert pipeline.status() == Status()
    assert fake_sticks.settle(usb).state == "done"


@pytest.mark.parametrize("check", [False, True])
def test_holds_off_using_a_stick_while_the_library_is_being_updated(tmp_path: Path, check: bool) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport()
    pipeline = fake_steps.pipeline({"scan": fake_steps.SLEEPER})
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    try:
        with serving(config, review.Jobs(unused), pipeline, usb=usb) as port:
            assert post(port, {"steps": ["scan"]}, "/api/pipeline")[0] == 202
            refused = post_json(port, "/api/usb", {"target": str(path), "format": "aiff", "check": check})
    finally:
        pipeline.stop()
    assert refused == (409, {"error": "your library is being updated: try again once that's done"})
    assert (fake.ran, usb.current().state) == ([], "idle")


@pytest.mark.parametrize(
    ("payload", "status", "error"),
    [
        ({"target": "/Volumes/ELSEWHERE", "format": "aiff"}, 404, sticks.NOT_PLUGGED_IN),
        ({"target": "{stick}", "format": "wav"}, 400, "format must be one of aiff, mp3"),
        ({"target": "{stick}/PIONEER", "format": "aiff"}, 404, sticks.NOT_PLUGGED_IN),
    ],
)
def test_writes_only_to_sticks_that_are_plugged_in(tmp_path: Path, payload: dict[str, str], status: int, error: str) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport()
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), usb=usb) as port:
        found = post_json(port, "/api/usb", {key: value.format(stick=path) for key, value in payload.items()})
    assert found == (status, {"error": error})
    assert (fake.ran, usb.current().state) == ([], "idle")


def test_stops_writing_the_stick_from_the_page(tmp_path: Path) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport(held=True)
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), usb=usb) as port:
        post_json(port, "/api/usb", {"target": str(path), "format": "aiff"})
        assert fake.reached.wait(5)
        status, stopping = post_json(port, "/api/usb/stop", {})
        fake.carry_on.set()
    assert isinstance(stopping, dict)
    assert (status, stopping["state"], stopping["step"]) == (200, "running", sticks.STOPPING)
    assert fake_sticks.settle(usb).state == "stopped"


def test_ejects_a_stick_from_the_page(tmp_path: Path) -> None:
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    commands = Commands(subprocess.CompletedProcess(["diskutil"], 0, "Volume TOMDJ on disk4s1 ejected\n", ""))
    usb = sticks.Sticks(inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), helpers=setup.Helpers(run=commands), usb=usb) as port:
        found = post_json(port, "/api/usb/eject", {"target": str(path)})
    assert found == (200, {"ejected": str(path)})
    assert commands.ran == [(["diskutil", "eject", str(path)], sticks.EJECT_SECONDS)]


def test_says_why_a_stick_would_not_eject(tmp_path: Path) -> None:
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    refused = "Unmount of disk4 failed: at least one volume could not be unmounted"
    commands = Commands(subprocess.CompletedProcess(["diskutil"], 1, "", f"{refused}\n"))
    usb = sticks.Sticks(inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(Config(home=tmp_path, roots=()), review.Jobs(unused), helpers=setup.Helpers(run=commands), usb=usb) as port:
        found = post_json(port, "/api/usb/eject", {"target": str(path)})
    assert found == (500, {"error": f"couldn't eject it: {refused}"})


def test_ejects_only_sticks_that_are_plugged_in_and_not_being_written(tmp_path: Path) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    commands = Commands(subprocess.CompletedProcess(["diskutil"], 0, "", ""))
    fake = fake_sticks.FakeExport()
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, inspect=fake_sticks.stick, mounts=lambda: [path])
    with serving(config, review.Jobs(unused), helpers=setup.Helpers(run=commands), usb=usb) as port:
        elsewhere = post_json(port, "/api/usb/eject", {"target": "/Volumes/ELSEWHERE"})
        post_json(port, "/api/usb", {"target": str(path), "format": "aiff"})
        assert fake.reached.wait(5)
        writing = post_json(port, "/api/usb/eject", {"target": str(path)})
        fake.carry_on.set()
    assert elsewhere == (404, {"error": sticks.NOT_PLUGGED_IN})
    assert writing == (409, {"error": "wait until the stick has been written before ejecting it"})
    assert commands.ran == []
    fake_sticks.settle(usb)


def test_winding_down_stops_the_stick_being_written(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = fake_sticks.library(tmp_path, {})
    (path,) = fake_sticks.plugged(tmp_path, "TOMDJ")
    fake = fake_sticks.FakeExport()
    usb = sticks.Sticks(preview=fake.preview, write=fake.write, mounts=lambda: [path])
    usb.start(config, path, "aiff", check=False)
    assert fake.reached.wait(5)
    review.wind_down(review.Jobs(unused), Pipeline(fake_steps.unexpected), usb, fake_steps.beats())
    told = "Stopping the stick being written, once the tracks already converting finish…\n"
    assert (usb.current().state, capsys.readouterr().out) == ("stopped", told)


def test_the_phone_remote_is_off_unless_asked_for(mixes: Config) -> None:
    with serving(mixes, review.Jobs(unused)) as port:
        assert get_json(port, "/api/remote") == {"enabled": False, "urls": [], "code": None, "phones": 0}
        assert post(port, {"paused": True}, "/api/remote/state")[0] == 400
        assert request(port, "/api/remote/commands")[0] == 404


def phone_remote(config: Config, port: int = 0) -> remote.Remote:
    pairing = remote.Pairing(config.home / "remote.json")
    return remote.Remote(remote.Relay(), pairing, port, lambda: [], lambda: ("mac.local", "192.168.1.9"))


@pytest.fixture
def phone(mixes: Config) -> Iterator[remote.Remote]:
    found = phone_remote(mixes)
    yield found
    found.turn_off()


def test_relays_between_the_phone_and_the_page(mixes: Config, phone: remote.Remote) -> None:
    phone.turn_on()
    phone.relay.send({"action": "toggle"})
    with serving(mixes, review.Jobs(unused), phone=phone) as port:
        urls = [f"http://mac.local:{phone.port}/remote", f"http://192.168.1.9:{phone.port}/remote"]
        assert get_json(port, "/api/remote")["urls"] == urls
        waiting = get_json(port, "/api/remote/commands")
        assert waiting["commands"] == [{"action": "toggle"}]
        assert waiting["code"] == phone.pairing.code
        assert post(port, {"paused": True}, "/api/remote/state") == (200, {"sent": True})
    assert phone.relay.latest(0, 0)[1]["state"] == {"paused": True}


def test_turns_the_phone_remote_on_and_off_from_the_page_and_remembers(mixes: Config, phone: remote.Remote) -> None:
    with serving(mixes, review.Jobs(unused), phone=phone) as port:
        status, summary = post(port, {"on": True}, "/api/remote")
        assert (status, summary["enabled"], summary["code"]) == (200, True, phone.pairing.code)
        assert settings.load(mixes.settings_path).get("phone") is True
        assert post(port, {"on": False}, "/api/remote") == (200, {"enabled": False, "urls": [], "code": None, "phones": 0})
        assert settings.load(mixes.settings_path).get("phone") is False
        assert post(port, {"on": "yes"}, "/api/remote")[0] == 400


def test_says_why_the_phone_remote_cannot_start(mixes: Config, phone: remote.Remote) -> None:
    phone.turn_on()
    second = phone_remote(mixes, phone.port)
    with serving(mixes, review.Jobs(unused), phone=second) as port:
        status, reply = post(port, {"on": True}, "/api/remote")
    assert (status, reply["error"].startswith(f"another app is using port {phone.port}")) == (409, True)
    assert "phone" not in settings.load(mixes.settings_path)


def test_forgets_paired_phones_from_the_page(mixes: Config, phone: remote.Remote) -> None:
    token = phone.pairing.pair(phone.pairing.code)
    with serving(mixes, review.Jobs(unused), phone=phone) as port:
        assert post(port, {}, "/api/remote/forget") == (200, {"enabled": False, "urls": [], "code": None, "phones": 0})
    assert not phone.pairing.knows(token)


@pytest.mark.parametrize(("saved", "on"), [({}, False), ({"phone": False}, False), ({"phone": True}, True)])
def test_starts_the_phone_remote_with_crate_only_when_it_was_left_on(
    mixes: Config, phone: remote.Remote, capsys: pytest.CaptureFixture[str], saved: settings.Settings, on: bool
) -> None:
    settings.update(mixes.settings_path, saved)
    review.start_phone_remote(phone, mixes)
    assert phone.on is on
    assert ("on your phone and enter " + phone.pairing.code in capsys.readouterr().out) is on
