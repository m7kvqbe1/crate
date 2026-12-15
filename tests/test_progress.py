from collections.abc import Iterator

import pytest

from crate_sort import progress


@pytest.mark.parametrize(
    ("share", "message", "line"),
    [
        (0, "finding tracks", "@progress 0.000 finding tracks"),
        (0.5, "scanning 5/10", "@progress 0.500 scanning 5/10"),
        (1 / 3, "looking up 1/3", "@progress 0.333 looking up 1/3"),
        (1, "analysing 10/10", "@progress 1.000 analysing 10/10"),
        (1.7, "overshot", "@progress 1.000 overshot"),
        (-0.2, "undershot", "@progress 0.000 undershot"),
        (0.25, "two\nlines", "@progress 0.250 two lines"),
    ],
)
def test_formats_progress_lines(share: float, message: str, line: str) -> None:
    assert progress.line(share, message) == line


@pytest.mark.parametrize(
    ("line", "parsed"),
    [
        ("@progress 0.500 scanning 5/10", (0.5, "scanning 5/10")),
        ("@progress 1 done", (1.0, "done")),
        ("@progress 0.25", (0.25, "")),
        ("@progress 2.0 overshot", (1.0, "overshot")),
        ("@progress -0.5 undershot", None),
        ("@progress soon", None),
        ("progress 0.5 scanning", None),
        ("[1/2] Anton Zap - Pepper Exchange EP: Deep House", None),
    ],
)
def test_reads_progress_lines_back(line: str, parsed: tuple[float, str] | None) -> None:
    assert progress.parse(line) == parsed


def clock(moments: list[float]) -> progress.Clock:
    ticks: Iterator[float] = iter(moments)
    return lambda: next(ticks)


def test_reports_four_times_a_second_at_most_but_always_the_end(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CRATE_PROGRESS", "1")
    report = progress.reporter(clock([0.0, 0.1, 0.2, 0.3, 0.5, 0.6, 0.61]))
    for index in range(1, 8):
        report(index / 7, f"scanning {index}/7")
    assert capsys.readouterr().out.splitlines() == [
        "@progress 0.143 scanning 1/7",
        "@progress 0.571 scanning 4/7",
        "@progress 0.857 scanning 6/7",
        "@progress 1.000 scanning 7/7",
    ]


@pytest.mark.parametrize(("value", "printed"), [("1", ["@progress 0.500 halfway"]), ("0", []), ("", []), ("yes", [])])
def test_only_reports_when_crate_progress_is_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], value: str, printed: list[str]
) -> None:
    monkeypatch.setenv("CRATE_PROGRESS", value)
    progress.reporter()(0.5, "halfway")
    assert capsys.readouterr().out.splitlines() == printed


def test_stays_quiet_without_crate_progress(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("CRATE_PROGRESS", raising=False)
    report = progress.reporter()
    report(0.5, "halfway")
    report(1.0, "done")
    assert capsys.readouterr().out == ""


def test_reports_every_stage_without_a_throttle(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("CRATE_PROGRESS", "1")
    report = progress.reporter(clock([0.0, 0.01, 0.02]), interval=0)
    for share, stage in [(0.0, "loading tracks"), (0.3, "grouping vibes"), (1.0, "done")]:
        report(share, stage)
    assert capsys.readouterr().out.splitlines() == ["@progress 0.000 loading tracks", "@progress 0.300 grouping vibes", "@progress 1.000 done"]
