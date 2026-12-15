from pathlib import Path

import seeded

from crate_sort import db


def test_counts_what_has_been_scanned_looked_up_and_analysed(tmp_path: Path) -> None:
    seeded.database(tmp_path / "state.db")
    assert db.counts(db.connect(tmp_path / "state.db")) == seeded.COUNTS


def test_counts_nothing_in_a_new_database(tmp_path: Path) -> None:
    assert db.counts(db.connect(tmp_path / "state.db")) == dict.fromkeys(seeded.COUNTS, 0)
