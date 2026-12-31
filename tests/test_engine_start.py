import os
import shutil
import subprocess
from pathlib import Path

import pytest

START = Path(__file__).parent.parent / "desktop" / "engine" / "start.sh"
STAMP = "new-stamp"
FIRST_TIME = "Setting up Crate. The first time downloads about 1 GB."
NEW_VERSION = "Setting up the new version. It downloads only what changed."
STARTING = "Starting Crate. The first start after setting up can take a minute."
SET_UP = ["Crate is set up", STARTING, "Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)"]
FAKE_UV = """#!/bin/sh
echo "$*" >> "$FAKE_UV_CALLS"
case "$1" in
  venv)
    for target; do :; done
    mkdir -p "$target/bin"
    touch "$target/pyvenv.cfg"
    printf '#!/bin/sh\\n' > "$target/bin/python"
    printf '#!/bin/sh\\necho "Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)"\\n' > "$target/bin/crate"
    chmod +x "$target/bin/python" "$target/bin/crate"
    ;;
  pip)
    case "$2" in
      sync)
        mkdir -p "$UV_CACHE_DIR"
        dd if=/dev/zero of="$UV_CACHE_DIR/wheel" bs=1048576 count="${FAKE_DOWNLOAD_MB:-0}" 2> /dev/null
        sleep "${FAKE_DOWNLOAD_SECONDS:-0}"
        ;;
    esac
    ;;
esac
"""


def app(tmp_path: Path) -> Path:
    engine = tmp_path / "app" / "engine"
    (engine / "bin").mkdir(parents=True)
    shutil.copy(START, engine / "start.sh")
    (engine / "stamp").write_text(f"{STAMP}\n")
    (engine / "requirements.txt").write_text("")
    (engine / "crate-0.0.0-py3-none-any.whl").write_bytes(b"")
    uv = engine / "bin" / "uv"
    uv.write_text(FAKE_UV)
    uv.chmod(0o755)
    return engine / "start.sh"


def support(home: Path) -> Path:
    return home / "Library" / "Application Support" / "Crate"


def start(script: Path, home: Path, **extra: str) -> list[str]:
    env = {"HOME": str(home), "PATH": os.environ["PATH"], "FAKE_UV_CALLS": str(home.parent / "uv-calls"), **extra}
    finished = subprocess.run(["/bin/sh", str(script)], env=env, capture_output=True, text=True, timeout=60, check=True)
    return finished.stdout.splitlines()


def uv_calls(home: Path) -> list[str]:
    calls = home.parent / "uv-calls"
    return calls.read_text().splitlines() if calls.exists() else []


def ready_engine(home: Path, stamp: str) -> Path:
    engine = support(home) / "engine"
    (engine / "bin").mkdir(parents=True)
    (engine / "pyvenv.cfg").touch()
    (engine / "bin" / "python").write_text("#!/bin/sh\n")
    (engine / "bin" / "crate").write_text('#!/bin/sh\necho "Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)"\n')
    (engine / "bin" / "python").chmod(0o755)
    (engine / "bin" / "crate").chmod(0o755)
    (engine / "numpy.so").write_bytes(b"native")
    (engine / ".ready").write_text(f"{stamp}\n")
    return engine


def old_layout(home: Path, name: str, ready: bool) -> None:
    (support(home) / "engine" / name).mkdir(parents=True)
    if ready:
        (support(home) / "engine" / name / ".ready").touch()


@pytest.mark.parametrize(
    ("before", "first_line"),
    [
        ({}, FIRST_TIME),
        ({"old-stamp": False}, FIRST_TIME),
        ({"old-stamp": True}, NEW_VERSION),
    ],
)
def test_sets_up_a_fresh_engine_over_an_older_layout(tmp_path: Path, before: dict[str, bool], first_line: str) -> None:
    home = tmp_path / "home"
    for name, ready in before.items():
        old_layout(home, name, ready)
    lines = start(app(tmp_path), home)
    assert lines[0] == first_line
    assert lines[-3:] == SET_UP
    assert not any((support(home) / "engine" / name).exists() for name in before)
    assert (support(home) / "engine" / ".ready").read_text() == f"{STAMP}\n"


def test_updates_the_engine_in_place_for_a_new_version(tmp_path: Path) -> None:
    home = tmp_path / "home"
    engine = ready_engine(home, "old-stamp")
    library = (engine / "numpy.so").stat().st_ino
    lines = start(app(tmp_path), home)
    assert lines[0] == NEW_VERSION
    assert lines[-3:] == SET_UP
    assert [call.split()[:2] for call in uv_calls(home)] == [["pip", "sync"], ["pip", "install"]]
    assert (engine / "numpy.so").stat().st_ino == library
    assert (engine / ".ready").read_text() == f"{STAMP}\n"


def test_starts_without_setting_up_when_the_engine_is_ready(tmp_path: Path) -> None:
    home = tmp_path / "home"
    ready_engine(home, STAMP)
    lines = start(app(tmp_path), home)
    assert lines == ["Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)"]
    assert uv_calls(home) == []


def test_rebuilds_an_engine_whose_python_no_longer_runs(tmp_path: Path) -> None:
    home = tmp_path / "home"
    engine = ready_engine(home, "old-stamp")
    (engine / "bin" / "python").unlink()
    start(app(tmp_path), home)
    assert uv_calls(home)[0].startswith("venv")
    assert not (engine / "numpy.so").exists()


def test_counts_only_what_this_setup_downloads(tmp_path: Path) -> None:
    home = tmp_path / "home"
    cache = support(home) / "cache"
    cache.mkdir(parents=True)
    (cache / "earlier").write_bytes(bytes(50 * 1024 * 1024))
    lines = start(app(tmp_path), home, FAKE_DOWNLOAD_MB="2", FAKE_DOWNLOAD_SECONDS="6")
    progress = [line for line in lines if line.startswith("Setting up Crate:")]
    assert progress[:1] == ["Setting up Crate: 2 MB downloaded so far"]
