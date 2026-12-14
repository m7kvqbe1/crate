import pytest

from crate_sort.camelot import camelot, sort_key


@pytest.mark.parametrize(
    ("key", "scale", "code"),
    [
        ("A", "minor", "8A"),
        ("C", "major", "8B"),
        ("F", "minor", "4A"),
        ("F#", "major", "2B"),
        ("Gb", "major", "2B"),
        ("G#", "minor", "1A"),
        ("C#", "minor", "12A"),
        ("Db", "major", "3B"),
        ("H", "minor", None),
        (None, "minor", None),
        ("A", "dorian", None),
    ],
)
def test_maps_keys_to_camelot(key: str | None, scale: str | None, code: str | None) -> None:
    assert camelot(key, scale) == code


def test_orders_round_the_wheel_with_unknown_keys_last() -> None:
    assert sorted(["12A", None, "2B", "1A", "2A", "10B"], key=sort_key) == ["1A", "2A", "2B", "10B", "12A", None]
