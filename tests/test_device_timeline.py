from dataclasses import replace
from pathlib import Path

import audio_files
import pytest

from crate_sort.device import timeline

LAME_DELAY = 576


@pytest.fixture(scope="module")
def files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    return audio_files.build(tmp_path_factory.mktemp("timeline"))


@pytest.mark.parametrize(
    ("name", "tag", "family", "vbr", "counted", "played", "channels", "samples_per_frame"),
    [
        ("cbr_lavc.mp3", "Info", "lavc", False, False, False, 2, 1152),
        ("cbr_lavc_48k.mp3", "Info", "lavc", False, False, False, 2, 1152),
        ("cbr_lame.mp3", "Info", "lame", False, True, True, 2, 1152),
        ("vbr.mp3", "Xing", "lavc", True, False, False, 2, 1152),
        ("abr.mp3", "Xing", "lavc", True, False, False, 2, 1152),
        ("noxing.mp3", "", "none", False, False, False, 2, 1152),
        ("mono.mp3", "Info", "lavc", False, False, True, 1, 1152),
        ("mpeg2.mp3", "Info", "lavc", False, False, False, 2, 576),
    ],
)
def test_reads_the_header_frame(
    files: dict[str, Path],
    name: str,
    tag: str,
    family: str,
    vbr: bool,
    counted: bool,
    played: bool,
    channels: int,
    samples_per_frame: int,
) -> None:
    header = timeline.parse(files[name])
    assert (header.tag, header.family, header.vbr) == (tag, family, vbr)
    assert (header.counted, header.played) == (counted, played)
    assert (header.channels, header.samples_per_frame, header.trailing) == (channels, samples_per_frame, 0)
    assert header.delay == (LAME_DELAY if tag else 0)


@pytest.mark.parametrize(
    ("flip", "counted", "played"),
    [(0x00, True, True), (0x30, True, True), (0x08, False, True), (0x04, False, True), (0x01, False, True), (0xC0, False, False)],
)
def test_header_frame_rules_read_byte_3(files: dict[str, Path], tmp_path: Path, flip: int, counted: bool, played: bool) -> None:
    data = bytearray(files["cbr_lame.mp3"].read_bytes())
    start = data.index(b"Info") - audio_files.INFO_OFFSET
    data[start + 3] ^= flip
    path = tmp_path / "flipped.mp3"
    path.write_bytes(bytes(data))
    header = timeline.parse(path)
    assert (header.counted, header.played) == (counted, played)


@pytest.mark.parametrize("name", ["cbr_lavc.mp3", "cbr_lame.mp3", "vbr.mp3", "abr.mp3", "noxing.mp3", "mono.mp3", "mpeg2.mp3"])
def test_counts_the_audio_frames_ffmpeg_decodes(files: dict[str, Path], name: str) -> None:
    header = timeline.parse(files[name])
    assert header.frames == int(audio_files.ffprobe(files[name], "stream=nb_read_packets")["nb_read_packets"])
    assert header.declared_frames in (None, header.frames)
    assert header.counted_frames == header.frames + header.counted


@pytest.mark.parametrize("name", ["cbr_lavc.mp3", "cbr_lavc_48k.mp3", "cbr_lame.mp3", "vbr.mp3", "noxing.mp3", "mono.mp3", "mpeg2.mp3"])
def test_trims_what_ffmpeg_trims(files: dict[str, Path], name: str) -> None:
    header = timeline.parse(files[name])
    start = float(audio_files.ffprobe(files[name], "stream=start_time")["start_time"])
    assert timeline.trimmed(header) == round(start * header.sample_rate)


@pytest.mark.parametrize(
    ("name", "samples"),
    [
        ("cbr_lame.mp3", 529 + LAME_DELAY + 1152),
        ("cbr_lavc.mp3", 529 + LAME_DELAY),
        ("cbr_lavc_48k.mp3", 529 + LAME_DELAY),
        ("noxing.mp3", 0),
        ("mono.mp3", 529 + LAME_DELAY + 1152),
        ("mpeg2.mp3", 529 + LAME_DELAY),
    ],
)
def test_offsets_follow_the_pioneer_timeline(files: dict[str, Path], name: str, samples: int) -> None:
    header = timeline.parse(files[name])
    offset = timeline.offset(header)
    assert offset.samples == samples
    assert offset.milliseconds == pytest.approx(samples * 1000 / header.sample_rate)


@pytest.mark.parametrize(
    ("encoder", "family", "trimmed"),
    [
        (b"LAME3.100", "lame", True),
        (b"LAME\x01\x02\x03\x04\x05", "lame", True),
        (b"Lavf62.12", "lavc", True),
        (b"Lame3.100", "other", False),
        (b"GOGO1.00 ", "other", False),
    ],
)
def test_only_encoders_ffmpeg_trusts_are_trimmed(
    files: dict[str, Path], tmp_path: Path, encoder: bytes, family: str, trimmed: bool
) -> None:
    data = bytearray(files["cbr_lavc.mp3"].read_bytes())
    start = data.index(b"Lavc")
    data[start : start + 9] = encoder
    path = tmp_path / "renamed.mp3"
    path.write_bytes(bytes(data))
    header = timeline.parse(path)
    assert header.family == family
    assert timeline.trimmed(header) == (529 + LAME_DELAY if trimmed else 0)
    assert timeline.trimmed(header) == round(float(audio_files.ffprobe(path, "stream=start_time")["start_time"]) * 44100)


def test_header_frame_of_low_rate_mp3s_is_half_as_long(files: dict[str, Path]) -> None:
    header = timeline.parse(files["mpeg2.mp3"])
    assert timeline.silence(header) == 0
    assert timeline.silence(replace(header, played=True)) == 576


@pytest.mark.parametrize(
    ("name", "played"),
    [("cbr_lame.mp3", 1), ("cbr_lavc.mp3", 0), ("cbr_lavc_48k.mp3", 0), ("noxing.mp3", 0), ("mono.mp3", 1), ("mpeg2.mp3", 0)],
)
def test_the_deck_plays_every_frame_ffmpeg_trims_and_the_header_frame_it_plays(files: dict[str, Path], name: str, played: int) -> None:
    header = timeline.parse(files[name])
    end = header.padding - timeline.DECODER_DELAY if timeline.trimmed(header) else 0
    decoded = len(audio_files.decode(files[name], header.sample_rate))
    assert timeline.length(header) == (header.frames + played) * header.samples_per_frame
    assert timeline.length(header) == timeline.offset(header).samples + decoded + end


@pytest.mark.parametrize("frames", [0, 1, 193, 15946])
def test_pvbr_is_zero_seek_entries_then_the_frame_count_trailer(frames: int) -> None:
    payload = timeline.pvbr(frames)
    assert len(payload) == 1620 - 16
    assert payload[:1600] == bytes(1600)
    assert int.from_bytes(payload[1600:], "big") == frames * 1152


def id3(payload: bytes) -> bytes:
    size = len(payload)
    return b"ID3\x03\x00\x00" + bytes(size >> shift & 0x7F for shift in (21, 14, 7, 0)) + payload


@pytest.mark.parametrize(
    "tags",
    [id3(b"APIC" + b"\xff\xfb\xe0\x44" * 5000), id3(b"APIC" + b"\xff\xfb\xe0\x44" * 5000) * 2, id3(b"") * 2000],
)
def test_skips_id3_tags_full_of_frame_sync_bytes(files: dict[str, Path], tmp_path: Path, tags: bytes) -> None:
    path = tmp_path / "tagged.mp3"
    path.write_bytes(tags + files["noxing.mp3"].read_bytes())
    assert timeline.parse(path) == timeline.parse(files["noxing.mp3"])


@pytest.mark.parametrize(
    ("tail", "stray"),
    [
        (b"TAG" + bytes(125), False),
        (b"APETAGEX" + bytes(24), False),
        (b"\x00" * 1500, True),
        (b"junk" * 400, True),
    ],
)
def test_measures_stray_bytes_after_the_last_frame(files: dict[str, Path], tmp_path: Path, tail: bytes, stray: bool) -> None:
    path = tmp_path / "tail.mp3"
    path.write_bytes(files["cbr_lame.mp3"].read_bytes() + tail)
    header = timeline.parse(path)
    assert header.trailing == (len(tail) if stray else 0)
    assert header.frames == timeline.parse(files["cbr_lame.mp3"]).frames


def test_a_truncated_last_frame_is_stray(files: dict[str, Path], tmp_path: Path) -> None:
    path = tmp_path / "cut.mp3"
    path.write_bytes(files["cbr_lavc.mp3"].read_bytes()[:-500])
    header = timeline.parse(path)
    assert header.frames == timeline.parse(files["cbr_lavc.mp3"]).frames - 1
    assert 0 < header.trailing < 1045


def test_junk_between_frames_ends_the_walk(files: dict[str, Path], tmp_path: Path) -> None:
    data = files["cbr_lavc.mp3"].read_bytes()
    path = tmp_path / "spliced.mp3"
    path.write_bytes(data[: len(data) // 2] + b"junk" * 100 + data[len(data) // 2 :])
    header = timeline.parse(path)
    assert header.frames < timeline.parse(files["cbr_lavc.mp3"]).frames
    assert header.trailing > len(data) // 3


@pytest.mark.parametrize("name", ["wav16_44.wav", "flac44_16.flac", "aiff16_44.aiff"])
def test_refuses_files_without_layer_iii_frames(files: dict[str, Path], name: str) -> None:
    with pytest.raises(timeline.Mp3Error):
        timeline.parse(files[name])


def test_refuses_an_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "empty.mp3"
    path.touch()
    with pytest.raises(timeline.Mp3Error):
        timeline.parse(path)
