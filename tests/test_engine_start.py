import os
import shutil
import subprocess
from pathlib import Path

import pytest

START = Path(__file__).parent.parent / "desktop" / "engine" / "start.sh"
STAMP = "new-stamp"
FIRST_TIME = "Setting up Crate for the first time. It downloads about 1 GB, so this takes a few minutes."
NEW_VERSION = "Setting up the new version of Crate. It only downloads what changed, so this is quicker than the first time."
FAKE_UV = """#!/bin/sh
case "$1" in
  venv)
    for target; do :; done
    mkdir -p "$target/bin"
    printf '#!/bin/sh\\necho "Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)"\\n' > "$target/bin/crate"
    chmod +x "$target/bin/crate"
    ;;
  pip)
    case "$*" in
      *--requirement*)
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
    env = {"HOME": str(home), "PATH": os.environ["PATH"], **extra}
    finished = subprocess.run(["/bin/sh", str(script)], env=env, capture_output=True, text=True, timeout=60, check=True)
    return finished.stdout.splitlines()


@pytest.mark.parametrize(
    ("before", "first_line"),
    [
        ({}, FIRST_TIME),
        ({STAMP: False}, FIRST_TIME),
        ({"old-stamp": False}, FIRST_TIME),
        ({"old-stamp": True}, NEW_VERSION),
    ],
)
def test_says_whether_it_is_a_first_setup_or_a_new_version(tmp_path: Path, before: dict[str, bool], first_line: str) -> None:
    home = tmp_path / "home"
    for name, ready in before.items():
        (support(home) / "engine" / name).mkdir(parents=True)
        if ready:
            (support(home) / "engine" / name / ".ready").touch()
    lines = start(app(tmp_path), home)
    assert lines[0] == first_line
    assert lines[-2:] == ["Crate is set up", "Review page: http://127.0.0.1:4321/  (Ctrl+C to stop)"]
    assert sorted(path.name for path in (support(home) / "engine").iterdir()) == [STAMP]


def test_counts_only_what_this_setup_downloads(tmp_path: Path) -> None:
    home = tmp_path / "home"
    cache = support(home) / "cache"
    cache.mkdir(parents=True)
    (cache / "earlier").write_bytes(bytes(50 * 1024 * 1024))
    lines = start(app(tmp_path), home, FAKE_DOWNLOAD_MB="2", FAKE_DOWNLOAD_SECONDS="6")
    progress = [line for line in lines if line.startswith("Setting up Crate:")]
    assert progress[:1] == ["Setting up Crate: 2 MB downloaded so far"]
