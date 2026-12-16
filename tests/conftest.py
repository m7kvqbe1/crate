import os
import subprocess
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

Command = str | bytes | os.PathLike[str] | Sequence[str | bytes | os.PathLike[str]]


def program(args: Command) -> str:
    named = args if isinstance(args, (str, bytes, os.PathLike)) else next(iter(args), "")
    return Path(os.fsdecode(named)).name


@pytest.fixture(autouse=True)
def scratch_home(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CRATE_HOME", str(tmp_path_factory.mktemp("crate-home")))


@pytest.fixture(autouse=True)
def untouched_bin(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    refused: list[Command] = []
    spawn = subprocess.Popen.__init__

    def refuse_trash(process: subprocess.Popen[str], args: Command, *rest: object, **options: object) -> None:
        if program(args) == "trash":
            refused.append(args)
            raise PermissionError(f"refused {args!r}: give setup.Helpers a fake run so tests leave the real Bin alone")
        spawn(process, args, *rest, **options)

    monkeypatch.setattr(subprocess.Popen, "__init__", refuse_trash)
    yield
    assert refused == [], "a test ran trash without a fake run"
