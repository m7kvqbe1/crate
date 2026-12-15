import json
from pathlib import Path

import pytest

from crate_sort import review
from crate_sort.cluster import Playlist
from crate_sort.config import Config


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (None, None),
        ("bytes=0-1", (0, 1)),
        ("bytes=100-", (100, 999)),
        ("bytes=-200", (800, 999)),
        ("bytes=900-5000", (900, 999)),
        ("bytes=1000-", None),
        ("bytes=-", None),
        ("items=0-1", None),
        ("bytes=5-3", None),
    ],
)
def test_parses_range_requests(header: str | None, expected: tuple[int, int] | None) -> None:
    assert review.byte_range(header, 1000) == expected


def test_saves_edited_vibes_as_curated_playlists(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    config.playlists_path.write_text(json.dumps({"vibes": [], "mixes": [{"name": "120–123 BPM"}]}))
    vibes: list[Playlist] = [
        {"id": "vibe-1", "name": " Sunday Dub ", "folder": "", "tracks": ["/a.flac"]},
        {"id": "vibe-2", "name": "Emptied", "folder": "House", "tracks": []},
        {"id": "unsorted", "name": "Unsorted", "folder": "Unsorted", "tracks": ["/b.flac"]},
    ]
    assert review.save(config, vibes) == 1
    assert json.loads(config.curated_path.read_text()) == [{"name": "Sunday Dub", "folder": "Unfiled", "tracks": ["/a.flac"]}]
    assert json.loads(config.playlists_path.read_text())["mixes"] == [{"name": "120–123 BPM"}]
