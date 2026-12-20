import fcntl
import hashlib
import http.client
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

TIMEOUT_SECONDS = 60
ATTEMPTS = 3
RETRY_SECONDS = 5.0
BLOCK = 1 << 20
MB = 1_000_000
BUSY = frozenset({408, 425, 429, 500, 502, 503, 504})
NETWORK = (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException)

Report = Callable[[int, int | None], None]
Progress = Callable[[str, float], None]


class DownloadError(Exception):
    pass


def quiet(got: int, size: int | None) -> None:
    return None


def reporting(progress: Progress, label: str, share: float) -> Report:
    def report(got: int, size: int | None) -> None:
        amount = f"{got // MB} of {size // MB} MB" if size else f"{got // MB} MB"
        progress(f"downloading {label} ({amount})", share)

    return report


def partial(target: Path) -> Path:
    return target.with_name(f".{target.name}.part")


def transient(error: Exception) -> bool:
    return not isinstance(error, urllib.error.HTTPError) or error.code in BUSY


def reason(error: Exception) -> str:
    said = error.reason if isinstance(error, urllib.error.URLError) and not isinstance(error, urllib.error.HTTPError) else error
    return str(said) or type(error).__name__


def received(url: str, temp: Path, report: Report) -> str:
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response, temp.open("wb") as file:
        size = int(response.headers.get("Content-Length", 0)) or None
        report(0, size)
        for block in iter(lambda: response.read(BLOCK), b""):
            file.write(block)
            digest.update(block)
            report(file.tell(), size)
        if size and file.tell() < size:
            raise urllib.error.ContentTooShortError(f"only got {file.tell()} of {size} bytes", (str(temp), response.headers))
        file.flush()
        os.fsync(file.fileno())
    return digest.hexdigest()


@contextmanager
def locked(folder: Path) -> Iterator[None]:
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def fetch(url: str, target: Path, sha256: str, report: Report = quiet, attempts: int = ATTEMPTS) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    with locked(target.parent):
        return target if target.exists() else attempt(url, target, sha256, report, attempts)


def attempt(url: str, target: Path, sha256: str, report: Report, attempts: int) -> Path:
    temp = partial(target)
    try:
        if received(url, temp, report) != sha256:
            raise DownloadError(f"{target.name} didn't match its checksum, so it was thrown away. Try again later.")
        return temp.replace(target)
    except NETWORK as error:
        if attempts > 1 and transient(error):
            time.sleep(RETRY_SECONDS)
            return attempt(url, target, sha256, report, attempts - 1)
        raise DownloadError(f"{target.name} didn't arrive ({reason(error)}). Try again later.") from error
    finally:
        temp.unlink(missing_ok=True)
