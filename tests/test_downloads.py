import hashlib
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from crate import downloads

BODY = b"model weights " * 1000
GOOD = hashlib.sha256(BODY).hexdigest()
BODIES: dict[int | str, bytes] = {200: BODY, "short": BODY[:100], "stall": BODY[:100], "slow": BODY[:100]}


@dataclass
class Host:
    replies: list[int | str]
    requests: list[str] = field(default_factory=list)
    release: threading.Event = field(default_factory=threading.Event)

    def url(self, port: int) -> str:
        return f"http://127.0.0.1:{port}/models/weights.onnx"


@contextmanager
def hosting(host: Host) -> Iterator[str]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            host.requests.append(self.path)
            reply = host.replies[min(len(host.requests), len(host.replies)) - 1]
            self.send_response(reply if isinstance(reply, int) else 200)
            self.send_header("Content-Length", str(len(BODY)))
            self.end_headers()
            self.wfile.write(BODIES.get(reply, b""))
            self.wfile.flush()
            if reply == "stall":
                host.release.wait(5)
            if reply == "slow":
                host.release.wait(5)
                self.wfile.write(BODY[100:])

        def log_message(self, format: str, *args: object) -> None:
            return None

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
    thread.start()
    try:
        yield host.url(server.server_address[1])
    finally:
        host.release.set()
        server.shutdown()
        server.server_close()


@pytest.fixture(autouse=True)
def impatient(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(downloads, "TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(downloads, "RETRY_SECONDS", 0.0)


def test_keeps_a_download_that_matches_its_checksum(tmp_path: Path) -> None:
    target = tmp_path / "models" / "weights.onnx"
    reports: list[tuple[int, int | None]] = []
    with hosting(Host([200])) as url:
        assert downloads.fetch(url, target, GOOD, lambda got, size: reports.append((got, size))) == target
    assert target.read_bytes() == BODY
    assert [path.name for path in target.parent.iterdir()] == ["weights.onnx"]
    assert reports[-1] == (len(BODY), len(BODY))


def test_throws_away_a_download_that_does_not_match_its_checksum(tmp_path: Path) -> None:
    host = Host([200])
    with hosting(host) as url, pytest.raises(downloads.DownloadError) as failed:
        downloads.fetch(url, tmp_path / "weights.onnx", hashlib.sha256(b"other weights").hexdigest())
    assert str(failed.value) == "weights.onnx didn't match its checksum, so it was thrown away. Try again later."
    assert list(tmp_path.iterdir()) == []
    assert len(host.requests) == 1


def test_retries_a_download_that_stalls_then_gives_up_cleanly(tmp_path: Path) -> None:
    host = Host(["stall"])
    started = time.monotonic()
    with hosting(host) as url, pytest.raises(downloads.DownloadError) as failed:
        downloads.fetch(url, tmp_path / "weights.onnx", GOOD)
    assert str(failed.value) == "weights.onnx didn't arrive (timed out). Try again later."
    assert len(host.requests) == downloads.ATTEMPTS
    assert time.monotonic() - started < 5
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(("replies", "requests"), [([503, 200], 2), (["short", 200], 2), ([429, 502, 200], 3)])
def test_retries_a_download_that_fails_for_a_moment(tmp_path: Path, replies: list[int | str], requests: int) -> None:
    host = Host(replies)
    with hosting(host) as url:
        downloads.fetch(url, tmp_path / "weights.onnx", GOOD)
    assert len(host.requests) == requests
    assert [path.read_bytes() for path in tmp_path.iterdir()] == [BODY]


def test_does_not_retry_a_download_that_is_not_there(tmp_path: Path) -> None:
    host = Host([404])
    with hosting(host) as url, pytest.raises(downloads.DownloadError) as failed:
        downloads.fetch(url, tmp_path / "weights.onnx", GOOD)
    assert str(failed.value) == "weights.onnx didn't arrive (HTTP Error 404: Not Found). Try again later."
    assert len(host.requests) == 1
    assert list(tmp_path.iterdir()) == []


def test_waits_for_a_download_of_the_same_model_already_under_way(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(downloads, "TIMEOUT_SECONDS", 5)
    host = Host(["slow", 200])
    target = tmp_path / "weights.onnx"
    with hosting(host) as url, ThreadPoolExecutor(2) as pool:
        first = pool.submit(downloads.fetch, url, target, GOOD)
        while not host.requests:
            time.sleep(0.01)
        second = pool.submit(downloads.fetch, url, target, GOOD)
        time.sleep(0.2)
        host.release.set()
        assert [first.result(5), second.result(5)] == [target, target]
    assert len(host.requests) == 1
    assert [path.name for path in tmp_path.iterdir()] == ["weights.onnx"]
    assert target.read_bytes() == BODY


def test_writes_over_a_partial_left_by_an_earlier_download(tmp_path: Path) -> None:
    (tmp_path / ".weights.onnx.part").write_bytes(b"half a download")
    with hosting(Host([200])) as url:
        downloads.fetch(url, tmp_path / "weights.onnx", GOOD)
    assert sorted(path.name for path in tmp_path.iterdir()) == ["weights.onnx"]


@pytest.mark.parametrize(
    ("got", "size", "stage"),
    [
        (0, 81_058_141, "downloading the beat model (0 of 81 MB)"),
        (40_500_000, 81_058_141, "downloading the beat model (40 of 81 MB)"),
        (3_200_000, None, "downloading the beat model (3 MB)"),
    ],
)
def test_reports_download_progress_as_a_stage(got: int, size: int | None, stage: str) -> None:
    calls: list[tuple[str, float]] = []
    downloads.reporting(lambda said, share: calls.append((said, share)), "the beat model", 0.3)(got, size)
    assert calls == [(stage, 0.3)]
