import hashlib
import io
import json
import re
from pathlib import Path

import pytest

from crate import analyse, downloads, models, notes, roles
from crate.mix import grid, render, vocals

ESSENTIA = "https://essentia.upf.edu/models"


class Published(io.BytesIO):
    def __init__(self, body: bytes, length: int | None) -> None:
        super().__init__(body)
        self.headers: dict[str, str] = {} if length is None else {"Content-Length": str(length)}


class Dropped(Published):
    def read(self, size: int | None = -1) -> bytes:
        chunk = super().read(size)
        if not chunk:
            raise ConnectionResetError("connection reset by peer")
        return chunk


class Network:
    def __init__(self, dropping: bool = False) -> None:
        self.dropping = dropping
        self.requested: list[str] = []
        self.timeouts: list[float | None] = []

    def __call__(self, url: str, timeout: float | None = None) -> Published:
        self.requested.append(url)
        self.timeouts.append(timeout)
        body = f"weights from {url}".encode()
        return Dropped(body, len(body)) if self.dropping else Published(body, len(body))


def checksum(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def trust(monkeypatch: pytest.MonkeyPatch, name: str, body: bytes) -> None:
    for suffix in models.SUFFIXES:
        monkeypatch.setitem(models.CHECKSUMS, f"{name}{suffix}", checksum(body))


@pytest.fixture(autouse=True)
def impatient(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(downloads, "RETRY_SECONDS", 0.0)


@pytest.fixture
def network(monkeypatch: pytest.MonkeyPatch) -> Network:
    fake = Network()
    monkeypatch.setattr(downloads.urllib.request, "urlopen", fake)
    for name, url in models.SOURCES.items():
        for suffix in models.SUFFIXES:
            monkeypatch.setitem(models.CHECKSUMS, f"{name}{suffix}", checksum(f"weights from {url}/{name}{suffix}".encode()))
    return fake


def test_lists_every_model_file_the_pipeline_and_mixes_need() -> None:
    assert models.FILES == (
        "discogs-effnet-bsdynamic-1.onnx",
        "discogs-effnet-bsdynamic-1.json",
        "voice_instrumental-discogs-effnet-1.onnx",
        "voice_instrumental-discogs-effnet-1.json",
        "mood_party-discogs-effnet-1.onnx",
        "mood_party-discogs-effnet-1.json",
        "mood_aggressive-discogs-effnet-1.onnx",
        "mood_aggressive-discogs-effnet-1.json",
        "mood_relaxed-discogs-effnet-1.onnx",
        "mood_relaxed-discogs-effnet-1.json",
        "mood_happy-discogs-effnet-1.onnx",
        "mood_happy-discogs-effnet-1.json",
        "mood_sad-discogs-effnet-1.onnx",
        "mood_sad-discogs-effnet-1.json",
        "danceability-discogs-effnet-1.onnx",
        "danceability-discogs-effnet-1.json",
        "beat_this-final0.ckpt",
        "htdemucs_ft-vocals-04573f0d.safetensors",
    )


def test_records_a_checksum_for_every_model_file_crate_downloads() -> None:
    assert sorted(models.CHECKSUMS) == sorted(models.FILES)
    assert {grid.CHECKPOINT, render.VOCAL_MODEL} == set(models.MIXING)
    assert all(re.fullmatch(r"[0-9a-f]{64}", value) for value in models.CHECKSUMS.values())


def test_lists_exactly_the_heads_the_pipeline_predicts_with() -> None:
    assert sorted({*roles.MOODS, notes.VOCAL_HEAD, vocals.HEAD}) == sorted(models.POSITIVE)
    assert vocals.HEAD_NAME in models.SOURCES


@pytest.mark.parametrize(
    ("name", "folder"),
    [
        ("discogs-effnet-bsdynamic-1", "feature-extractors/discogs-effnet"),
        ("mood_happy-discogs-effnet-1", "classification-heads/mood_happy"),
        ("voice_instrumental-discogs-effnet-1", "classification-heads/voice_instrumental"),
    ],
)
def test_downloads_a_listed_model_from_where_it_is_published(tmp_path: Path, network: Network, name: str, folder: str) -> None:
    assert analyse.download(tmp_path, name) == tmp_path / f"{name}.onnx"
    assert network.requested == [f"{ESSENTIA}/{folder}/{name}.onnx", f"{ESSENTIA}/{folder}/{name}.json"]
    assert (tmp_path / f"{name}.json").read_text() == f"weights from {ESSENTIA}/{folder}/{name}.json"


def test_downloads_only_the_files_a_model_is_missing(tmp_path: Path, network: Network) -> None:
    (tmp_path / "mood_sad-discogs-effnet-1.onnx").write_bytes(b"weights")
    analyse.download(tmp_path, "mood_sad-discogs-effnet-1")
    assert network.requested == [f"{ESSENTIA}/classification-heads/mood_sad/mood_sad-discogs-effnet-1.json"]
    assert (tmp_path / "mood_sad-discogs-effnet-1.onnx").read_bytes() == b"weights"


def test_fetches_the_style_list_a_step_needs_when_it_is_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    body = json.dumps({"classes": ["Electronic---House", "Electronic---Techno"]}).encode()
    trust(monkeypatch, models.EXTRACTOR, body)
    requested: list[str] = []

    def published(url: str, timeout: float) -> Published:
        requested.append(url)
        return Published(body, len(body))

    monkeypatch.setattr(downloads.urllib.request, "urlopen", published)
    assert analyse.style_classes(tmp_path / "models") == ["Electronic---House", "Electronic---Techno"]
    assert analyse.style_classes(tmp_path / "models") == ["Electronic---House", "Electronic---Techno"]
    assert requested == [f"{ESSENTIA}/feature-extractors/discogs-effnet/{models.EXTRACTOR}.json"]


def test_refuses_to_download_a_model_that_is_not_listed(tmp_path: Path, network: Network) -> None:
    with pytest.raises(KeyError):
        analyse.download(tmp_path, "mood_electronic-discogs-effnet-1")
    assert network.requested == []


def test_leaves_no_half_downloaded_model_behind(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    network = Network(dropping=True)
    monkeypatch.setattr(downloads.urllib.request, "urlopen", network)
    with pytest.raises(downloads.DownloadError, match="discogs-effnet-bsdynamic-1.onnx didn't arrive"):
        analyse.download(tmp_path, models.EXTRACTOR)
    assert len(network.requested) == downloads.ATTEMPTS
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("body", "length", "problem"),
    [
        (b"weig", 7, r"discogs-effnet-bsdynamic-1.onnx didn't arrive \(only got 4 of 7 bytes\)"),
        (b"tampered", 8, "discogs-effnet-bsdynamic-1.onnx didn't match its checksum"),
    ],
)
def test_throws_away_a_model_that_arrives_damaged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: bytes, length: int, problem: str
) -> None:
    trust(monkeypatch, models.EXTRACTOR, b"weights")
    monkeypatch.setattr(downloads.urllib.request, "urlopen", lambda url, timeout: Published(body, length))
    with pytest.raises(downloads.DownloadError, match=problem):
        analyse.download(tmp_path, models.EXTRACTOR)
    assert list(tmp_path.iterdir()) == []


def test_keeps_a_model_sent_without_saying_how_big_it_is(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    trust(monkeypatch, models.EXTRACTOR, b"weights")
    monkeypatch.setattr(downloads.urllib.request, "urlopen", lambda url, timeout: Published(b"weights", None))
    analyse.download(tmp_path, models.EXTRACTOR)
    assert [path.read_bytes() for path in sorted(tmp_path.iterdir())] == [b"weights", b"weights"]


def test_gives_up_on_a_download_that_stalls(tmp_path: Path, network: Network) -> None:
    analyse.download(tmp_path, models.EXTRACTOR)
    assert network.timeouts == [downloads.TIMEOUT_SECONDS, downloads.TIMEOUT_SECONDS]
