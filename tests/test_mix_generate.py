import json
import re
from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from datetime import datetime
from itertools import pairwise
from pathlib import Path

import fakes
import numpy as np
import pytest
from mutagen.id3 import ID3

from crate import db, roles, runs, suggest
from crate.cluster import Track
from crate.config import Config
from crate.mix import analysis, audio, generate, grid, outputs, plan
from crate.mix.model import (
    Analysis,
    Choice,
    Grid,
    MixOptions,
    Rendered,
    RenderOptions,
    Report,
    Section,
    Structure,
    Timeline,
    TransitionCheck,
    Window,
    encode,
)

CLASSES = ["Electronic---House", "Electronic---Techno", "Electronic---Ambient"]
NOW = datetime(2026, 12, 15, 1, 0, 42)
MTIME = 1700000000.0
COUNT = 12
Progressed = list[tuple[str, float]]


def path(number: int) -> str:
    return f"/music/{number:02d}.flac"


def library_track(number: int) -> Track:
    return Track(
        path=path(number), artist=f"Artist {number}", title=f"Tune {number}", bpm=122.0 + (number % 5), key="8A" if number % 2 else "9A",
        rms_db=-9.0, danceability=0.9, onset_rate=4.0, styles=(), activations=np.eye(len(CLASSES), dtype=np.float32)[0],
        embedding=np.zeros(2, dtype=np.float32), duration=390.0, size=1,
    )


TRACKS = [library_track(number) for number in range(1, COUNT + 1)]
LEVELS = np.linspace(0.1, 0.9, COUNT)
MOODS = {
    "mood_party": LEVELS, "mood_aggressive": LEVELS, "mood_relaxed": 1 - LEVELS, "mood_happy": LEVELS, "mood_sad": LEVELS,
    "danceability": np.full(COUNT, 0.9),
}
SOUND = np.ones((COUNT, 4)) + np.random.default_rng(3).normal(scale=0.2, size=(COUNT, 4))


@pytest.fixture(autouse=True)
def small_families(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(roles, "MIN_FAMILY_TRACKS", COUNT)


def shelf(config: Config) -> generate.Shelf:
    return generate.Shelf(suggest.Library(TRACKS, SOUND, np.zeros(COUNT)), CLASSES, MOODS)


def low_level(bar: int, bars: int) -> float:
    if bar < 16 or bar >= bars - 16:
        return -5.0
    return -20.0 if 96 <= bar < 104 else 0.0


def structure(bars: int) -> Structure:
    low = tuple(low_level(bar, bars) for bar in range(bars))
    return Structure(
        bars=bars, intro_end=16, arrangement_start=16, arrangement_end=bars - 16, outro_start=bars - 16, phrase_offset=0,
        sections=(Section(96, 104, "breakdown"),), low=low, mid=(0.0,) * bars, high=(0.0,) * bars, loudness=(-9.0,) * bars,
        vocal=(0.1,) * bars,
    )


def analysed(track: Track, steady: bool = True, bars: int = 192) -> Analysis:
    grid = Grid(track.bpm, 0.1, steady, 3.0 if steady else 40.0, 0.9)
    return Analysis(track.path, 0.1 + bars * grid.bar_seconds, grid, structure(bars), -9.0, -0.5)


BROKEN: dict[str, Analysis | None] = {path(3): None, path(6): analysed(TRACKS[5], steady=False), path(9): analysed(TRACKS[8], bars=48)}


def cache_row(track: Track, broken: dict[str, Analysis | None]) -> tuple[str, float, int, str | None, str | None]:
    found = broken[track.path] if track.path in broken else analysed(track)
    data = json.dumps(encode(found)) if found else None
    return track.path, MTIME, analysis.ANALYSIS_VERSION, data, None if found else "ValueError: no beat grid found"


def library(tmp_path: Path, broken: dict[str, Analysis | None] | None = None, uncached: frozenset[str] = frozenset()) -> Config:
    config = Config(home=tmp_path, roots=())
    with closing(db.connect(config.database_path)) as connection:
        connection.executemany(
            "INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/music', 1, ?, ?)",
            [(track.path, MTIME, track.path) for track in TRACKS],
        )
        connection.executemany(
            "INSERT INTO mix_analysis (path, mtime, version, data, error) VALUES (?, ?, ?, ?, ?)",
            [cache_row(track, broken or {}) for track in TRACKS if track.path not in uncached],
        )
        connection.commit()
    return config


class Analyser:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, wanted: str) -> Analysis:
        self.calls.append(wanted)
        return analysed(next(track for track in TRACKS if track.path == wanted))


class Recorder:
    def __init__(self) -> None:
        self.calls: Progressed = []

    def __call__(self, stage: str, share: float) -> None:
        self.calls.append((stage, share))

    @property
    def stages(self) -> list[str]:
        return [stage for stage, _ in self.calls]


def refuse(mix: Timeline, options: RenderOptions, folder: Path, models_dir: Path, progress: generate.Progress | None) -> Rendered:
    raise AssertionError("a plan should never render")


def unchecked(rendered: Rendered, models_dir: Path, progress: generate.Progress) -> Report:
    raise AssertionError("a plan should never be checked")


def everywhere(wanted: str) -> bool:
    return True


def missing(gone: frozenset[str]) -> Callable[[str], bool]:
    def present(wanted: str) -> bool:
        return wanted not in gone

    return present


def made(
    config: Config,
    options: MixOptions,
    progress: generate.Progress | None = None,
    analyse: Analyser | None = None,
    present: Callable[[str], bool] = everywhere,
) -> Path:
    chosen = analyse or Analyser()
    return generate.generate(
        config, options, progress, load=shelf, analyse=chosen, render=refuse, check=unchecked, now=lambda: NOW, present=present
    )


def written(folder: Path) -> outputs.Document:
    return json.loads((folder / "mix.json").read_text())


def mixed_paths(folder: Path) -> list[str]:
    return [row["path"] for row in written(folder)["tracks"]]


def test_plans_a_mix_without_audio(tmp_path: Path) -> None:
    config = library(tmp_path)
    options = MixOptions(family="House", minutes=30.0, plan_only=True)
    analyser = Analyser()
    folder = made(config, options, analyse=analyser)
    found = written(folder)
    assert folder == config.mixes_dir / "20261215-0100-house-journey"
    assert sorted(item.name for item in folder.iterdir()) == ["mix.json", "tracklist.txt"]
    assert (found["id"], found["name"], found["created"], found["file"], found["report"]) == (
        folder.name, "House journey", "2026-12-15T01:00:42", None, None,
    )
    assert found["options"] == encode(options)
    assert len(found["tracks"]) >= 4
    assert len(found["transitions"]) == len(found["tracks"]) - 1
    assert len(set(mixed_paths(folder))) == len(found["tracks"])
    assert 25 * 60 <= found["seconds"] <= 45 * 60
    assert all(row["enters"] <= row["start"] <= row["leaves"] for row in found["tracks"])
    assert [row["start"] for row in found["tracks"]] == sorted(row["start"] for row in found["tracks"])
    assert found["tracks"][-1]["leaves"] == pytest.approx(found["seconds"], abs=0.01)
    assert (folder / "tracklist.txt").read_text() == outputs.tracklist(found)
    assert analyser.calls == []


def test_plans_a_mix_shorter_than_one_track(tmp_path: Path) -> None:
    folder = made(library(tmp_path), MixOptions(minutes=2.0, plan_only=True))
    found = written(folder)
    assert (len(found["tracks"]), found["transitions"]) == (1, [])
    assert (folder / "tracklist.txt").read_text().count("\n") == 1


def test_reports_overall_progress_through_each_stage(tmp_path: Path) -> None:
    recorder = Recorder()
    made(library(tmp_path), MixOptions(minutes=30.0, plan_only=True), recorder)
    shares = [share for _, share in recorder.calls]
    assert shares == sorted(shares)
    assert (shares[0], shares[-1]) == (0.0, 1.0)
    assert recorder.stages[:4] == ["loading the library", "choosing tracks", "analysing", "planning transitions"]
    assert recorder.stages[-2:] == ["writing", "done"]
    assert dict(recorder.calls)["planning transitions"] == generate.STAGES["planning"][0]


def test_replaces_tracks_the_analysis_rejects(tmp_path: Path) -> None:
    recorder = Recorder()
    folder = made(library(tmp_path, BROKEN), MixOptions(minutes=90.0, plan_only=True), recorder)
    assert not set(mixed_paths(folder)) & set(BROKEN)
    assert "replacing 3 of 12 tracks (1 unanalysable, 1 unsteady, 1 too short)" in recorder.stages
    assert len(mixed_paths(folder)) == COUNT - len(BROKEN)


def first_plan(options: MixOptions) -> list[str]:
    library = shelf(Config(home=Path("/nowhere"), roots=()))
    crate = plan.crate(library.library.tracks, library.library.matrix, CLASSES, MOODS, options.family)
    return [choice.path for choice in plan.sequence(crate, options)]


def test_keeps_the_plan_up_to_the_first_track_the_analysis_rejects(tmp_path: Path) -> None:
    options = MixOptions(minutes=90.0, plan_only=True)
    planned = first_plan(options)
    rejected = next(index for index, wanted in enumerate(planned) if wanted in BROKEN)
    assert mixed_paths(made(library(tmp_path, BROKEN), options))[:rejected] == planned[:rejected]


def test_last_round_replans_from_ready_tracks_instead_of_dropping_in_place(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    options = MixOptions(minutes=90.0, plan_only=True)
    expected = mixed_paths(made(library(tmp_path / "rounds", BROKEN), options))
    monkeypatch.setattr(generate, "ROUNDS", 1)
    recorder = Recorder()
    found = mixed_paths(made(library(tmp_path / "last", BROKEN), options, recorder))
    assert found == expected
    assert "replacing 3 of 12 tracks (1 unanalysable, 1 unsteady, 1 too short)" in recorder.stages


def stranded(config: Config) -> generate.Shelf:
    tracks = [replace(track, key="2B") if track.path == path(12) else track for track in TRACKS]
    return generate.Shelf(suggest.Library(tracks, SOUND, np.zeros(COUNT)), CLASSES, MOODS)


def test_refuses_a_mix_that_dead_ends_well_short_of_its_length(tmp_path: Path) -> None:
    config = library(tmp_path)
    options = MixOptions(start="tune 12", minutes=60.0, plan_only=True)
    message = r"^Only \d+ of 60 minutes could be planned: nothing in House follows Artist 12 – Tune 12$"
    with pytest.raises(generate.MixError, match=message):
        generate.generate(config, options, load=stranded, analyse=Analyser(), render=refuse, check=unchecked, now=lambda: NOW, present=everywhere)
    assert not (tmp_path / "mixes").exists()


def test_warns_when_the_crate_runs_out_before_the_mix_is_long_enough(tmp_path: Path) -> None:
    recorder = Recorder()
    made(library(tmp_path, BROKEN), MixOptions(minutes=90.0, plan_only=True), recorder)
    warnings = [stage for stage in recorder.stages if stage.startswith("only ")]
    assert len(warnings) == 1
    assert re.fullmatch(r"only \d+ of 90 minutes could be planned: nothing in House follows .+", warnings[0])


def test_analyses_uncached_tracks_with_the_given_analyser(tmp_path: Path) -> None:
    analyser = Analyser()
    recorder = Recorder()
    made(library(tmp_path, uncached=frozenset({path(2), path(5)})), MixOptions(minutes=90.0, plan_only=True), recorder, analyser)
    assert sorted(analyser.calls) == [path(2), path(5)]
    shares = [share for stage, share in recorder.calls if stage.startswith("analysing ")]
    assert [stage for stage in recorder.stages if stage.startswith("analysing ")] == ["analysing 1/2", "analysing 2/2"]
    assert shares == [pytest.approx(0.05), pytest.approx(0.125)]


@pytest.mark.parametrize(("start", "first"), [(path(7), path(7)), ("tune 10", path(10)), ("ARTIST 4", path(4))])
def test_opens_with_the_requested_track(tmp_path: Path, start: str, first: str) -> None:
    folder = made(library(tmp_path), MixOptions(minutes=20.0, start=start, plan_only=True))
    assert mixed_paths(folder)[0] == first


FUNK = "/music/DJ Funk - Tear Da Club Up !!!!"
NAMESAKES = [
    replace(library_track(1), path=f"{FUNK}/01 2 DA Flo.flac", artist="Dj Funk", title="2 DA Flo"),
    replace(library_track(2), path=f"{FUNK}/04 Tear Da Club Up.flac", artist="Dj Funk", title="Tear Da Club Up"),
    replace(library_track(3), path="/music/Octave One/1 Black Water (Radio Edit).flac", artist="Octave One", title="Black Water (Radio Edit)"),
    replace(library_track(4), path="/music/Octave One/2 Black Water.flac", artist="Octave One", title="Black Water"),
]


@pytest.mark.parametrize(
    ("query", "first"),
    [
        ("dj funk tear da club up", f"{FUNK}/04 Tear Da Club Up.flac"),
        ("tear da club up", f"{FUNK}/04 Tear Da Club Up.flac"),
        ("2 da flo", f"{FUNK}/01 2 DA Flo.flac"),
        ("octave one black water", "/music/Octave One/2 Black Water.flac"),
        ("radio edit", "/music/Octave One/1 Black Water (Radio Edit).flac"),
        ("funk", f"{FUNK}/01 2 DA Flo.flac"),
    ],
)
def test_opens_with_the_closest_match_before_other_files_in_its_folder(query: str, first: str) -> None:
    found = suggest.Library(NAMESAKES, np.ones((len(NAMESAKES), 2)), np.zeros(len(NAMESAKES)))
    assert generate.resolve_start(found, query) == first


def test_matches_a_full_path_exactly_before_searching() -> None:
    spaced = [replace(library_track(1), path="/music/x/y.flac"), replace(library_track(2), path="/music/x y.flac")]
    found = suggest.Library(spaced, np.ones((2, 2)), np.zeros(2))
    assert suggest.search(found, "/music/x y.flac")[0].path == "/music/x/y.flac"
    assert generate.resolve_start(found, "/music/x y.flac") == "/music/x y.flac"


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (MixOptions(start="nothing like this"), "No track matches 'nothing like this'"),
        (MixOptions(start="tune 6"), "Can't start with Artist 6 – Tune 6: its tempo isn't steady enough to beatmatch"),
        (MixOptions(start="tune 3"), "Can't start with Artist 3 – Tune 3: it couldn't be analysed"),
        (MixOptions(run="Saturday"), "No saved run called 'Saturday'"),
        (MixOptions(run="Saturday", start="tune 4"), "Pick a start track or a saved run, not both"),
        (MixOptions(family="Techno"), "Only 0 of your tracks are Techno: a family needs 12 to mix, choose from House"),
    ],
)
def test_explains_what_it_cannot_mix(tmp_path: Path, options: MixOptions, message: str) -> None:
    with pytest.raises(generate.MixError, match=f"^{re.escape(message)}$"):
        made(library(tmp_path, BROKEN), options)
    assert not (tmp_path / "mixes").exists()


@pytest.mark.parametrize("wanted", ["run-7", "friday WARM-UP "])
def test_mixes_a_saved_run_in_its_own_order(tmp_path: Path, wanted: str) -> None:
    config = library(tmp_path, BROKEN)
    order = [path(5), path(2), path(6), path(11), "/music/gone.flac", path(8)]
    runs.save(config.runs_path, config.backups_dir, [{"id": "run-7", "name": "Friday warm-up", "tracks": order}])
    recorder = Recorder()
    folder = made(config, MixOptions(run=wanted, minutes=600.0, plan_only=True), recorder)
    assert folder.name == "20261215-0100-friday-warm-up"
    assert written(folder)["name"] == "Friday warm-up"
    assert mixed_paths(folder) == [path(5), path(2), path(11), path(8)]
    assert "dropping 1 of 5 tracks (1 unsteady)" in recorder.stages


def test_saves_the_mix_as_a_run(tmp_path: Path) -> None:
    config = library(tmp_path)
    folder = made(config, MixOptions(minutes=20.0, plan_only=True, save_run=True, name="Late one"))
    assert runs.load(config.runs_path, config.backups_dir) == [{"id": f"mix-{folder.name}", "name": "Late one", "tracks": mixed_paths(folder)}]


def test_saves_the_run_under_a_name_no_other_run_has(tmp_path: Path) -> None:
    config = library(tmp_path)
    taken: list[runs.Run] = [{"id": "run-1", "name": "Late one", "tracks": [path(1)]}, {"id": "run-2", "name": "late one 2", "tracks": [path(2)]}]
    runs.save(config.runs_path, config.backups_dir, taken)
    made(config, MixOptions(minutes=20.0, plan_only=True, save_run=True, name="Late one"))
    assert [run["name"] for run in runs.load(config.runs_path, config.backups_dir)] == ["Late one", "late one 2", "Late one 3"]


def test_refuses_a_run_name_that_several_runs_share(tmp_path: Path) -> None:
    config = library(tmp_path)
    shared: list[runs.Run] = [{"id": "run-1", "name": "Sunday", "tracks": [path(1)]}, {"id": "run-2", "name": " sunday", "tracks": [path(2)]}]
    runs.save(config.runs_path, config.backups_dir, shared)
    with pytest.raises(generate.MixError, match=r"^2 saved runs are called 'Sunday': use run-1 or run-2$"):
        made(config, MixOptions(run="Sunday", plan_only=True))


def test_replaces_tracks_whose_files_have_gone(tmp_path: Path) -> None:
    gone = frozenset(path(number) for number in range(1, COUNT + 1, 2))
    recorder = Recorder()
    folder = made(library(tmp_path), MixOptions(minutes=30.0, plan_only=True), recorder, present=missing(gone))
    assert mixed_paths(folder) and not set(mixed_paths(folder)) & gone
    assert any(stage.startswith("replacing") and "missing" in stage for stage in recorder.stages)


def test_cannot_start_with_a_track_whose_file_has_gone(tmp_path: Path) -> None:
    with pytest.raises(generate.MixError, match="^Can't start with Artist 7 – Tune 7: its file has gone$"):
        made(library(tmp_path), MixOptions(start=path(7), plan_only=True), present=missing(frozenset({path(7)})))


class Renderer:
    def __init__(self) -> None:
        self.options: list[RenderOptions] = []

    def __call__(self, mix: Timeline, options: RenderOptions, folder: Path, models_dir: Path, progress: generate.Progress | None) -> Rendered:
        self.options.append(options)
        if progress:
            progress("rendering 0/2", 0.0)
            progress("rendering 1/2", 0.575)
            progress("mastering", 0.885)
        mp3 = folder / "mix.mp3"
        audio.write_mp3(mp3, [np.zeros((2, 4410), dtype=np.float32)])
        empty = np.zeros(1, dtype=np.float32)
        windows = tuple(
            Window(index, 0.0, 22050, (0.0,), 0.0, 0.0, 0.0, -1.5, empty, empty, empty, empty, empty)
            for index in range(1, len(mix.transitions) + 1)
        )
        return Rendered(mp3, mix.seconds + 0.25, -14.1, -1.2, windows)


def checked(rendered: Rendered, models_dir: Path, progress: generate.Progress) -> Report:
    checks = tuple(TransitionCheck(window.index, 1.0, 0.5, 0, 0.4, -1.3, None, "good", ()) for window in rendered.windows)
    return Report(rendered.seconds, rendered.lufs, rendered.peak_dbtp, checks, "good")


def test_renders_checks_and_writes_a_finished_mix(tmp_path: Path) -> None:
    config = library(tmp_path)
    renderer = Renderer()
    recorder = Recorder()
    options = MixOptions(family="House", minutes=20.0, preview=True, stems=False, loudness=-12.0)
    folder = generate.generate(
        config, options, recorder, load=shelf, analyse=Analyser(), render=renderer, check=checked, now=lambda: NOW, present=everywhere
    )
    found = written(folder)
    assert renderer.options == [RenderOptions(high_quality=False, stems=False, target_lufs=-12.0)]
    assert sorted(item.name for item in folder.iterdir()) == ["mix.cue", "mix.json", "mix.mp3", "tracklist.txt"]
    assert (found["file"], found["report"]["verdict"]) == ("mix.mp3", "good")
    assert all(row["check"]["verdict"] == "good" for row in found["transitions"])
    assert str(ID3(folder / "mix.mp3")["TIT2"]) == "House journey"
    assert [(stage, round(share, 3)) for stage, share in recorder.calls[-7:]] == [
        ("planning transitions", 0.25), ("rendering 0/2", 0.3), ("rendering 1/2", 0.575), ("mastering", 0.885),
        ("checking transitions", 0.92), ("writing", 0.98), ("done", 1.0),
    ]


def test_lets_the_check_report_progress_while_checking_transitions(tmp_path: Path) -> None:
    config = library(tmp_path)
    recorder = Recorder()

    def downloading(rendered: Rendered, models_dir: Path, progress: generate.Progress) -> Report:
        progress("downloading the beat model (40 of 81 MB)", generate.STAGES["checking"][0])
        return checked(rendered, models_dir, progress)

    generate.generate(
        config, MixOptions(minutes=20.0), recorder, load=shelf, analyse=Analyser(), render=Renderer(), check=downloading, now=lambda: NOW, present=everywhere
    )
    assert recorder.calls[-4:-2] == [("checking transitions", 0.92), ("downloading the beat model (40 of 81 MB)", 0.92)]


def test_reports_the_beat_model_download_while_checking_transitions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    loaded = fakes.beat_model(tmp_path, monkeypatch)
    stages: Progressed = []
    rendered = Rendered(tmp_path / "mix.mp3", 60.0, -9.0, -1.0, ())

    generate.check_mix(rendered, tmp_path / "models", lambda stage, share: stages.append((stage, share)))

    assert stages == [(f"downloading the beat model ({got} of 2 MB)", generate.STAGES["checking"][0]) for got in range(3)]
    assert loaded == [str(tmp_path / "models" / grid.CHECKPOINT)]


def test_removes_the_folder_when_rendering_fails(tmp_path: Path) -> None:
    config = library(tmp_path)

    def broken(mix: Timeline, options: RenderOptions, folder: Path, models_dir: Path, progress: generate.Progress | None) -> Rendered:
        (folder / "mix.f32").write_bytes(b"partial")
        raise RuntimeError("render broke")

    with pytest.raises(RuntimeError, match="render broke"):
        generate.generate(
            config, MixOptions(minutes=20.0), load=shelf, analyse=Analyser(), render=broken, check=checked, now=lambda: NOW, present=everywhere
        )
    assert list(config.mixes_dir.iterdir()) == []


@pytest.mark.parametrize(
    ("found", "expected"),
    [
        (None, "unanalysable"),
        (analysed(TRACKS[0], steady=False), "unsteady"),
        (analysed(TRACKS[0], bars=63), "too short"),
        (analysed(TRACKS[0], bars=64), None),
    ],
)
def test_names_why_a_track_cannot_be_mixed(found: Analysis | None, expected: str | None) -> None:
    assert generate.problem(found) == expected


def test_tallies_a_prepared_crate() -> None:
    found = {path(1): analysed(TRACKS[0]), path(2): None, path(3): analysed(TRACKS[2]), path(6): BROKEN[path(6)], path(9): BROKEN[path(9)]}
    assert generate.tally(found) == {"ready": 2, "unanalysable": 1, "unsteady": 1, "too short": 1}


def test_sums_up_what_prepare_found() -> None:
    assert generate.tally_line({"ready": 104, "unsteady": 9, "too short": 5, "unanalysable": 2}) == (
        "120 tracks: 104 ready, 9 unsteady, 5 too short, 2 unanalysable"
    )


@pytest.mark.parametrize(
    ("stage", "share", "overall"),
    [
        ("rendering 3/15", 0.41, 0.41),
        ("mastering", 0.885, 0.885),
        ("rendering 0/15", 0.0, 0.30),
        ("mastering", 1.0, 0.92),
    ],
)
def test_keeps_render_progress_inside_its_share_of_the_whole(stage: str, share: float, overall: float) -> None:
    recorder = Recorder()
    generate.rendering(recorder)(stage, share)
    assert recorder.calls == [(stage, pytest.approx(overall))]


def test_gives_each_analysis_round_a_shrinking_slice() -> None:
    bands = [generate.analysing_band(attempt) for attempt in range(generate.ROUNDS)]
    assert bands[0] == pytest.approx((0.05, 0.20))
    assert all(low < high <= 0.25 for low, high in bands)
    assert all(previous[1] == pytest.approx(following[0]) for previous, following in pairwise(bands))


def choice(track: Track, target: float) -> Choice:
    return Choice(track.path, track.artist, track.title, track.key, track.bpm, "House", 0.5, 0.5, target, "build", "start", 200.0)


@pytest.mark.parametrize(
    ("main", "gain"),
    [(-9.0, -5.0), (-1.0, -12.0), (-25.5, 11.5), (-30.0, 12.0)],
)
def test_levels_each_deck_by_its_main_section(main: float, gain: float) -> None:
    found = analysed(TRACKS[0])
    shape = found.structure
    loudness = tuple(main if shape.bass(bar) else main - 8.0 for bar in range(shape.bars))
    levelled = replace(found, lufs=-30.0, structure=replace(shape, loudness=loudness))
    selection = generate.Selection((choice(TRACKS[0], 123.0),), {TRACKS[0].path: levelled})
    assert generate.decks(selection, -14.0)[0].gain_db == pytest.approx(gain)


@pytest.mark.parametrize(("full_bars", "level"), [(0, -11.0), (15, -11.0), (16, -6.0)])
def test_falls_back_to_integrated_loudness_without_a_main_section(full_bars: int, level: float) -> None:
    found = analysed(TRACKS[0], bars=64)
    shape = found.structure
    low = tuple(0.0 if bar < full_bars else -20.0 for bar in range(shape.bars))
    levelled = replace(found, lufs=-11.0, structure=replace(shape, low=low, loudness=(-6.0,) * shape.bars))
    assert generate.main_loudness(levelled) == pytest.approx(level)


@pytest.mark.parametrize(
    ("bpms", "steady", "linked"),
    [((124.0, 126.0), (True, True), True), ((124.0, 132.0), (True, True), False), ((124.0, 124.0), (True, False), False)],
)
def test_links_only_steady_pairs_close_in_tempo(bpms: tuple[float, float], steady: tuple[bool, bool], linked: bool) -> None:
    a, b = (analysed(replace(TRACKS[0], bpm=bpm), steady=level) for bpm, level in zip(bpms, steady))
    assert generate.linked(a, b) == linked


def test_prepares_the_most_driving_tracks_first(tmp_path: Path) -> None:
    crate = plan.crate(TRACKS, SOUND, CLASSES, MOODS, "House")
    drive = dict(zip((track.path for track in crate.tracks), crate.drive.tolist()))
    top = max(drive, key=drive.__getitem__)
    analyser = Analyser()
    found = generate.prepare(library(tmp_path, uncached=frozenset({top})), "House", 3, load=shelf, analyse=analyser)
    assert list(found) == generate.likeliest(crate, 3)
    assert [drive[item] for item in found] == sorted(drive.values(), reverse=True)[:3]
    assert analyser.calls == [top]
    assert all(item is not None for item in found.values())
