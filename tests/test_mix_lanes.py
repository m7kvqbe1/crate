import numpy as np
import pytest

from crate_sort.mix import lanes
from crate_sort.mix.model import Lane, Point


@pytest.mark.parametrize(
    ("points", "beats", "expected"),
    [
        ((), [0.0, 10.0], [1.0, 1.0]),
        ((Point(4, 0.5),), [0.0, 10.0], [0.5, 0.5]),
        ((Point(0, 0.0), Point(4, 1.0)), [-1.0, 0.0, 2.0, 4.0, 9.0], [0.0, 0.0, 0.5, 1.0, 1.0]),
        ((Point(0, 0.0), Point(4, 1.0, "sine")), [2.0], [np.sin(np.pi / 4)]),
        ((Point(0, 1.0), Point(4, 0.0, "cosine")), [2.0], [np.cos(np.pi / 4)]),
        ((Point(0, 1.0), Point(4, 1.0), Point(4, 0.0), Point(8, 0.0)), [3.999, 4.0, 6.0], [1.0, 0.0, 0.0]),
    ],
)
def test_evaluates_fader_points(points: tuple[Point, ...], beats: list[float], expected: list[float]) -> None:
    assert lanes.evaluate(Lane("fader", points), "fader", np.array(beats)) == pytest.approx(expected, abs=1e-9)


def test_log_curve_sweeps_frequency_evenly_per_octave() -> None:
    sweep = Lane("highpass", (Point(0, 100.0), Point(8, 1600.0, "log")))
    assert lanes.evaluate(sweep, "highpass", np.array([0.0, 2.0, 4.0, 8.0])) == pytest.approx([100.0, 200.0, 400.0, 1600.0])


@pytest.mark.parametrize(("control", "neutral"), [("fader", 1.0), ("low", 0.0), ("highpass", 20.0), ("lowpass", 20000.0), ("vocal", 1.0)])
def test_missing_lanes_hold_neutral_values(control: str, neutral: float) -> None:
    assert lanes.evaluate(None, control, np.array([0.0, 100.0])) == pytest.approx([neutral, neutral])


@pytest.mark.parametrize(("decibels", "expected"), [(0.0, 1.0), (-6.0, 0.501187), (-80.0, 0.0), (-120.0, 0.0), (6.0, 1.995262)])
def test_converts_decibels_with_kill_at_minus_eighty(decibels: float, expected: float) -> None:
    assert float(lanes.gain(np.array([decibels]))[0]) == pytest.approx(expected, abs=1e-6)


def test_merges_incoming_and_outgoing_lanes_per_control() -> None:
    incoming = Lane("fader", (Point(0, 0.0), Point(16, 1.0, "sine")))
    outgoing = Lane("fader", (Point(32, 1.0), Point(64, 0.0, "cosine")))
    low = Lane("low", (Point(31.9, 0.0), Point(32, -80.0)))
    merged = lanes.merged([lanes.shifted(incoming, 100), lanes.shifted(outgoing, 400), low])
    assert [lane.control for lane in merged] == ["fader", "low"]
    assert [point.beat for point in merged[0].points] == [100, 116, 432, 464]
    assert lanes.evaluate(merged[0], "fader", np.array([300.0]))[0] == pytest.approx(1.0)
    assert lanes.find(merged, "low") == low
    assert lanes.find(merged, "echo") is None
