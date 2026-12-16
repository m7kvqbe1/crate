import numpy as np
import pytest

from crate_sort.mix import harmony
from crate_sort.mix.model import QA_RATE

EDGES = np.array([0.0, 4.0, 8.0])


def tones(*frequencies: float) -> np.ndarray:
    times = np.arange(int(EDGES[-1] * QA_RATE)) / QA_RATE
    return np.sum([np.sin(2 * np.pi * frequency * times) for frequency in frequencies], axis=0)


def test_splits_the_bass_register_from_the_notes_above_it() -> None:
    found = harmony.registers(tones(110.0, 554.37), QA_RATE, EDGES)
    assert found.shape == (2, 2, 12)
    assert [int(np.argmax(row)) for row in found[0]] == [0, 4]
    assert found.sum(axis=1) == pytest.approx(harmony.harmonic_chroma(tones(110.0, 554.37), QA_RATE, EDGES))
