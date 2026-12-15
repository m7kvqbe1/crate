import io
from pathlib import Path

import pytest

from crate_sort import analyse, models, notes, roles
from crate_sort.mix import vocals

ESSENTIA = "https://essentia.upf.edu/models"


class Dropped(io.BytesIO):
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

    def __call__(self, url: str, timeout: float | None = None) -> io.BytesIO:
        self.requested.append(url)
        self.timeouts.append(timeout)
        body = f"weights from {url}".encode()
        return Dropped(body) if self.dropping else io.BytesIO(body)


@pytest.fixture
def network(monkeypatch: pytest.MonkeyPatch) -> Network:
    fake = Network()
    monkeypatch.setattr(analyse.urllib.request, "urlopen", fake)
    return fake


def test_lists_every_model_file_the_pipeline_needs() -> None:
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
    )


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


def test_refuses_to_download_a_model_that_is_not_listed(tmp_path: Path, network: Network) -> None:
    with pytest.raises(KeyError):
        analyse.download(tmp_path, "mood_electronic-discogs-effnet-1")
    assert network.requested == []


def test_leaves_no_half_downloaded_model_behind(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(analyse.urllib.request, "urlopen", Network(dropping=True))
    with pytest.raises(ConnectionResetError):
        analyse.download(tmp_path, models.EXTRACTOR)
    assert list(tmp_path.iterdir()) == []


def test_gives_up_on_a_download_that_stalls(tmp_path: Path, network: Network) -> None:
    analyse.download(tmp_path, models.EXTRACTOR)
    assert network.timeouts == [60, 60]
