import shutil
from pathlib import Path

import audio_files
import numpy as np
import pytest

from crate.device import media, timeline
from crate.device.media import Source

SEARCH = 2000


@pytest.fixture(scope="module")
def files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    return audio_files.build(tmp_path_factory.mktemp("media"))


def row(probe: media.Probe) -> tuple[int, int, int, int, int]:
    return probe.file_type, probe.sample_rate, probe.sample_depth, probe.bitrate, probe.channels


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        ("cbr_lavc.mp3", ""),
        ("cbr_lavc_48k.mp3", ""),
        ("cbr_lavc_32k.mp3", "32 kHz"),
        ("cbr_lame.mp3", ""),
        ("noxing.mp3", ""),
        ("mono.mp3", ""),
        ("vbr.mp3", "VBR MP3"),
        ("abr.mp3", "VBR MP3"),
        ("mpeg2.mp3", "22.05 kHz MP3"),
        ("flac96_24.flac", "FLAC"),
        ("flac44_16.flac", "FLAC"),
        ("alac.m4a", "ALAC"),
        ("aac.m4a", "AAC"),
        ("aac96.m4a", "AAC"),
        ("wav16_44.wav", ""),
        ("wav24_48.wav", ""),
        ("wav_mono.wav", ""),
        ("wav96.wav", "96 kHz"),
        ("wav24_ext.wav", "extensible WAV header"),
        ("wav_float.wav", "float WAV"),
        ("wav8.wav", "8-bit"),
        ("aiff16_44.aiff", ""),
        ("aiff24_48.aiff", ""),
        ("aiff_mono.aiff", ""),
        ("aiff88.aiff", "88.2 kHz"),
        ("aiff32.aiff", "32-bit"),
        ("aifc.aiff", "AIFF-C"),
        ("aiff_six.aiff", "6 channels"),
    ],
)
def test_policy_copies_only_what_the_deck_plays(files: dict[str, Path], name: str, reason: str) -> None:
    assert media.reason(media.source(files[name])) == reason


def test_mp3_with_stray_bytes_is_transcoded(files: dict[str, Path], tmp_path: Path) -> None:
    path = tmp_path / "padded.mp3"
    path.write_bytes(files["cbr_lame.mp3"].read_bytes() + bytes(1500))
    assert media.reason(media.source(path)) == "MP3 with stray bytes after its frames"


@pytest.mark.parametrize(
    ("rate", "target"),
    [(44100, 44100), (48000, 48000), (88200, 44100), (96000, 48000), (192000, 48000), (22050, 44100), (0, 44100)],
)
def test_transcodes_keep_the_rate_family(rate: int, target: int) -> None:
    assert media.target_rate(rate) == target


@pytest.mark.parametrize(
    ("name", "target", "format", "rate", "channels", "extension"),
    [
        ("flac96_24.flac", "aiff", "aiff", 48000, 2, ".aiff"),
        ("flac96_24.flac", "mp3", "mp3", 48000, 2, ".mp3"),
        ("flac_mono.flac", "aiff", "aiff", 44100, 1, ".aiff"),
        ("aac96.m4a", "aiff", "aiff", 48000, 2, ".aiff"),
        ("aiff88.aiff", "mp3", "mp3", 44100, 2, ".mp3"),
        ("aiff_six.aiff", "aiff", "aiff", 48000, 2, ".aiff"),
        ("wav24_48.wav", "aiff", "wav", 48000, 2, ".wav"),
        ("cbr_lavc.mp3", "aiff", "mp3", 44100, 2, ".mp3"),
        ("aiff16_44.aiff", "mp3", "aiff", 44100, 2, ".aiff"),
    ],
)
def test_plans_the_delivered_format(
    files: dict[str, Path], name: str, target: media.Target, format: str, rate: int, channels: int, extension: str
) -> None:
    plan = media.plan(media.source(files[name]), target)
    assert (plan.format, plan.sample_rate, plan.channels, plan.extension) == (format, rate, channels, extension)
    assert plan.file_type == media.FILE_TYPES[plan.format]


@pytest.mark.parametrize(
    ("name", "copied_as", "extension"),
    [
        ("wav16_44.wav", "really-wav.mp3", ".wav"),
        ("cbr_lavc.mp3", "really-mp3.wav", ".mp3"),
        ("aiff16_44.aiff", "really-aiff.wav", ".aiff"),
        ("aiff16_44.aiff", "short.aif", ".aif"),
        ("aiff16_44.aiff", "SHOUTY.AIF", ".aif"),
        ("cbr_lavc.mp3", "SHOUTY.MP3", ".mp3"),
    ],
)
def test_names_copies_after_the_format_they_hold(files: dict[str, Path], tmp_path: Path, name: str, copied_as: str, extension: str) -> None:
    path = tmp_path / copied_as
    shutil.copyfile(files[name], path)
    plan = media.plan(media.source(path), "aiff")
    assert (plan.copy, plan.extension) == (True, extension)


@pytest.mark.parametrize(
    ("name", "target", "file_type", "rate", "bitrate", "channels"),
    [
        ("flac96_24.flac", "aiff", 12, 48000, 1536, 2),
        ("flac96_24.flac", "mp3", 1, 48000, 320, 2),
        ("flac_mono.flac", "aiff", 12, 44100, 705, 1),
        ("flac_mono.flac", "mp3", 1, 44100, 320, 1),
        ("alac.m4a", "aiff", 12, 44100, 1411, 2),
        ("aac.m4a", "aiff", 12, 44100, 1411, 2),
        ("aac96.m4a", "mp3", 1, 48000, 320, 2),
        ("vbr.mp3", "aiff", 12, 44100, 1411, 2),
        ("vbr.mp3", "mp3", 1, 44100, 320, 2),
        ("mpeg2.mp3", "mp3", 1, 44100, 320, 2),
        ("cbr_lavc_32k.mp3", "mp3", 1, 44100, 320, 2),
        ("wav24_ext.wav", "aiff", 12, 48000, 1536, 2),
        ("wav_float.wav", "aiff", 12, 44100, 1411, 2),
        ("wav8.wav", "aiff", 12, 44100, 1411, 2),
        ("aiff88.aiff", "aiff", 12, 44100, 1411, 2),
        ("aiff_six.aiff", "mp3", 1, 48000, 320, 2),
    ],
)
def test_transcodes_probe_as_files_the_deck_plays(
    files: dict[str, Path], tmp_path: Path, name: str, target: media.Target, file_type: int, rate: int, bitrate: int, channels: int
) -> None:
    plan = media.plan(media.source(files[name]), target)
    output = tmp_path / f"out{plan.extension}"
    media.transcode(plan, output)
    probe = media.probe(output)
    assert row(probe) == (file_type, rate, 16, bitrate, channels)
    assert probe.size == output.stat().st_size
    assert probe.duration == pytest.approx(plan.source.duration, abs=0.1)
    assert media.reason(media.source(output)) == ""
    assert sorted(path.name for path in tmp_path.iterdir()) == [output.name]


def test_aiff_transcodes_are_plain_aiff(files: dict[str, Path], tmp_path: Path) -> None:
    output = tmp_path / "out.aiff"
    media.transcode(media.plan(media.source(files["flac96_24.flac"]), "aiff"), output)
    assert output.read_bytes()[:4] + output.read_bytes()[8:12] == b"FORMAIFF"


def test_mp3_transcodes_carry_a_tag_ffmpeg_trims(files: dict[str, Path], tmp_path: Path) -> None:
    output = tmp_path / "out.mp3"
    media.transcode(media.plan(media.source(files["flac96_24.flac"]), "mp3"), output)
    header = media.probe(output).header
    assert header is not None and header.family == "lavc" and not header.vbr
    start = float(audio_files.ffprobe(output, "stream=start_time")["start_time"])
    assert timeline.trimmed(header) == round(start * header.sample_rate)


def lag(reference: np.ndarray, other: np.ndarray) -> int:
    window = reference[SEARCH : len(reference) - SEARCH]
    scores = [float(np.dot(window, other[SEARCH + shift : SEARCH + shift + len(window)])) for shift in range(-SEARCH, SEARCH)]
    return int(np.argmax(scores)) - SEARCH


@pytest.mark.parametrize(
    ("name", "target"),
    [("bursts96.flac", "aiff"), ("bursts96.flac", "mp3"), ("bursts44.flac", "mp3"), ("bursts_vbr.mp3", "aiff"), ("bursts_vbr.mp3", "mp3")],
)
def test_transcodes_keep_the_source_timeline(files: dict[str, Path], tmp_path: Path, name: str, target: media.Target) -> None:
    plan = media.plan(media.source(files[name]), target)
    output = tmp_path / f"out{plan.extension}"
    media.transcode(plan, output)
    rate = plan.sample_rate
    assert lag(audio_files.decode(files[name], rate), audio_files.decode(output, rate)) == 0


def test_transcode_is_lossless_without_a_rate_or_depth_change(files: dict[str, Path], tmp_path: Path) -> None:
    output = tmp_path / "out.aiff"
    media.transcode(media.plan(media.source(files["flac44_16.flac"]), "aiff"), output)
    assert audio_files.pcm(output) == audio_files.pcm(files["flac44_16.flac"])


def source(kind: media.Kind, rate: int, depth: int, channels: int = 2, duration: float = 300.0, size: int = 1000) -> Source:
    return Source(Path(f"track.{kind}"), kind, rate, depth, channels, duration, size)


@pytest.mark.parametrize(
    ("found", "target", "soxr", "expected"),
    [
        (source("flac", 96000, 24), "aiff", True, ["-af", "aresample=48000:osf=s16:dither_method=triangular:resampler=soxr:precision=28"]),
        (source("flac", 96000, 24), "aiff", False, ["-af", "aresample=48000:osf=s16:dither_method=triangular"]),
        (source("flac", 44100, 24), "aiff", False, ["-af", "aresample=44100:osf=s16:dither_method=triangular"]),
        (source("aac", 44100, 0), "aiff", False, ["-af", "aresample=44100:osf=s16:dither_method=triangular"]),
        (source("flac", 44100, 16), "aiff", True, []),
        (source("flac", 48000, 16, channels=6), "aiff", False, ["-af", "aresample=48000:osf=s16:dither_method=triangular"]),
        (source("flac", 96000, 24), "mp3", True, ["-af", "aresample=48000:resampler=soxr:precision=28"]),
        (source("flac", 96000, 24), "mp3", False, ["-af", "aresample=48000"]),
        (source("flac", 44100, 24), "mp3", True, []),
    ],
)
def test_resamples_with_soxr_when_ffmpeg_has_it(
    monkeypatch: pytest.MonkeyPatch, found: Source, target: media.Target, soxr: bool, expected: list[str]
) -> None:
    monkeypatch.setattr(media, "has_soxr", lambda: soxr)
    command = media.command(media.plan(found, target), Path("out"))
    filters = command[command.index("-af") : command.index("-af") + 2] if "-af" in command else []
    assert filters == expected
    assert command[command.index("-ac") + 1] == str(min(found.channels, 2))


def test_soxr_probe_answers_either_way() -> None:
    assert media.has_soxr() in (True, False)


def test_failed_transcode_leaves_the_destination_alone(tmp_path: Path) -> None:
    broken = tmp_path / "broken.flac"
    broken.write_bytes(b"fLaC" + bytes(100))
    destination = tmp_path / "out" / "track.aiff"
    destination.parent.mkdir()
    destination.write_bytes(b"old")
    plan = media.Plan(Source(broken, "flac", 44100, 16, 2, 1.0, 104), "FLAC", "aiff", 44100, 2)
    with pytest.raises(media.MediaError, match="broken.flac"):
        media.transcode(plan, destination)
    assert destination.read_bytes() == b"old"
    assert [path.name for path in destination.parent.iterdir()] == ["track.aiff"]


@pytest.mark.parametrize(
    ("name", "file_type", "rate", "depth", "bitrate", "channels"),
    [
        ("cbr_lavc.mp3", 1, 44100, 16, 320, 2),
        ("cbr_lavc_48k.mp3", 1, 48000, 16, 320, 2),
        ("cbr_lame.mp3", 1, 44100, 16, 320, 2),
        ("mono.mp3", 1, 44100, 16, 320, 1),
        ("vbr.mp3", 1, 44100, 16, 0, 2),
        ("wav16_44.wav", 11, 44100, 16, 1411, 2),
        ("wav24_48.wav", 11, 48000, 24, 2304, 2),
        ("wav_mono.wav", 11, 44100, 16, 705, 1),
        ("aiff16_44.aiff", 12, 44100, 16, 1411, 2),
        ("aiff24_48.aiff", 12, 48000, 24, 2304, 2),
        ("aiff_mono.aiff", 12, 44100, 16, 705, 1),
    ],
)
def test_probes_what_the_track_row_needs(
    files: dict[str, Path], name: str, file_type: int, rate: int, depth: int, bitrate: int, channels: int
) -> None:
    probe = media.probe(files[name])
    assert row(probe) == (file_type, rate, depth, bitrate, channels)
    assert probe.size == files[name].stat().st_size
    assert probe.duration == pytest.approx(audio_files.SECONDS, abs=0.08)


@pytest.mark.parametrize("name", ["cbr_lavc.mp3", "cbr_lame.mp3", "noxing.mp3", "mono.mp3"])
def test_probes_the_frame_count_pvbr_needs(files: dict[str, Path], name: str) -> None:
    probe = media.probe(files[name])
    header = timeline.parse(files[name])
    assert probe.frames == header.counted_frames
    assert probe.duration == pytest.approx(probe.frames * 1152 / probe.sample_rate)


@pytest.mark.parametrize("name", ["wav16_44.wav", "aiff16_44.aiff"])
def test_pcm_probes_have_no_frames(files: dict[str, Path], name: str) -> None:
    probe = media.probe(files[name])
    assert (probe.frames, probe.header) == (0, None)


@pytest.mark.parametrize("name", ["flac44_16.flac", "alac.m4a", "aac.m4a"])
def test_probe_refuses_formats_the_deck_cant_play(files: dict[str, Path], name: str) -> None:
    with pytest.raises(media.MediaError, match="can't play"):
        media.probe(files[name])


@pytest.mark.parametrize(
    ("found", "target", "size"),
    [
        (source("wav", 44100, 16, size=52_920_044), "aiff", 52_920_044),
        (source("flac", 96000, 24), "aiff", 54 + 300 * 48000 * 2 * 2),
        (source("flac", 44100, 16, channels=1), "aiff", 54 + 300 * 44100 * 2),
        (source("aac", 48000, 0), "aiff", 54 + 300 * 48000 * 2 * 2),
        (source("flac", 44100, 16), "mp3", 2800 + 300 * 40_000),
        (source("wav", 44100, 16, size=52_920_044), "mp3", 52_920_044),
    ],
)
def test_estimates_each_delivered_size(found: Source, target: media.Target, size: int) -> None:
    assert media.delivered_size(media.plan(found, target)) == size


@pytest.mark.parametrize("target", ["aiff", "mp3"])
def test_estimate_matches_a_real_export(files: dict[str, Path], tmp_path: Path, target: media.Target) -> None:
    sources = [media.source(path) for path in files.values()]
    plans = [media.plan(found, target) for found in sources]
    outputs = [tmp_path / f"{index}{plan.extension}" for index, plan in enumerate(plans)]
    for plan, output in zip(plans, outputs):
        if not plan.copy:
            media.transcode(plan, output)
    actual = sum(plan.source.size if plan.copy else output.stat().st_size for plan, output in zip(plans, outputs))
    estimate = media.estimate(sources, target)
    assert estimate.total_bytes == pytest.approx(actual, rel=0.02)
    assert (estimate.copies, estimate.transcodes) == (sum(plan.copy for plan in plans), sum(not plan.copy for plan in plans))
    assert estimate.reasons["FLAC"] == sum(path.suffix == ".flac" for path in files.values())
    assert sum(estimate.reasons.values()) == estimate.transcodes


@pytest.mark.parametrize(("value", "expected"), [("44100", 44100), (2, 2), (None, 0), ("", 0), ("N/A", 0)])
def test_reads_whole_numbers_whether_ffprobe_gives_text_or_numbers(value: str | int | None, expected: int) -> None:
    assert media.whole(value) == expected
