import json
import os
import subprocess
from pathlib import Path

import pytest
from audio_files import pcm
from mutagen.id3 import ID3

from crate import cli, retag, retag_write, tagging
from crate.retag import Confidence, PlanFile

PROPOSED = {
    "artist": "Vakula & Dusty Baron",
    "title": "Follow Shot (Dub)",
    "album": "Autumn Leleka",
    "albumartist": "Vakula",
    "label": "Leleka",
    "catalognumber": "LEL 004",
    "year": "2016",
    "tracknumber": "4",
    "position": "B2",
    "genre": "Deep House, Techno",
    "discogs_release_id": "4082147",
    "discogs_url": "https://www.discogs.com/release/4082147",
}
FORMATS = {
    "track.flac": ("vorbis", ["-c:a", "flac"]),
    "track.mp3": ("id3", ["-c:a", "libmp3lame"]),
    "track_v23.mp3": ("id3", ["-c:a", "libmp3lame", "-id3v2_version", "3"]),
    "track.m4a": ("mp4", ["-c:a", "aac"]),
    "track.aiff": ("id3", ["-c:a", "pcm_s16be", "-write_id3v2", "1"]),
    "track.aif": ("id3", ["-c:a", "pcm_s16be", "-f", "aiff"]),
    "track.wav": ("id3", ["-c:a", "pcm_s16le"]),
}
RAW = {
    "vorbis": {"LABEL": ["Leleka"], "ORGANIZATION": ["Leleka"], "DATE": ["2016"], "WWWAUDIOSOURCE": [PROPOSED["discogs_url"]]},
    "id3": {"TPUB": ["Leleka"], "TDRC": ["2016"], "TXXX:CATALOGNUMBER": ["LEL 004"], "WOAS": [PROPOSED["discogs_url"]]},
    "mp4": {"----:com.apple.iTunes:LABEL": ["Leleka"], "©day": ["2016"], "trkn": ["4"], "©gen": ["Deep House, Techno"]},
}


def made(path: Path, *args: str) -> Path:
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=1", "-metadata", "title=Old Title", *args, str(path)]
    subprocess.run(command, check=True)
    os.utime(path, ns=(1_600_000_000_000_000_000, 1_500_000_000_000_000_000))
    return path


def planned(path: Path, confidence: Confidence = "high", proposed: dict[str, str] = PROPOSED) -> PlanFile:
    reading = retag.read(str(path), 1)
    stat = path.stat()
    return PlanFile(
        path=str(path),
        size=stat.st_size,
        mtime_ns=stat.st_mtime_ns,
        format=reading.found.codec.name if reading.found else None,
        release_key="folder:x",
        release_id=4082147,
        release="Vakula - Autumn Leleka",
        position="B2",
        discogs_title="Follow Shot (Dub)",
        confidence=confidence,
        reasons=[],
        current=reading.current,
        proposed=proposed,
        changes=[field for field, value in proposed.items() if reading.current[field] != value],
    )


def saved(folder: Path, files: list[PlanFile]) -> Path:
    plan = folder / "plan.json"
    plan.write_text(json.dumps({"files": files}))
    return plan


def times(path: Path) -> tuple[int, int]:
    stat = path.stat()
    return stat.st_atime_ns, stat.st_mtime_ns


@pytest.mark.parametrize("name", list(FORMATS))
def test_writes_every_tag_and_leaves_the_audio_and_times_alone(tmp_path: Path, name: str) -> None:
    codec, args = FORMATS[name]
    path = made(tmp_path / name, *args)
    audio, before, plan = pcm(path), times(path), planned(path)
    opened = tagging.opened(path)
    original = tagging.raw(opened, tagging.keys(opened, plan["changes"]))
    results, record = retag_write.write(saved(tmp_path, [plan]), "high")
    found = tagging.opened(path)
    assert found is not None and found.codec.name == codec
    assert [result.outcome for result in results] == ["written"]
    assert tagging.current(found) == PROPOSED
    assert tagging.raw(found, list(RAW[codec])) == RAW[codec]
    assert (pcm(path), times(path)) == (audio, before)
    assert json.loads(record.read_text())["original"] == original


def test_keeps_the_id3_version(tmp_path: Path) -> None:
    path = made(tmp_path / "old.mp3", "-c:a", "libmp3lame", "-id3v2_version", "3")
    retag_write.write(saved(tmp_path, [planned(path)]), "high")
    assert ID3(path).version == (2, 3, 0)


@pytest.mark.parametrize(
    ("confidence", "minimum", "written"),
    [("high", "high", True), ("medium", "high", False), ("medium", "medium", True), ("low", "medium", False), ("low", "low", True)],
)
def test_only_writes_files_matched_well_enough(tmp_path: Path, confidence: Confidence, minimum: Confidence, written: bool) -> None:
    path = made(tmp_path / "track.flac", "-c:a", "flac")
    results, _ = retag_write.write(saved(tmp_path, [planned(path, confidence)]), minimum)
    assert (len(results), tagging.current(tagging.opened(path))["title"] == PROPOSED["title"]) == (int(written), written)


@pytest.mark.parametrize("change", [lambda path: os.utime(path, ns=(0, 0)), lambda path: path.write_bytes(path.read_bytes() + b"\0")])
def test_refuses_files_changed_since_the_plan(tmp_path: Path, change: object) -> None:
    path = made(tmp_path / "track.flac", "-c:a", "flac")
    plan = saved(tmp_path, [planned(path)])
    change(path)
    before = (path.read_bytes(), times(path))
    results, _ = retag_write.write(plan, "high")
    assert [(result.outcome, result.detail) for result in results] == [("refused", "changed since the plan was made")]
    assert (path.read_bytes(), times(path)) == before


def test_carries_on_past_a_file_it_cannot_write(tmp_path: Path) -> None:
    gone, kept = made(tmp_path / "gone.flac", "-c:a", "flac"), made(tmp_path / "kept.flac", "-c:a", "flac")
    plan = saved(tmp_path, [planned(gone), planned(kept)])
    gone.unlink()
    results, _ = retag_write.write(plan, "high")
    assert [result.outcome for result in results] == ["failed", "written"]
    assert sorted(path.name for path in tmp_path.iterdir() if path.suffix == ".flac") == ["kept.flac"]


@pytest.mark.parametrize("name", list(FORMATS))
def test_undo_puts_the_old_tags_back(tmp_path: Path, name: str) -> None:
    path = made(tmp_path / name, *FORMATS[name][1])
    original, before = tagging.current(tagging.opened(path)), times(path)
    _, record = retag_write.write(saved(tmp_path, [planned(path)]), "high")
    results = retag_write.undo(record)
    assert [result.outcome for result in results] == ["written"]
    assert (tagging.current(tagging.opened(path)), times(path)) == (original, before)


def test_undo_refuses_files_changed_after_the_write(tmp_path: Path) -> None:
    path = made(tmp_path / "track.flac", "-c:a", "flac")
    _, record = retag_write.write(saved(tmp_path, [planned(path)]), "high")
    os.utime(path, ns=(0, 0))
    assert [result.outcome for result in retag_write.undo(record)] == ["refused"]
    assert tagging.current(tagging.opened(path))["title"] == PROPOSED["title"]


def test_writes_and_undoes_from_the_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = made(tmp_path / "track.flac", "-c:a", "flac")
    cli.main(["retag", "--write", str(saved(tmp_path, [planned(path), planned(path, "low")]))])
    written = capsys.readouterr().out.splitlines()
    record = written[-1].rsplit(" ", 1)[1]
    cli.main(["retag", "--undo", record])
    assert (written[0], capsys.readouterr().out.strip()) == (
        "Retagged 1 files; 0 refused, 0 failed",
        "Put back the tags of 1 files; 0 refused, 0 failed",
    )
