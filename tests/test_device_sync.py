import re
from pathlib import Path
from typing import BinaryIO

from crate.device import sync


def test_names_its_temporary_files_after_crate(tmp_path: Path) -> None:
    seen: list[str] = []

    def fill(file: BinaryIO) -> None:
        seen.extend(path.name for path in tmp_path.iterdir())
        file.write(b"library")

    sync.write(tmp_path / "export.pdb", fill)
    assert [bool(re.fullmatch(r"\.crate-\w+\.pdb", name)) for name in seen] == [True], seen
    assert [path.name for path in tmp_path.iterdir()] == ["export.pdb"]
