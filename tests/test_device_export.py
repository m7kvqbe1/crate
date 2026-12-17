import itertools
import json
import os
import re
import shutil
import subprocess
import threading
from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from pathlib import Path, PurePosixPath
from types import SimpleNamespace

import audio_files
import fakes
import pytest

from crate import db
from crate.config import Config
from crate.device import anlz, anlzverify, export, manifest, media, paths, restore, sync, verify
from crate.device.export import ExportError, Options, Progress, Stopped
from crate.device.model import DeviceAnalysis
from crate.mix import analysis as mix_analysis
from crate.mix.model import Analysis, Grid, Structure

SOURCES = {
    "Röyksopp - Eple.flac": ("flac44_16.flac", "Röyksopp", "Melody A.M.", 118.0),
    "a/Track.mp3": ("cbr_lavc.mp3", "Daft Punk", "Homework", 124.2),
    "b/TRACK.mp3": ("cbr_lavc.mp3", "Daft Punk", "Homework", 126.0),
    "Moodymann - Shades.mp3": ("vbr.mp3", "Moodymann", None, 120.0),
    "untagged.wav": ("wav16_44.wav", None, None, None),
    "uehinq.mp3": ("cbr_lavc.mp3", "A", "B", 128.0),
    "euiqun.mp3": ("cbr_lavc.mp3", "A", "B", 128.0),
}
GRIDDED = "a/Track.mp3"
CRATES = {("House", "Deep"): ["Röyksopp - Eple.flac", "a/Track.mp3", "b/TRACK.mp3"], ("House", "Empty"): [], ("Techno", "Dark"): [
    "Moodymann - Shades.mp3", "untagged.wav", "uehinq.mp3", "euiqun.mp3"
]}
MIXES = {"120 BPM": ["a/Track.mp3", "Röyksopp - Eple.flac"]}
RUNS = {"Friday": ["untagged.wav", "Röyksopp - Eple.flac"]}
TRANSCODED = {"Röyksopp - Eple.flac", "Moodymann - Shades.mp3"}
STATVFS = os.statvfs


def stick_paths(extension: str) -> dict[str, str]:
    return {
        "Röyksopp - Eple.flac": f"/Contents/Royksopp/Melody A.M/Royksopp - Eple{extension}",
        "a/Track.mp3": "/Contents/Daft Punk/Homework/Track.mp3",
        "b/TRACK.mp3": "/Contents/Daft Punk/Homework/TRACK (2).mp3",
        "Moodymann - Shades.mp3": f"/Contents/Moodymann/UnknownAlbum/Moodymann - Shades{extension}",
        "untagged.wav": "/Contents/UnknownArtist/UnknownAlbum/untagged.wav",
        "uehinq.mp3": "/Contents/A/B/uehinq.mp3",
        "euiqun.mp3": "/Contents/A/B/euiqun (2).mp3",
    }


@pytest.fixture(scope="module")
def sounds(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    folder = tmp_path_factory.mktemp("sounds")
    return {name: audio_files.RECIPES[name](folder / name) for name in {recipe for recipe, *_ in SOURCES.values()}}


def grid_analysis(path: str, bar_zero: float = 0.25) -> Analysis:
    bars = 2
    shape = Structure(bars, 0, 0, 2, 2, 0, (), (0.0,) * bars, (0.0,) * bars, (0.0,) * bars, (-9.0,) * bars, (0.0,) * bars)
    found = Grid(bpm=124.0, bar_zero=bar_zero, steady=True, residual_ms=4.0, downbeat_confidence=0.9)
    return Analysis(path, 3.0, found, shape, -9.0, -0.5)


def regrid(config: Config, name: str) -> None:
    path = music(config) / name
    with closing(db.connect(config.database_path)) as connection:
        mix_analysis.store(connection, str(path), path.stat().st_mtime, grid_analysis(str(path), bar_zero=0.5))


def touch(config: Config, *names: str) -> None:
    for name in names:
        source = music(config) / name
        os.utime(source, (source.stat().st_atime, source.stat().st_mtime + 60))


def playlists(config: Config, music: Path, without: frozenset[str] = frozenset()) -> None:
    def tracks(names: list[str]) -> list[str]:
        return [str(music / name) for name in names if name not in without]

    vibes = [{"name": name, "folder": folder, "tracks": tracks(names)} for (folder, name), names in CRATES.items()]
    mixes = [{"name": name, "folder": "Mix", "tracks": tracks(names)} for name, names in MIXES.items()]
    config.playlists_path.write_text(json.dumps({"vibes": vibes, "mixes": mixes, "roles": []}))
    config.runs_path.write_text(json.dumps([{"id": name, "name": name, "tracks": tracks(names)} for name, names in RUNS.items()]))


@pytest.fixture
def config(tmp_path: Path, sounds: dict[str, Path]) -> Config:
    music = tmp_path / "music"
    found = Config(home=tmp_path / "home", roots=(music,))
    with closing(db.connect(found.database_path)) as connection:
        for name, (recipe, artist, album, bpm) in SOURCES.items():
            path = music / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(sounds[recipe], path)
            stat = path.stat()
            row = (str(path), str(music), stat.st_size, stat.st_mtime, artist, PurePosixPath(name).stem, album, "House", str(path))
            connection.execute("INSERT INTO tracks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", row)
            if bpm:
                connection.execute(
                    "INSERT INTO analysis (path, mtime, duration, bpm, key, scale) VALUES (?, ?, 3.0, ?, 'A', 'minor')",
                    (str(path), stat.st_mtime, bpm),
                )
        connection.commit()
        gridded = music / GRIDDED
        mix_analysis.store(connection, str(gridded), gridded.stat().st_mtime, grid_analysis(str(gridded)))
    playlists(found, music)
    return found


def music(config: Config) -> Path:
    return config.roots[0]


def files(root: Path) -> dict[str, tuple[int, int, int]]:
    return {sync.stick_path(root, path): identity(path) for path in root.rglob("*") if path.is_file()}


def identity(path: Path) -> tuple[int, int, int]:
    found = path.stat()
    return found.st_ino, found.st_mtime_ns, found.st_size


def database(root: Path) -> bytes:
    return (root / "PIONEER/rekordbox/export.pdb").read_bytes()


def workspace(config: Config) -> Path:
    return next((config.home / "device").iterdir())


def stage(config: Config, root: Path, **changes: object) -> export.Summary:
    return export.export(config, root, Options(**{"workers": 2, "stage": True, **changes}))


REKORDBOX_COPY = [
    f"/PIONEER/rekordbox/{name}{suffix}"
    for name in ("exportLibrary.db", "exportExt.pdb", "exportSyncCore.db")
    for suffix in ("", "-wal", "-shm")
]
NEAR_MISSES = [
    "/PIONEER/rekordbox/exportLibrary.db-journal",
    "/PIONEER/rekordbox/exportLibrary.db.bak",
    "/PIONEER/rekordbox/extracted/gcred.dat",
    "/PIONEER/rekordbox/old/exportLibrary.db",
    "/PIONEER/exportLibrary.db",
    "/exportSyncCore.db",
]


def put(root: Path, paths: list[str]) -> None:
    for path in paths:
        sync.location(root, path).parent.mkdir(parents=True, exist_ok=True)
        sync.location(root, path).write_bytes(b"rekordbox")


def left(root: Path, paths: list[str]) -> list[str]:
    return [path for path in paths if sync.location(root, path).is_file()]


@pytest.mark.parametrize("target", ["aiff", "mp3"])
def test_stages_a_stick_layout_that_passes_every_check(config: Config, tmp_path: Path, target: str) -> None:
    root = tmp_path / "stick"
    summary = stage(config, root, format=target)
    expected = stick_paths(f".{target}")
    assert (summary.tracks, summary.copied, summary.transcoded, summary.kept, summary.removed, summary.analysed) == (7, 5, 2, 0, 0, 7)
    assert summary.warnings == ()
    data = database(root)
    assert verify.problems(data) == []
    rows = {row.file_path: row for row in verify.tracks(data)}
    assert sorted(rows) == sorted(expected.values())
    for row in rows.values():
        dat = sync.location(root, row.analyze_path)
        assert row.analyze_path == f"/PIONEER/USBANLZ/{verify.anlz_folder(row.file_path)}/ANLZ0000.DAT"
        assert anlzverify.problems(dat.read_bytes(), dat.with_suffix(".EXT").read_bytes(), row.file_path) == []
        assert row.size == sync.location(root, row.file_path).stat().st_size
    beats = {path: anlzverify.beats(anlzverify.parse(sync.location(root, rows[path].analyze_path).read_bytes())) for path in rows}
    assert [path for path, found in beats.items() if found] == [expected[GRIDDED]]
    assert {path: row.tempo for path, row in rows.items()} == {
        expected["Röyksopp - Eple.flac"]: 11800,
        expected[GRIDDED]: 12400,
        expected["b/TRACK.mp3"]: 12600,
        expected["Moodymann - Shades.mp3"]: 12000,
        expected["untagged.wav"]: 0,
        expected["uehinq.mp3"]: 12800,
        expected["euiqun.mp3"]: 12800,
    }
    assert {row.file_path: row.file_type for row in rows.values() if row.file_path.endswith(".wav")} == {expected["untagged.wav"]: 11}
    stuck = files(root)
    assert sorted(path for path in stuck if not path.startswith(("/Contents/", "/PIONEER/USBANLZ/"))) == [
        "/PIONEER/.crate/manifest.json",
        "/PIONEER/Artwork/00001/a1.jpg",
        "/PIONEER/Artwork/00001/a1_m.jpg",
        "/PIONEER/rekordbox/export.pdb",
    ]
    assert len([path for path in stuck if path.startswith("/PIONEER/USBANLZ/")]) == 14


@pytest.mark.parametrize("target", ["aiff", "mp3"])
def test_draws_waveforms_from_the_source_unless_the_transcode_changes_the_samples(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: media.Target
) -> None:
    real, decoded = anlz.analyse, []

    def spied(path: Path, file_path: str, probe: media.Probe, grid: Grid | None) -> DeviceAnalysis:
        decoded.append(str(path))
        return real(path, file_path, probe, grid)

    monkeypatch.setattr(anlz, "analyse", spied)
    root = tmp_path / "stick"
    stage(config, root, format=target)
    on_stick = stick_paths(f".{target}")
    read_back = {name for name in TRANSCODED if target == "mp3"}
    expected = [str(sync.location(root, on_stick[name]) if name in read_back else music(config) / name) for name in SOURCES]
    assert sorted(decoded) == sorted(expected)


def test_draws_the_same_waveform_from_the_source_as_from_a_lossless_transcode(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    path = stick_paths(".aiff")["Röyksopp - Eple.flac"]
    delivered = sync.location(root, path)
    drawn = anlzverify.columns(anlzverify.parse(anlz.locations(root, path)[1].read_bytes()), "PWV3")
    assert drawn == anlz.analyse(delivered, path, media.probe(delivered), None).waveforms.detail


def test_redraws_a_copy_from_the_stick_when_its_source_is_missing(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    dat = sync.location(root, paths.analyze_path(stick_paths(".aiff")[GRIDDED]))
    before = anlzverify.beats(anlzverify.parse(dat.read_bytes()))
    regrid(config, GRIDDED)
    music(config).rename(tmp_path / "unplugged")

    summary = stage(config, root)
    assert (summary.tracks, summary.analysed) == (7, 1)
    after = anlzverify.beats(anlzverify.parse(dat.read_bytes()))
    assert after and after != before


def test_builds_the_crate_playlist_tree(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    data = database(root)
    tree = {row.id: row for row in verify.playlist_tree(data)}
    named = {row.name: row for row in tree.values()}
    counts = {tree[playlist].name: 0 for playlist in tree if not tree[playlist].is_folder}
    for _, _, playlist in verify.playlist_entries(data):
        counts[tree[playlist].name] += 1
    assert {name: tree[row.parent_id].name if row.parent_id else "" for name, row in named.items()} == {
        "Crate": "",
        "Crates": "Crate",
        "House": "Crates",
        "Deep": "House",
        "Empty": "House",
        "Techno": "Crates",
        "Dark": "Techno",
        "Mix": "Crate",
        "120 BPM": "Mix",
        "Runs": "Crate",
        "Friday": "Runs",
    }
    assert counts == {"Deep": 3, "Empty": 0, "Dark": 4, "120 BPM": 2, "Friday": 2}


def test_previews_the_plan_without_writing_anything(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    found = export.preview(config, root, Options(stage=True))
    text = export.describe(found)
    assert not root.exists()
    assert not (config.home / "device").exists()
    assert found.refusals == ()
    assert text.splitlines()[:2] == [f"Export to {root} (a staging folder)", "  copy 5, transcode 2, keep 0, remove 0"]
    assert "backs up" not in text
    assert f"  {music(config) / 'Röyksopp - Eple.flac'} -> /Contents/Royksopp/Melody A.M/Royksopp - Eple.aiff (FLAC)" in text
    assert f"  {music(config) / 'Moodymann - Shades.mp3'} -> /Contents/Moodymann/UnknownAlbum/Moodymann - Shades.aiff (VBR MP3)" in text
    assert text.split("Renamed to avoid a collision:\n")[1].splitlines() == [
        f"  {music(config) / 'b/TRACK.mp3'} -> /Contents/Daft Punk/Homework/TRACK (2).mp3",
        f"  {music(config) / 'euiqun.mp3'} -> /Contents/A/B/euiqun (2).mp3",
    ]


def test_reexports_rewrite_nothing_and_removed_tracks_leave_the_stick(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    foreign = {
        "/Contents/Mine/song.mp3": b"mine",
        "/PIONEER/CDJ/history.dat": b"deck",
        "/PIONEER/rekordbox/export.pdb.bak": b"deck",
        "/RBFLTR.DAT": b"deck",
    }
    for path, data in foreign.items():
        sync.location(root, path).parent.mkdir(parents=True, exist_ok=True)
        sync.location(root, path).write_bytes(data)
    first = files(root)

    steps: list[str] = []
    again = export.export(config, root, Options(workers=2, stage=True), lambda progress: steps.append(progress.step))
    assert (again.copied, again.transcoded, again.kept, again.removed, again.analysed) == (0, 0, 7, 0, 0)
    assert files(root) == first
    assert sorted(set(steps)) == ["checking", "library", "tidying"]

    playlists(config, music(config), without=frozenset({"untagged.wav"}))
    fewer = stage(config, root)
    assert (fewer.tracks, fewer.kept, fewer.removed) == (6, 6, 1)
    after = files(root)
    gone = {path for path in first if path not in after}
    assert "/Contents/UnknownArtist/UnknownAlbum/untagged.wav" in gone
    assert len(gone) == 3
    assert not (root / "Contents/UnknownArtist").exists()
    rewritten = ("/PIONEER/rekordbox/export.pdb", export.RECORD_PATH)
    assert {path: first[path] for path in after if path not in rewritten} == {path: after[path] for path in after if path not in rewritten}
    assert manifest.load(sync.location(root, export.RECORD_PATH)) == manifest.load(workspace(config) / "manifest.json")
    assert all(sync.location(root, path).read_bytes() == data for path, data in foreign.items())
    assert [sorted(path.name for path in taken.iterdir()) for taken in (workspace(config) / "backups").iterdir()] == [
        ["export.pdb", "manifest.json"]
    ]
    assert {delivery.source for delivery in manifest.load(workspace(config) / "manifest.json").deliveries} == {
        str(music(config) / name) for name in SOURCES if name != "untagged.wav"
    }


def counts(summary: export.Summary) -> tuple[int, int, int, int, int]:
    return summary.copied, summary.transcoded, summary.kept, summary.removed, summary.analysed


def test_follows_a_changed_source_and_a_new_format(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    source = music(config) / "uehinq.mp3"
    os.utime(source, (source.stat().st_atime, source.stat().st_mtime + 60))
    assert counts(stage(config, root)) == (1, 0, 6, 0, 1)

    assert counts(stage(config, root, format="mp3")) == (0, 2, 5, 0, 2)
    data = database(root)
    assert sorted(row.file_path for row in verify.tracks(data)) == sorted(stick_paths(".mp3").values())
    assert verify.problems(data) == []
    assert not list(root.rglob("*.aiff"))


def test_leaves_the_analysis_out_and_brings_it_back_from_the_cache(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    assert counts(stage(config, root, analysis=False)) == (0, 0, 7, 0, 0)
    data = database(root)
    assert {row.analyze_path for row in verify.tracks(data)} == {""}
    assert verify.problems(data) == []
    assert not list((root / "PIONEER/USBANLZ").rglob("*"))

    assert counts(stage(config, root)) == (0, 0, 7, 0, 0)
    assert len(list((root / "PIONEER/USBANLZ").rglob("ANLZ0000.*"))) == 14
    assert verify.problems(database(root)) == []


def test_stops_between_files_and_carries_on_later(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stop = threading.Event()

    def report(progress: Progress) -> None:
        if progress.step == "audio":
            stop.set()

    with pytest.raises(Stopped):
        export.export(config, root, Options(workers=1, stage=True), report, stop)
    assert not [path for path in root.rglob("*") if path.name.startswith(".crate-sort-")]
    assert not (root / "PIONEER").exists()
    found = manifest.load(workspace(config) / "manifest.json")
    assert len(found.deliveries) == 1
    assert sorted(found.claims) == sorted(stick_paths(".aiff").values())

    summary = stage(config, root)
    assert (summary.tracks, summary.kept, summary.copied + summary.transcoded) == (7, 1, 6)
    assert verify.problems(database(root)) == []


def test_keeps_the_copies_on_the_stick_while_the_music_folder_is_missing(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    before = files(root)
    music(config).rename(tmp_path / "unplugged")

    found = export.preview(config, root, Options(stage=True))
    assert export.describe(found).splitlines()[1] == "  copy 0, transcode 0, keep 7, remove 0"
    summary = stage(config, root)
    assert (summary.tracks, summary.kept, summary.removed, summary.analysed, summary.left_off) == (7, 7, 0, 0, 0)
    assert sorted(summary.warnings) == sorted(f"{music(config) / name} is missing, {export.STAYS}" for name in SOURCES)
    assert files(root) == before
    rows = verify.tracks(database(root))
    assert sorted(row.file_path for row in rows) == sorted(stick_paths(".aiff").values())
    assert all(row.analyze_path for row in rows)


def test_keeps_the_copy_on_the_stick_when_a_changed_source_cannot_be_read(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    before = files(root)
    source = music(config) / "uehinq.mp3"
    source.write_bytes(b"not audio")

    summary = stage(config, root)
    assert (summary.tracks, summary.kept, summary.removed) == (7, 7, 0)
    assert summary.warnings == (f"can't read {source}: can't read uehinq.mp3, so its copy on the stick stays as it is",)
    assert files(root) == before


@pytest.mark.parametrize("allowed", [{"prune": True}, {"prune_up_to": 7}], ids=["prune", "up-to-the-count"])
def test_takes_every_track_off_the_stick_only_when_told_to_prune(config: Config, tmp_path: Path, allowed: dict[str, object]) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    before = files(root)
    playlists(config, music(config), without=frozenset(SOURCES))
    refusal = f"this would remove 7 of the 7 tracks on {root}, with any cues set on the deck"

    found = export.preview(config, root, Options(stage=True))
    assert found.layout.dropping == 7
    assert refusal in export.describe(found).split("Would refuse:\n")[1]
    assert export.describe(found).splitlines()[-1] == f"  {export.PRUNE_HINT}"
    with pytest.raises(ExportError, match=refusal) as raised:
        stage(config, root)
    assert raised.value.dropping == 7
    assert not [problem for problem in raised.value.problems if "--prune" in problem]
    with pytest.raises(ExportError, match=refusal) as fewer:
        stage(config, root, prune_up_to=6)
    assert fewer.value.dropping == 7
    assert files(root) == before

    summary = stage(config, root, **allowed)
    assert (summary.tracks, summary.removed) == (0, 7)
    assert not [path for path in files(root) if path.startswith(("/Contents/", "/PIONEER/USBANLZ/"))]
    assert verify.tracks(database(root)) == []


@pytest.mark.parametrize(
    ("without", "taken_off"),
    [(frozenset(), 0), (frozenset(SOURCES) - {"Röyksopp - Eple.flac"}, 6)],
    ids=["keeping-every-track", "dropping-six"],
)
def test_counts_the_tracks_a_format_switch_takes_off_not_the_old_copies_it_replaces(
    config: Config, tmp_path: Path, without: frozenset[str], taken_off: int
) -> None:
    root = tmp_path / "stick"
    stage(config, root, format="aiff")
    playlists(config, music(config), without=without)

    found = export.preview(config, root, Options(stage=True, format="mp3"))
    assert len(found.layout.removed) == taken_off
    assert export.describe(found).splitlines()[1].endswith(f"remove {taken_off}")
    summary = stage(config, root, format="mp3", prune_up_to=taken_off)
    assert summary.removed == taken_off
    assert f"{taken_off} removed" in export.summarise(summary)


@pytest.mark.parametrize(
    ("gone", "total", "refused"),
    [
        (0, 0, False),
        (0, 7, False),
        (1, 7, False),
        (5, 7, False),
        (6, 7, True),
        (7, 7, True),
        (1, 1, True),
        (450, 4500, False),
        (451, 4500, True),
    ],
)
def test_refuses_to_remove_every_track_or_more_than_a_tenth(gone: int, total: int, refused: bool) -> None:
    assert export.too_many(gone, total) == refused


def test_stops_before_export_pdb_when_stopped_while_the_last_transcodes_run(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    before = files(root)
    touch(config, *TRANSCODED)
    stop, both = threading.Event(), threading.Barrier(len(TRANSCODED), timeout=10)

    def killed(plan: media.Plan, destination: Path) -> None:
        both.wait()
        stop.set()
        raise media.MediaError(f"couldn't transcode {plan.source.path.name}: Exiting normally, received signal 2.")

    monkeypatch.setattr(media, "transcode", killed)
    with pytest.raises(Stopped):
        export.export(config, root, Options(workers=2, stage=True), stop=stop)
    assert files(root) == before


def test_stops_before_export_pdb_when_stopped_during_the_last_analysis(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    before = files(root)
    regrid(config, GRIDDED)
    stop = threading.Event()

    def killed(*_: object) -> None:
        stop.set()
        raise subprocess.CalledProcessError(-2, ["ffmpeg"])

    monkeypatch.setattr(anlz, "analyse", killed)
    with pytest.raises(Stopped):
        export.export(config, root, Options(workers=2, stage=True), stop=stop)
    assert files(root) == before


def test_stops_before_export_pdb_when_stopped_during_the_checks(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    put(root, REKORDBOX_COPY)
    before = files(root)
    playlists(config, music(config), without=frozenset({"untagged.wav"}))
    stop = threading.Event()

    def report(progress: Progress) -> None:
        if progress.step == "checking":
            stop.set()

    with pytest.raises(Stopped, match="before writing export.pdb"):
        export.export(config, root, Options(workers=2, stage=True), report, stop)
    assert files(root) == before
    assert not (workspace(config) / "backups").exists()


def test_keeps_the_previous_copy_when_a_changed_source_fails_to_transcode(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    before = files(root)
    touch(config, "Röyksopp - Eple.flac")

    def broken(plan: media.Plan, destination: Path) -> None:
        raise media.MediaError(f"couldn't transcode {plan.source.path.name}: Conversion failed!")

    monkeypatch.setattr(media, "transcode", broken)
    summary = stage(config, root)
    assert files(root) == before
    assert (summary.tracks, summary.transcoded, summary.kept, summary.removed) == (7, 0, 7, 0)
    assert summary.warnings == (f"couldn't transcode Röyksopp - Eple.flac: Conversion failed!, {export.STAYS}",)


def test_keeps_the_previous_analysis_when_reanalysing_a_track_fails(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    before = files(root)
    regrid(config, GRIDDED)

    def broken(*_: object) -> None:
        raise subprocess.CalledProcessError(1, ["ffmpeg"])

    monkeypatch.setattr(anlz, "analyse", broken)
    summary = stage(config, root)
    path = stick_paths(".aiff")[GRIDDED]
    assert all(row.analyze_path for row in verify.tracks(database(root)))
    assert files(root) == before
    assert (summary.tracks, summary.kept, summary.analysed) == (7, 7, 0)
    assert summary.warnings == (f"couldn't analyse {path}: Command '['ffmpeg']' returned non-zero exit status 1., {export.ANALYSIS_STAYS}",)


def add_track(config: Config, name: str, made: Path, artist: str, album: str) -> str:
    path = music(config) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(made, path)
    stat = path.stat()
    with closing(db.connect(config.database_path)) as connection:
        row = (str(path), str(music(config)), stat.st_size, stat.st_mtime, artist, path.stem, album, "House", str(path))
        connection.execute("INSERT INTO tracks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", row)
        connection.commit()
    return str(path)


def crate(config: Config, *tracks: str) -> None:
    config.playlists_path.write_text(json.dumps({"vibes": [{"name": "Deep", "folder": "House", "tracks": list(tracks)}], "mixes": []}))
    config.runs_path.write_text("[]")


@pytest.mark.parametrize("older_manifest", [False, True], ids=["evicted", "older manifest"])
def test_never_plans_two_tracks_at_one_path_after_an_interrupted_swap(config: Config, tmp_path: Path, older_manifest: bool) -> None:
    root = tmp_path / "stick"
    made = {name: audio_files.RECIPES[name](tmp_path / name) for name in ("flac44_16.flac", "flac_mono.flac")}
    cd = add_track(config, "cd/Track.flac", made["flac44_16.flac"], "Artist", "Album")
    web = add_track(config, "web/Track.flac", made["flac_mono.flac"], "Artist", "Album")
    other = str(music(config) / "uehinq.mp3")
    crate(config, cd, other)
    stage(config, root, analysis=False)
    first = manifest.load(workspace(config) / "manifest.json")

    crate(config, web, other)
    stop = threading.Event()

    def report(progress: Progress) -> None:
        if progress.step == "library":
            stop.set()

    with pytest.raises(Stopped):
        export.export(config, root, Options(workers=1, stage=True, analysis=False), report, stop)
    interrupted = manifest.load(workspace(config) / "manifest.json")
    assert [delivery.source for delivery in interrupted.deliveries if delivery.audio.path.endswith("Track.aiff")] == [web]
    if older_manifest:
        manifest.save(workspace(config) / "manifest.json", replace(interrupted, deliveries=(first.tracks[cd], *interrupted.deliveries)))

    crate(config, cd, web, other)
    summary = stage(config, root, analysis=False)
    rows = verify.tracks(database(root))
    assert summary.tracks == 3
    assert sorted(row.file_path for row in rows) == [
        "/Contents/A/B/uehinq.mp3",
        "/Contents/Artist/Album/Track (2).aiff",
        "/Contents/Artist/Album/Track.aiff",
    ]
    assert counts(stage(config, root, analysis=False)) == (0, 0, 3, 0, 0)


def test_recopies_a_copy_left_on_the_stick_under_the_wrong_extension(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "stick"
    misnamed = add_track(config, "odd/really-wav.mp3", audio_files.RECIPES["wav16_44.wav"](tmp_path / "made.wav"), "Odd", "Files")
    crate(config, misnamed)
    with monkeypatch.context() as patched:
        patched.setattr(media.Plan, "extension", property(lambda plan: plan.source.path.suffix.lower()))
        stage(config, root, analysis=False)
    assert [row.file_path for row in verify.tracks(database(root))] == ["/Contents/Odd/Files/really-wav.mp3"]

    assert counts(stage(config, root, analysis=False)) == (1, 0, 0, 0, 0)
    assert [row.file_path for row in verify.tracks(database(root))] == ["/Contents/Odd/Files/really-wav.wav"]
    assert sorted(path.name for path in (root / "Contents/Odd/Files").iterdir()) == ["really-wav.wav"]


def test_converts_a_32_khz_mp3_an_earlier_crate_copied(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "stick"
    low = add_track(config, "low/Track.mp3", audio_files.RECIPES["cbr_lavc_32k.mp3"](tmp_path / "made.mp3"), "Low", "Rate")
    crate(config, low)
    with monkeypatch.context() as patched:
        patched.setattr(media, "COPY_RATES", media.COPY_RATES | {32000})
        assert counts(stage(config, root, analysis=False, format="mp3")) == (1, 0, 0, 0, 0)
    assert media.source(root / "Contents/Low/Rate/Track.mp3").sample_rate == 32000

    assert counts(stage(config, root, analysis=False, format="mp3")) == (0, 1, 0, 0, 0)
    assert media.source(root / "Contents/Low/Rate/Track.mp3").sample_rate == 44100
    assert counts(stage(config, root, analysis=False, format="mp3")) == (0, 0, 1, 0, 0)


def test_refuses_to_replace_a_library_it_did_not_write(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    (root / "PIONEER/rekordbox").mkdir(parents=True)
    (root / "PIONEER/rekordbox/export.pdb").write_bytes(b"someone else's library")
    with pytest.raises(ExportError, match="already has /PIONEER/rekordbox/export.pdb, which Crate Dig didn't write"):
        stage(config, root)
    assert (root / "PIONEER/rekordbox/export.pdb").read_bytes() == b"someone else's library"
    assert not (root / "Contents").exists()


def test_says_ffmpeg_is_missing_before_writing_anything(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "stick"
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(ExportError) as raised:
        stage(config, root)
    assert raised.value.problems == ("Crate Dig needs ffmpeg. Install it with Homebrew: brew install ffmpeg",)
    assert not root.exists()


def test_check_says_ffmpeg_is_missing(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    found = export.preview(config, tmp_path / "stick", Options(stage=True))
    assert found.refusals == ("Crate Dig needs ffmpeg. Install it with Homebrew: brew install ffmpeg",)


def test_clears_rekordbox_copy_of_the_library_only_when_it_writes_a_new_export_pdb(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    put(root, [*REKORDBOX_COPY, *NEAR_MISSES])
    assert stage(config, root).cleared == 0
    assert left(root, [*REKORDBOX_COPY, *NEAR_MISSES]) == [*REKORDBOX_COPY, *NEAR_MISSES]

    data = database(root)
    (root / "PIONEER/rekordbox/export.pdb").write_bytes(data[:0x10] + bytes([data[0x10] ^ 1]) + data[0x11:])
    found = export.preview(config, root, Options(stage=True))
    assert stage(config, root).cleared == len(REKORDBOX_COPY)
    assert database(root) == data
    assert left(root, [*REKORDBOX_COPY, *NEAR_MISSES]) == NEAR_MISSES
    assert found.layout.cleared == tuple(REKORDBOX_COPY)
    described = export.describe(found).splitlines()
    assert described[3] == f"  backs up {export.size_text(found.layout.backup)} of the library to your Mac first"
    following = described[described.index("Clear rekordbox's copy of the library, keeping it on your Mac:") + 1 :]
    assert list(itertools.takewhile(lambda line: line.startswith("  "), following)) == [f"  {path}" for path in REKORDBOX_COPY]


@pytest.mark.parametrize(
    ("cleared", "said"),
    [(0, []), (1, ["Cleared rekordbox's copy of the library: 1 file"]), (9, ["Cleared rekordbox's copy of the library: 9 files"])],
)
def test_says_how_many_of_rekordboxs_files_a_write_cleared(cleared: int, said: list[str]) -> None:
    summary = export.Summary(Path("/Volumes/TOMDJ"), "TOMDJ", True, 6, 6, 0, 0, 0, 6, (), cleared=cleared)
    assert export.summarise(summary).splitlines()[1:] == [*said, "Eject TOMDJ before unplugging it."]


def test_backs_up_the_whole_library_before_replacing_it(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    put(root, REKORDBOX_COPY)
    library = database(root)
    record = manifest.load(workspace(config) / "manifest.json")
    playlists(config, music(config), without=frozenset({"untagged.wav"}))
    summary = stage(config, root)
    (taken,) = (workspace(config) / "backups").iterdir()
    assert summary.backup == taken
    assert {path.name: path.read_bytes() for path in taken.iterdir() if path.name != "manifest.json"} == {
        "export.pdb": library,
        **{PurePosixPath(path).name: b"rekordbox" for path in REKORDBOX_COPY},
    }
    assert manifest.load(taken / "manifest.json") == record
    assert f"Kept a copy of the old library on your Mac in {taken}" in export.summarise(summary).splitlines()


def test_writes_over_a_restored_library_as_normal(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    first = database(root)
    playlists(config, music(config), without=frozenset({"untagged.wav"}))
    stage(config, root)
    second = database(root)
    restored = restore.restore(config, root, Options(stage=True))
    assert (database(root), restored.tracks, restored.missing) == (first, 7, 1)
    before = files(root)
    summary = stage(config, root)
    assert database(root) == second
    assert (summary.copied, summary.transcoded, summary.removed) == (0, 0, 0)
    assert {path: found for path, found in files(root).items() if path.startswith("/Contents/")} == {
        path: found for path, found in before.items() if path.startswith("/Contents/")
    }
    assert summary.backup is not None
    assert (summary.backup / "export.pdb").read_bytes() == first


def test_leaves_the_library_alone_when_it_cannot_be_backed_up(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    put(root, REKORDBOX_COPY)
    library = database(root)
    (workspace(config) / "backups").write_bytes(b"in the way")
    playlists(config, music(config), without=frozenset({"untagged.wav"}))
    with pytest.raises(ExportError, match=f"couldn't back up the library on {root} to your Mac .*, so it was left as it was"):
        stage(config, root)
    assert database(root) == library
    assert left(root, REKORDBOX_COPY) == REKORDBOX_COPY


def mac(monkeypatch: pytest.MonkeyPatch, config: Config, free: int) -> None:
    def statvfs(path: str) -> object:
        return SimpleNamespace(f_bavail=free // 512, f_frsize=512) if Path(path).is_relative_to(config.home) else STATVFS(path)

    monkeypatch.setattr(os, "statvfs", statvfs)


def test_refuses_a_write_when_the_mac_has_no_room_for_the_backup(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "stick"
    stage(config, root)
    put(root, REKORDBOX_COPY)
    library = database(root)
    playlists(config, music(config), without=frozenset({"untagged.wav"}))
    mac(monkeypatch, config, 10**12)
    needed = export.preview(config, root, Options(stage=True)).layout.backup
    record = (workspace(config) / "manifest.json").stat().st_size
    assert needed == sum(-(-size // 512) * 512 for size in (len(library), *(len(b"rekordbox") for _ in REKORDBOX_COPY), record))

    mac(monkeypatch, config, needed - 1)
    refusal = f"backing up the library on {root} needs {export.size_text(needed)} on your Mac, but it has {export.size_text(needed - 512)} free"
    assert export.preview(config, root, Options(stage=True)).refusals == (refusal,)
    with pytest.raises(ExportError, match=re.escape(refusal)):
        stage(config, root)
    assert database(root) == library
    assert left(root, REKORDBOX_COPY) == REKORDBOX_COPY
    assert not (workspace(config) / "backups").exists()

    mac(monkeypatch, config, needed)
    assert stage(config, root).backup is not None


def test_needs_no_room_on_the_mac_for_a_first_write(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mac(monkeypatch, config, 0)
    assert export.preview(config, tmp_path / "stick", Options(stage=True)).layout.backup == 0
    assert stage(config, tmp_path / "stick").backup is None


def test_refuses_to_clear_a_onelibrary_beside_no_export_pdb_of_its_own(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    onelibrary = "/PIONEER/rekordbox/exportLibrary.db"
    refusal = f"already has {onelibrary}, which Crate Dig didn't write"
    put(root, [onelibrary])
    with pytest.raises(ExportError, match=refusal):
        stage(config, root)
    assert not (root / "Contents").exists()

    sync.location(root, onelibrary).unlink()
    stage(config, root)
    (root / "PIONEER/rekordbox/export.pdb").unlink()
    put(root, [onelibrary])
    with pytest.raises(ExportError, match=refusal):
        stage(config, root)
    assert left(root, REKORDBOX_COPY) == [onelibrary]


def plugged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, running: bool = False, free: int = 10**10, **changes: object) -> Path:
    root = tmp_path / "TOMDJ"
    root.mkdir(exist_ok=True)
    fakes.diskutil(tmp_path, monkeypatch, {**fakes.STICK, "MountPoint": str(root), **changes})
    fakes.pgrep(tmp_path, monkeypatch, running)
    fakes.statvfs(monkeypatch, free)
    return root


@pytest.mark.parametrize(
    ("setting", "message"),
    [
        ({"running": True}, "rekordbox is running: quit it first"),
        ({"FilesystemName": "ExFAT", "FilesystemUserVisibleName": "ExFAT"}, "TOMDJ is ExFAT, and only FAT16 or FAT32"),
        ({"FilesystemName": "Journaled HFS+", "FilesystemUserVisibleName": "Mac OS Extended (Journaled)"}, r"TOMDJ is HFS\+, where"),
        ({"WritableVolume": False}, "TOMDJ is read-only"),
        ({"MountPoint": "/Volumes/OTHER"}, "is not the root of a volume: export to /Volumes/OTHER instead"),
        ({"free": 1_024_000}, r"TOMDJ needs \d\.\d MB but has 1\.0 MB free"),
    ],
    ids=["rekordbox running", "exFAT", "HFS+", "read-only", "not the root", "too full"],
)
def test_refuses_to_write_to_an_unsafe_stick(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, setting: dict[str, object], message: str
) -> None:
    root = plugged(tmp_path, monkeypatch, **setting)
    with pytest.raises(ExportError, match=message):
        export.export(config, root, Options(workers=2))
    assert list(root.iterdir()) == []
    assert not (config.home / "device" / str(fakes.STICK["VolumeUUID"]) / "manifest.json").exists()


def test_counts_the_analysis_files_a_kept_track_gets_for_the_first_time(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = plugged(tmp_path, monkeypatch)
    export.export(config, root, Options(workers=2, analysis=False))
    library = (root / "PIONEER/rekordbox/export.pdb").read_bytes()
    bare = export.preview(config, root, Options(analysis=False)).layout.needed
    fakes.statvfs(monkeypatch, bare + 2 * 32768)
    with pytest.raises(ExportError, match=r"TOMDJ needs [\d.]+ KB but has [\d.]+ KB free"):
        export.export(config, root, Options(workers=2))
    assert (root / "PIONEER/rekordbox/export.pdb").read_bytes() == library
    assert list((root / "PIONEER").rglob("ANLZ*")) == []

    fakes.statvfs(monkeypatch, 10**10)
    export.export(config, root, Options(workers=2))
    assert export.preview(config, root, Options()).layout.needed == bare


def test_refuses_a_path_that_is_not_a_mounted_volume(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fakes.diskutil(tmp_path, monkeypatch, None)
    fakes.pgrep(tmp_path, monkeypatch, False)
    with pytest.raises(ExportError, match="is not the root of a mounted volume"):
        export.export(config, tmp_path / "nowhere", Options())
    assert not (tmp_path / "nowhere").exists()


def test_refuses_a_stick_other_than_the_one_picked(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = plugged(tmp_path, monkeypatch)
    swapped = "the TOMDJ plugged in now isn't the stick you picked: look again and pick it"
    with pytest.raises(ExportError, match=swapped):
        export.export(config, root, Options(workers=2, stick="0B5E-0000"))
    assert list(root.iterdir()) == []
    assert export.preview(config, root, Options(stick="0B5E-0000")).refusals == (swapped,)
    export.export(config, root, Options(workers=2, stick=str(fakes.STICK["VolumeUUID"])))
    assert (root / "PIONEER/rekordbox/export.pdb").exists()


def test_writes_to_a_stick_with_warnings_about_its_partition_and_missing_tracks(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = plugged(tmp_path, monkeypatch, Content="DOS_FAT_32")
    (music(config) / "uehinq.mp3").unlink()
    summary = export.export(config, root, Options(workers=2))
    partition = "TOMDJ has partition type 0x0B (DOS_FAT_32); only an MBR partition of type 0x0C (FAT32 LBA) is confirmed on real XDJ-700s"
    missing = f"{music(config) / 'uehinq.mp3'} is missing"
    assert (summary.stick_warnings, summary.warnings, summary.left_off) == ((partition,), (missing,), 1)
    assert export.summarise(summary).splitlines()[1:4] == ["Warnings:", f"  {partition}", f"  {missing}"]
    assert summary.tracks == 6
    assert verify.problems(database(root)) == []
    assert (config.home / "device" / str(fakes.STICK["VolumeUUID"]) / "manifest.json").exists()
    assert export.summarise(summary).splitlines()[-1] == "Eject TOMDJ before unplugging it."


def test_counts_bytes_the_way_finder_does() -> None:
    counts = (0, 999, 1000, 1_500_000, 206_000_000_000)
    assert [export.size_text(count) for count in counts] == ["0 bytes", "999 bytes", "1.0 KB", "1.5 MB", "206.0 GB"]


def lose_the_macs_record(config: Config) -> None:
    shutil.rmtree(config.home / "device")


def test_updates_its_own_stick_from_the_record_on_it_when_the_mac_has_lost_its_own(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = plugged(tmp_path, monkeypatch)
    export.export(config, root, Options(workers=2))
    record = manifest.load(workspace(config) / "manifest.json")
    lose_the_macs_record(config)
    summary = export.export(config, root, Options(workers=2))
    assert (summary.copied, summary.transcoded, summary.kept, summary.removed) == (0, 0, 7, 0)
    assert manifest.load(workspace(config) / "manifest.json").files == record.files


def flip_a_byte(root: Path) -> None:
    data = database(root)
    (root / "PIONEER/rekordbox/export.pdb").write_bytes(data[:0x10] + bytes([data[0x10] ^ 1]) + data[0x11:])


def claim_another_library(root: Path) -> None:
    record = root / "PIONEER/.crate/manifest.json"
    manifest.save(record, replace(manifest.load(record), files={export.PDB_PATH: export.digest(b"another library")}))


def scramble_the_record(root: Path) -> None:
    (root / "PIONEER/.crate/manifest.json").write_bytes(b"not a record")


def drop_the_record(root: Path) -> None:
    (root / "PIONEER/.crate/manifest.json").unlink()


@pytest.mark.parametrize(
    "change", [flip_a_byte, claim_another_library, scramble_the_record, drop_the_record], ids=lambda change: change.__name__
)
def test_never_trusts_a_record_on_the_stick_that_does_not_match_its_library(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: Callable[[Path], None]
) -> None:
    root = plugged(tmp_path, monkeypatch)
    export.export(config, root, Options(workers=2))
    lose_the_macs_record(config)
    change(root)
    library = database(root)
    with pytest.raises(ExportError, match="/PIONEER/rekordbox/export.pdb, which Crate Dig didn't write"):
        export.export(config, root, Options(workers=2))
    assert database(root) == library
    assert not (config.home / "device" / str(fakes.STICK["VolumeUUID"]) / "manifest.json").exists()


def test_copies_the_record_on_the_stick_back_to_the_mac_when_it_goes_to_write(
    config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = plugged(tmp_path, monkeypatch)
    export.export(config, root, Options(workers=2))
    on_stick = manifest.load(sync.location(root, export.RECORD_PATH))
    lose_the_macs_record(config)
    record = config.home / "device" / str(fakes.STICK["VolumeUUID"]) / "manifest.json"
    assert export.preview(config, root, Options()).refusals == ()
    assert not record.exists()

    fakes.statvfs(monkeypatch, 0)
    with pytest.raises(ExportError, match="TOMDJ needs"):
        export.export(config, root, Options(workers=2))
    assert manifest.load(record) == on_stick


def test_warns_when_it_cannot_keep_its_record_on_the_stick(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = plugged(tmp_path, monkeypatch)
    (root / "PIONEER").mkdir()
    (root / "PIONEER/.crate").write_bytes(b"in the way")
    summary = export.export(config, root, Options(workers=2))
    assert verify.problems(database(root)) == []
    (warning,) = summary.warnings
    assert re.fullmatch(r"couldn't keep Crate Dig's record of TOMDJ on it \(.+\), so another Mac can't update it", warning)
    assert f"  {warning}" in export.summarise(summary).splitlines()


def test_trusts_the_record_on_the_stick_over_an_out_of_date_one_on_the_mac(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    playlists(config, music(config), without=frozenset({"untagged.wav"}))
    stage(config, root)
    older = (workspace(config) / "manifest.json").read_bytes()
    playlists(config, music(config))
    stage(config, root)
    before = files(root)
    (workspace(config) / "manifest.json").write_bytes(older)
    summary = stage(config, root)
    assert (summary.copied, summary.transcoded, summary.kept, summary.removed) == (0, 0, 7, 0)
    assert files(root) == before
    assert manifest.load(workspace(config) / "manifest.json") == manifest.load(sync.location(root, export.RECORD_PATH))


def test_trusts_the_record_on_the_mac_after_a_stopped_write(config: Config, tmp_path: Path) -> None:
    root = tmp_path / "stick"
    playlists(config, music(config), without=frozenset({"untagged.wav"}))
    stage(config, root)
    playlists(config, music(config))
    stop = threading.Event()

    def report(progress: Progress) -> None:
        if progress.step == "checking":
            stop.set()

    with pytest.raises(Stopped):
        export.export(config, root, Options(workers=2, stage=True), report, stop)
    summary = stage(config, root)
    assert (summary.copied, summary.transcoded, summary.kept, summary.removed) == (0, 0, 7, 0)
    assert not [path for path in files(root) if path.startswith("/Contents/UnknownArtist/") and "(2)" in path]
