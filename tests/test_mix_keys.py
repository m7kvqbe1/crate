import pytest

from crate_sort.mix import keys


@pytest.mark.parametrize(("bpm", "folded"), [(124.0, 124.0), (62.0, 124.0), (31.0, 124.0), (250.0, 125.0), (180.0, 90.0), (70.0, 70.0), (0.0, 0.0)])
def test_folds_tempo_into_the_mixing_octave(bpm: float, folded: float) -> None:
    assert keys.fold_bpm(bpm) == pytest.approx(folded)


@pytest.mark.parametrize(
    ("key", "semitones", "shifted"),
    [("8A", 0, "8A"), ("8A", 1, "3A"), ("8A", -1, "1A"), ("5B", 1, "12B"), ("6B", 1, "1B"), ("12A", -1, "5A"), (None, 1, None)],
)
def test_shifts_camelot_keys_by_semitones(key: str | None, semitones: int, shifted: str | None) -> None:
    assert keys.shift_key(key, semitones) == shifted


@pytest.mark.parametrize(("current", "candidate", "score"), [("8A", "8A", 1.0), ("8A", "9A", 0.9), ("8A", "8B", 0.85), ("8A", "3A", 0.3), ("8A", None, 0.5)])
def test_scores_key_compatibility(current: str, candidate: str | None, score: float) -> None:
    assert keys.key_score(current, candidate) == score
