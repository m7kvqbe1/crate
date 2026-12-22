import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import fake_steps
import pytest
import seeded
from fake_steps import STAMP, failing, meeting, printing

from crate import pipeline
from crate.pipeline import BEAT_GRIDS, Pipeline, PipelineState, Resuming, Status, Step

CHOOSE = "choose one or more steps: scan, discogs, analyse, cluster, export"


def test_runs_each_step_as_a_crate_command() -> None:
    assert pipeline.step_command("analyse") == [sys.executable, "-m", "crate", "analyse"]


def test_stamps_times_in_iso_8601_with_the_offset() -> None:
    assert datetime.fromisoformat(pipeline.now()).utcoffset() is not None


def test_starts_idle() -> None:
    assert Pipeline(fake_steps.unexpected).status() == Status("idle", (), (), None)


def test_runs_each_step_and_follows_its_progress() -> None:
    runner = fake_steps.pipeline(
        {
            "scan": printing("@progress 0.000 finding tracks", "@progress 0.500 scanning 1/2", "scanned 2 tracks"),
            "discogs": printing("[1/1] Anton Zap - Pepper Exchange EP: Deep House", "@progress 1.000 looking up 1/1", "matched 1 of 1", ""),
        }
    )
    assert runner.start(["scan", "discogs"]) == Status("running", (Step("scan", "Scan"), Step("discogs", "Discogs")))
    assert fake_steps.settled(runner) == Status(
        "done",
        (
            Step("scan", "Scan", "done", 1.0, "scanning 1/2", "scanned 2 tracks", STAMP, STAMP),
            Step("discogs", "Discogs", "done", 1.0, "looking up 1/1", "matched 1 of 1", STAMP, STAMP),
        ),
        ("scanned 2 tracks", "[1/1] Anton Zap - Pepper Exchange EP: Deep House", "matched 1 of 1", ""),
        None,
    )


def test_runs_steps_with_progress_on_in_the_current_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CRATE_HOME", str(tmp_path))
    monkeypatch.delenv("CRATE_PROGRESS", raising=False)
    runner = fake_steps.pipeline({"scan": "import os\nprint(os.environ['CRATE_PROGRESS'], os.environ['CRATE_HOME'])"})
    runner.start(["scan"])
    assert fake_steps.settled(runner).log == (f"1 {tmp_path}",)


def test_keeps_the_input_of_each_step_open_while_it_runs() -> None:
    script = "import os, select\nprint(os.environ.get('CRATE_STOP_WITH_STDIN'), 'closed' if select.select([0], [], [], 0.2)[0] else 'open')"
    runner = fake_steps.pipeline({"scan": script})
    runner.start(["scan"])
    assert fake_steps.settled(runner).log == ("1 open",)


def test_a_step_stops_with_everything_it_started_once_its_input_closes() -> None:
    command = [sys.executable, "-c", fake_steps.TETHERED]
    environment = {**os.environ, **pipeline.ENVIRONMENT}
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=environment, start_new_session=True) as step:
        assert step.stdin and step.stdout
        pids = [int(pid) for pid in step.stdout.readline().split()]
        assert len(pids) == 2 and all(fake_steps.alive(pid) for pid in pids)
        step.stdin.close()
        assert all(fake_steps.gone(pid) for pid in pids)


def test_runs_steps_in_pipeline_order_whatever_order_they_are_asked_for() -> None:
    runner = Pipeline(lambda name: [sys.executable, "-c", f"print({name!r})"], clock=lambda: STAMP)
    assert runner.start(["export", "scan", "cluster"]) == Status(
        "running", (Step("scan", "Scan"), Step("cluster", "Cluster"), Step("export", "Export"))
    )
    assert fake_steps.settled(runner).log == ("scan", "cluster", "export")


@pytest.mark.parametrize(("retry", "log"), [(False, ("scan", "analyse")), (True, ("scan", "analyse --retry-errors"))])
def test_asks_the_analysis_to_retry_failed_tracks_only_when_told_to(retry: bool, log: tuple[str, ...]) -> None:
    runner = Pipeline(lambda name: [sys.executable, "-c", "import sys; print(*sys.argv[1:])", name], clock=lambda: STAMP)
    runner.start(["scan", "analyse"], retry)
    assert fake_steps.settled(runner).log == log


def test_a_failing_step_fails_the_run_and_skips_the_rest() -> None:
    runner = fake_steps.pipeline(
        {
            "scan": printing("scanned 2 tracks"),
            "discogs": failing(1, "Traceback (most recent call last):", "FileNotFoundError: no Discogs token"),
            "cluster": printing("6 vibe playlists"),
        }
    )
    runner.start(["scan", "discogs", "cluster"])
    assert fake_steps.settled(runner) == Status(
        "failed",
        (
            Step("scan", "Scan", "done", 1.0, None, "scanned 2 tracks", STAMP, STAMP),
            Step("discogs", "Discogs", "failed", None, None, "FileNotFoundError: no Discogs token", STAMP, STAMP),
            Step("cluster", "Cluster", "skipped"),
        ),
        ("scanned 2 tracks", "Traceback (most recent call last):", "FileNotFoundError: no Discogs token"),
        "Discogs failed with exit code 1",
    )


def test_a_step_that_fell_short_counts_as_done_and_the_rest_carry_on() -> None:
    runner = fake_steps.pipeline(
        {
            "discogs": failing(3, "Discogs turned down your token, so 2 releases weren't looked up"),
            "cluster": printing("6 vibe playlists"),
        }
    )
    runner.start(["discogs", "cluster"])
    assert fake_steps.settled(runner) == Status(
        "done",
        (
            Step("discogs", "Discogs", "done", 1.0, None, "Discogs turned down your token, so 2 releases weren't looked up", STAMP, STAMP),
            Step("cluster", "Cluster", "done", 1.0, None, "6 vibe playlists", STAMP, STAMP),
        ),
        ("Discogs turned down your token, so 2 releases weren't looked up", "6 vibe playlists"),
        None,
    )


@pytest.mark.parametrize("name", ["scan", "analyse", "cluster", "export"])
def test_only_discogs_may_fall_short(name: str) -> None:
    runner = fake_steps.pipeline({name: failing(3, "stopped short")})
    runner.start([name])
    found = fake_steps.settled(runner)
    assert (found.state, found.steps[0].state) == ("failed", "failed")


def test_carries_on_past_crate_discogs_without_a_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CRATE_HOME", str(tmp_path / "home"))
    seeded.database(tmp_path / "home" / "state.db")
    runner = Pipeline(clock=lambda: STAMP)
    runner.start(["discogs"])
    found = fake_steps.settled(runner)
    assert (found.state, found.steps[0].state, found.steps[0].summary) == ("done", "done", "No Discogs token yet, so 3 releases weren't looked up")


def test_looks_up_discogs_while_analysing_and_clusters_once_both_are_done(tmp_path: Path) -> None:
    runner = fake_steps.pipeline(
        {
            "discogs": meeting("discogs", "analyse", "matched 1 of 1"),
            "analyse": meeting("analyse", "discogs", "analysed 2 tracks", pause=0.3),
            "cluster": printing("6 vibe playlists"),
        },
        str(tmp_path),
    )
    runner.start(["discogs", "analyse", "cluster"])
    assert fake_steps.until(runner, lambda status: [step.state for step in status.steps] == ["running", "running", "waiting"])
    assert fake_steps.settled(runner) == Status(
        "done",
        (
            Step("discogs", "Discogs", "done", 1.0, None, "matched 1 of 1", STAMP, STAMP),
            Step("analyse", "Analyse", "done", 1.0, None, "analysed 2 tracks", STAMP, STAMP),
            Step("cluster", "Cluster", "done", 1.0, None, "6 vibe playlists", STAMP, STAMP),
        ),
        ("matched 1 of 1", "analysed 2 tracks", "6 vibe playlists"),
        None,
    )


def test_a_failing_lookup_lets_the_analysis_finish_then_fails_the_run(tmp_path: Path) -> None:
    runner = fake_steps.pipeline(
        {
            "discogs": meeting("discogs", "analyse") + "\n" + failing(1, "urllib.error.URLError: offline"),
            "analyse": meeting("analyse", "discogs", "analysed 2 tracks", pause=0.3),
            "cluster": printing("never"),
        },
        str(tmp_path),
    )
    runner.start(["discogs", "analyse", "cluster"])
    assert fake_steps.settled(runner) == Status(
        "failed",
        (
            Step("discogs", "Discogs", "failed", None, None, "urllib.error.URLError: offline", STAMP, STAMP),
            Step("analyse", "Analyse", "done", 1.0, None, "analysed 2 tracks", STAMP, STAMP),
            Step("cluster", "Cluster", "skipped"),
        ),
        ("urllib.error.URLError: offline", "analysed 2 tracks"),
        "Discogs failed with exit code 1",
    )


def test_fails_a_step_that_cannot_start() -> None:
    runner = Pipeline(lambda name: [f"/nowhere/{name}"], clock=lambda: STAMP)
    runner.start(["scan", "discogs"])
    assert fake_steps.settled(runner) == Status(
        "failed",
        (Step("scan", "Scan", "failed", finished=STAMP), Step("discogs", "Discogs", "skipped")),
        (),
        "Scan couldn't start: [Errno 2] No such file or directory: '/nowhere/scan'",
    )


def test_keeps_the_last_400_lines_of_output_cut_to_500_characters() -> None:
    runner = fake_steps.pipeline({"scan": "for line in range(450):\n    print(f'{line:03d}' + 'x' * 600)"})
    runner.start(["scan"])
    status = fake_steps.settled(runner)
    assert [line[:3] for line in status.log] == [f"{line:03d}" for line in range(50, 450)]
    assert {len(line) for line in status.log} == {500}
    assert status.steps[0].summary == status.log[-1]


def test_stopping_ends_the_running_step_and_everything_it_started() -> None:
    runner = fake_steps.pipeline({"scan": fake_steps.SLEEPER, "discogs": printing("never")})
    runner.start(["scan", "discogs"])
    line = fake_steps.logged(runner).log[0]
    pids = [int(pid) for pid in line.split()]
    assert all(fake_steps.alive(pid) for pid in pids)
    began = time.monotonic()
    runner.stop()
    assert time.monotonic() - began < 2
    assert all(fake_steps.gone(pid) for pid in pids)
    assert runner.status() == Status(
        "stopped",
        (Step("scan", "Scan", "stopped", None, None, line, STAMP, STAMP), Step("discogs", "Discogs", "skipped")),
        (line,),
        None,
    )


def test_stopping_ends_the_lookup_and_the_analysis_together() -> None:
    runner = fake_steps.pipeline({"discogs": fake_steps.SLEEPER, "analyse": fake_steps.SLEEPER, "cluster": printing("never")})
    runner.start(["discogs", "analyse", "cluster"])
    lines = fake_steps.until(runner, lambda status: len(status.log) == 2).log
    pids = [int(pid) for line in lines for pid in line.split()]
    began = time.monotonic()
    runner.stop()
    assert time.monotonic() - began < 2
    assert all(fake_steps.gone(pid) for pid in pids)
    assert (runner.status().state, [step.state for step in runner.status().steps]) == ("stopped", ["stopped", "stopped", "skipped"])


def test_kills_steps_that_ignore_the_request_to_stop_within_one_grace_period() -> None:
    runner = fake_steps.pipeline({"discogs": fake_steps.STUBBORN, "analyse": fake_steps.STUBBORN}, grace=0.5)
    runner.start(["discogs", "analyse"])
    pids = [int(line) for line in fake_steps.until(runner, lambda status: len(status.log) == 2).log]
    began = time.monotonic()
    runner.stop()
    assert 0.5 <= time.monotonic() - began < 1
    assert all(fake_steps.gone(pid) for pid in pids)


def test_kills_a_step_that_ignores_the_request_to_stop() -> None:
    runner = fake_steps.pipeline({"scan": fake_steps.STUBBORN}, grace=0.3)
    runner.start(["scan"])
    pid = int(fake_steps.logged(runner).log[0])
    began = time.monotonic()
    runner.stop()
    assert 0.3 <= time.monotonic() - began < 3
    assert fake_steps.gone(pid)
    assert (runner.status().state, runner.status().steps[0].state) == ("stopped", "stopped")


def test_runs_one_pipeline_at_a_time_and_starts_afresh_afterwards(tmp_path: Path) -> None:
    release = tmp_path / "release"
    runner = fake_steps.pipeline({"cluster": fake_steps.WAITING, "export": printing("wrote rekordbox.xml")}, str(release))
    assert runner.start(["cluster"]) == Status("running", (Step("cluster", "Cluster"),))
    assert runner.start(["export"]) is None
    assert fake_steps.until(runner, lambda status: status.steps[0].share is not None) == Status(
        "running", (Step("cluster", "Cluster", "running", 0.5, "grouping vibes", None, STAMP),)
    )
    release.touch()
    assert fake_steps.settled(runner).steps[0].summary == "6 vibe playlists"
    assert runner.start(["export"]) == Status("running", (Step("export", "Export"),))
    assert fake_steps.settled(runner).log == ("wrote rekordbox.xml",)


def test_stopping_with_nothing_running_changes_nothing() -> None:
    runner = fake_steps.pipeline({"scan": printing("scanned 0 tracks")})
    runner.stop()
    assert runner.status() == Status()
    runner.start(["scan"])
    assert fake_steps.settled(runner).state == "done"


@pytest.mark.parametrize(
    ("steps", "error"),
    [
        (None, CHOOSE),
        ("scan", CHOOSE),
        ({"scan": True}, CHOOSE),
        ([], CHOOSE),
        (["tidy"], 'unknown step "tidy"'),
        (["Scan"], 'unknown step "Scan"'),
        (["scan", 3, None, ["cluster"]], 'unknown step 3; unknown step null; unknown step ["cluster"]'),
        (["export", "scan", "export"], "export is listed more than once"),
        (["tidy", "tidy", "cluster", "cluster"], 'unknown step "tidy"; cluster is listed more than once'),
    ],
)
def test_refuses_steps_it_cannot_run(steps: object, error: str) -> None:
    runner = Pipeline(fake_steps.unexpected)
    with pytest.raises(pipeline.InvalidSteps) as refused:
        runner.start(steps)
    assert str(refused.value) == error
    assert runner.status() == Status()


@pytest.mark.parametrize(
    ("steps", "retry", "error"),
    [
        (["analyse"], "yes", "retry must be true or false"),
        (["analyse"], 1, "retry must be true or false"),
        ([], None, f"{CHOOSE}; retry must be true or false"),
    ],
)
def test_refuses_a_retry_that_is_not_true_or_false(steps: object, retry: object, error: str) -> None:
    runner = Pipeline(fake_steps.unexpected)
    with pytest.raises(pipeline.InvalidSteps) as refused:
        runner.start(steps, retry)
    assert str(refused.value) == error
    assert runner.status() == Status()


def test_runs_the_beat_grids_on_their_own() -> None:
    runner = fake_steps.pipeline({"grids": printing("@progress 0.500 analysing 1/2 tracks", "Analysed 2 tracks")}, plan=BEAT_GRIDS)
    assert runner.start(["grids"]) == Status("running", (Step("grids", "Beat grids"),))
    assert fake_steps.settled(runner).steps[0].summary == "Analysed 2 tracks"


def test_the_beat_grids_take_no_library_steps() -> None:
    with pytest.raises(pipeline.InvalidSteps, match='unknown step "scan"'):
        Pipeline(fake_steps.unexpected, plan=BEAT_GRIDS).start(["scan"])


def test_says_how_it_ended_once_it_has() -> None:
    ended: list[Status] = []
    runner = fake_steps.pipeline({"scan": printing("scanned 2 tracks")}, then=ended.append)
    runner.start(["scan"])
    fake_steps.settled(runner)
    assert [status.state for status in fake_steps.until_true(lambda: ended)] == ["done"]


def resumed(paused: bool, update: PipelineState) -> bool:
    beats = fake_steps.beats(printing("Analysed 1 track"))
    beats.paused = paused
    beats.resume(Status(update))
    return beats.job.status().state != "idle"


@pytest.mark.parametrize(
    ("paused", "update", "expected"),
    [
        (False, "done", True),
        (True, "done", True),
        (True, "failed", True),
        (False, "failed", False),
        (True, "stopped", False),
        (False, "stopped", False),
    ],
)
def test_carries_on_with_the_beat_grids_after_a_library_update(paused: bool, update: PipelineState, expected: bool) -> None:
    assert resumed(paused, update) is expected


def test_pausing_stops_the_beat_grids_and_remembers_they_were_running() -> None:
    beats = fake_steps.beats(fake_steps.SLEEPER)
    beats.job.start(["grids"])
    pids = [int(pid) for pid in fake_steps.logged(beats.job).log[0].split()]
    beats.pause()
    assert (beats.job.status().state, beats.paused) == ("stopped", True)
    assert all(fake_steps.gone(pid) for pid in pids)


def test_pausing_idle_beat_grids_leaves_nothing_to_resume() -> None:
    beats = Resuming(Pipeline(fake_steps.unexpected, plan=BEAT_GRIDS))
    beats.pause()
    assert beats.paused is False
