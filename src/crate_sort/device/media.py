import json
import os
import subprocess
import tempfile
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

import mutagen
from mutagen.aiff import AIFF
from mutagen.flac import FLAC
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen.wave import WAVE

from crate_sort.device import timeline
from crate_sort.device.paths import TEMP_PREFIX
from crate_sort.device.timeline import Mp3Header

Kind = Literal["mp3", "wav", "aiff", "flac", "alac", "aac", "other"]
Format = Literal["mp3", "wav", "aiff"]
Target = Literal["aiff", "mp3"]

FILE_TYPES: dict[Format, int] = {"mp3": 1, "wav": 11, "aiff": 12}
FORMATS: dict[Kind, Format] = {"mp3": "mp3", "wav": "wav", "aiff": "aiff"}
EXTENSIONS: dict[Format, str] = {"mp3": ".mp3", "wav": ".wav", "aiff": ".aiff"}
SUFFIXES: dict[Format, frozenset[str]] = {"mp3": frozenset({".mp3"}), "wav": frozenset({".wav"}), "aiff": frozenset({".aiff", ".aif"})}
KIND_NAMES: dict[Kind, str] = {"flac": "FLAC", "alac": "ALAC", "aac": "AAC", "other": "unsupported format"}
MP4_KINDS: dict[str, Kind] = {"alac": "alac", "mp4a": "aac"}
WAVE_QUIRKS = {1: "", 3: "float WAV", 0xFFFE: "extensible WAV header"}
PCM_KINDS = frozenset({"wav", "aiff"})
COPY_RATES = frozenset({44100, 48000})
COPY_DEPTHS = frozenset({16, 24})
FAMILY_48K = 48000
OTHER_RATE = 44100
TARGET_DEPTH = 16
MP3_DEPTH = 16
MP3_KBPS = 320
AIFF_HEADER_BYTES = 54
MP3_EXTRA_BYTES = 2800
SOXR = ":resampler=soxr:precision=28"
TIMEOUT_SECONDS = 60

Opened = mutagen.FileType | None


class MediaError(Exception):
    pass


@dataclass(frozen=True)
class Source:
    path: Path
    kind: Kind
    sample_rate: int
    depth: int
    channels: int
    duration: float
    size: int
    quirk: str = ""
    header: Mp3Header | None = None


@dataclass(frozen=True)
class Plan:
    source: Source
    reason: str
    format: Format
    sample_rate: int
    channels: int

    @property
    def copy(self) -> bool:
        return not self.reason

    @property
    def extension(self) -> str:
        suffix = self.source.path.suffix.lower()
        return suffix if self.copy and suffix in SUFFIXES[self.format] else EXTENSIONS[self.format]

    @property
    def file_type(self) -> int:
        return FILE_TYPES[self.format]


@dataclass(frozen=True)
class Probe:
    file_type: int
    sample_rate: int
    sample_depth: int
    bitrate: int
    duration: float
    size: int
    frames: int
    channels: int
    header: Mp3Header | None


@dataclass(frozen=True)
class Estimate:
    total_bytes: int
    copies: int
    transcodes: int
    reasons: dict[str, int]


def mp3_quirk(header: Mp3Header) -> str:
    checks = (
        (header.vbr, "VBR MP3"),
        (header.samples_per_frame != timeline.PVBR_FRAME_SAMPLES, f"{header.sample_rate / 1000:g} kHz MP3"),
        (header.trailing > 0, "MP3 with stray bytes after its frames"),
    )
    return next((text for failed, text in checks if failed), "")


def mp3_source(path: Path, _: Opened, size: int) -> Source:
    header = timeline.parse(path)
    return Source(path, "mp3", header.sample_rate, 0, header.channels, header.duration, size, mp3_quirk(header), header)


def wav_source(path: Path, audio: Opened, size: int) -> Source:
    info = audio.info
    quirk = WAVE_QUIRKS.get(info.audio_format, f"WAV format 0x{info.audio_format:04x}")
    return Source(path, "wav", info.sample_rate, info.bits_per_sample, info.channels, info.length, size, quirk)


def form_type(path: Path) -> bytes:
    with path.open("rb") as file:
        return file.read(12)[8:]


def aiff_source(path: Path, audio: Opened, size: int) -> Source:
    info = audio.info
    quirk = "" if form_type(path) == b"AIFF" else "AIFF-C"
    return Source(path, "aiff", info.sample_rate, info.bits_per_sample, info.channels, info.length, size, quirk)


def flac_source(path: Path, audio: Opened, size: int) -> Source:
    info = audio.info
    return Source(path, "flac", info.sample_rate, info.bits_per_sample, info.channels, info.length, size)


def mp4_source(path: Path, audio: Opened, size: int) -> Source:
    info = audio.info
    kind = MP4_KINDS.get(info.codec.split(".")[0], "other")
    depth = info.bits_per_sample if kind == "alac" else 0
    return Source(path, kind, info.sample_rate, depth, info.channels, info.length, size, info.codec if kind == "other" else "")


def ffprobe(path: Path) -> dict[str, dict[str, str]]:
    fields = "stream=codec_name,sample_rate,channels,bits_per_raw_sample:format=duration"
    command = ["ffprobe", "-v", "error", "-select_streams", "a:0", "-of", "json", "-show_entries", fields, str(path)]
    try:
        found = json.loads(subprocess.run(command, check=True, capture_output=True, timeout=TIMEOUT_SECONDS).stdout)
    except (subprocess.SubprocessError, ValueError) as error:
        raise MediaError(f"can't read {path.name}") from error
    if not found.get("streams"):
        raise MediaError(f"{path.name} has no audio")
    return {"stream": found["streams"][0], "format": found.get("format", {})}


def whole(value: str | None) -> int:
    return int(value) if value and value.isdigit() else 0


def probed_source(path: Path, _: Opened, size: int) -> Source:
    found = ffprobe(path)
    stream, duration = found["stream"], found["format"].get("duration")
    rate, depth, channels = (whole(stream.get(name)) for name in ("sample_rate", "bits_per_raw_sample", "channels"))
    return Source(path, "other", rate, depth, channels, float(duration or 0), size, stream.get("codec_name", ""))


READERS: dict[type, Callable[[Path, Opened, int], Source]] = {
    MP3: mp3_source,
    WAVE: wav_source,
    AIFF: aiff_source,
    FLAC: flac_source,
    MP4: mp4_source,
}


def opened(path: Path) -> Opened:
    try:
        return mutagen.File(path)
    except mutagen.MutagenError:
        return None


def source(path: Path) -> Source:
    audio, size = opened(path), path.stat().st_size
    try:
        return READERS.get(type(audio), probed_source)(path, audio, size)
    except timeline.Mp3Error:
        return probed_source(path, audio, size)


def reason(source: Source) -> str:
    pcm = source.kind in PCM_KINDS
    checks = (
        (source.kind in KIND_NAMES, KIND_NAMES.get(source.kind, "")),
        (bool(source.quirk), source.quirk),
        (pcm and source.sample_rate not in COPY_RATES, f"{source.sample_rate / 1000:g} kHz"),
        (pcm and source.depth not in COPY_DEPTHS, f"{source.depth}-bit"),
        (source.channels > 2, f"{source.channels} channels"),
    )
    return next((text for failed, text in checks if failed), "")


def target_rate(rate: int) -> int:
    return FAMILY_48K if rate > 0 and rate % FAMILY_48K == 0 else OTHER_RATE


def plan(source: Source, target: Target) -> Plan:
    why = reason(source)
    if not why:
        return Plan(source, "", FORMATS[source.kind], source.sample_rate, source.channels)
    return Plan(source, why, target, target_rate(source.sample_rate), min(source.channels, 2))


@cache
def has_soxr() -> bool:
    silence = ["ffmpeg", "-nostdin", "-v", "quiet", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "0.01"]
    command = [*silence, "-af", "aresample=44100:resampler=soxr", "-f", "null", "-"]
    return subprocess.run(command, capture_output=True, timeout=TIMEOUT_SECONDS).returncode == 0


def resampler(chain: str) -> list[str]:
    return ["-af", chain + SOXR if has_soxr() else chain]


def exact(plan: Plan) -> bool:
    unchanged = plan.sample_rate == plan.source.sample_rate and plan.channels == plan.source.channels
    return unchanged and 0 < plan.source.depth <= TARGET_DEPTH


def aiff_filter(plan: Plan) -> list[str]:
    return [] if exact(plan) else resampler(f"aresample={plan.sample_rate}:osf=s16:dither_method=triangular")


def mp3_filter(plan: Plan) -> list[str]:
    return [] if plan.sample_rate == plan.source.sample_rate else resampler(f"aresample={plan.sample_rate}")


ENCODERS: dict[Format, tuple[Callable[[Plan], list[str]], list[str]]] = {
    "aiff": (aiff_filter, ["-c:a", "pcm_s16be", "-f", "aiff"]),
    "mp3": (mp3_filter, ["-c:a", "libmp3lame", "-b:a", f"{MP3_KBPS}k", "-f", "mp3"]),
}


def command(plan: Plan, output: Path) -> list[str]:
    audio_filter, codec = ENCODERS[plan.format]
    inputs = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(plan.source.path), "-map", "0:a:0", "-map_metadata", "-1"]
    return [*inputs, *audio_filter(plan), "-ac", str(plan.channels), *codec, str(output)]


def failure(error: subprocess.SubprocessError) -> str:
    lines = (getattr(error, "stderr", None) or b"").decode(errors="replace").strip().splitlines()
    return lines[-1] if lines else type(error).__name__


def flush(path: Path) -> None:
    handle = os.open(path, os.O_RDONLY)
    try:
        os.fsync(handle)
    finally:
        os.close(handle)


def transcode(plan: Plan, destination: Path) -> None:
    handle, staged = tempfile.mkstemp(dir=destination.parent, prefix=TEMP_PREFIX, suffix=destination.suffix)
    os.close(handle)
    try:
        subprocess.run(command(plan, Path(staged)), check=True, capture_output=True, timeout=TIMEOUT_SECONDS + plan.source.duration)
        flush(Path(staged))
        os.replace(staged, destination)
    except subprocess.SubprocessError as error:
        raise MediaError(f"couldn't transcode {plan.source.path.name}: {failure(error)}") from error
    finally:
        Path(staged).unlink(missing_ok=True)


def mp3_probe(found: Source, header: Mp3Header) -> Probe:
    bitrate = 0 if header.vbr else header.bitrate
    rate, frames = header.sample_rate, header.counted_frames
    return Probe(FILE_TYPES["mp3"], rate, MP3_DEPTH, bitrate, header.duration, found.size, frames, header.channels, header)


def pcm_probe(found: Source) -> Probe:
    rate, depth, channels = found.sample_rate, found.depth, found.channels
    file_type = FILE_TYPES[FORMATS[found.kind]]
    return Probe(file_type, rate, depth, rate * depth * channels // 1000, found.duration, found.size, 0, channels, None)


def probed(found: Source) -> Probe:
    if found.kind not in FORMATS:
        raise MediaError(f"the deck can't play {found.path.name} ({KIND_NAMES[found.kind]})")
    return mp3_probe(found, found.header) if found.header else pcm_probe(found)


def probe(path: Path) -> Probe:
    return probed(source(path))


SIZES: dict[Format, Callable[[Plan], int]] = {
    "aiff": lambda plan: AIFF_HEADER_BYTES + round(plan.source.duration * plan.sample_rate) * plan.channels * TARGET_DEPTH // 8,
    "mp3": lambda plan: MP3_EXTRA_BYTES + round(plan.source.duration * MP3_KBPS * 1000 / 8),
}


def delivered_size(plan: Plan) -> int:
    return plan.source.size if plan.copy else SIZES[plan.format](plan)


def estimate(sources: Iterable[Source], target: Target) -> Estimate:
    plans = [plan(source, target) for source in sources]
    copies = sum(plan.copy for plan in plans)
    reasons = Counter(plan.reason for plan in plans if not plan.copy)
    return Estimate(sum(delivered_size(plan) for plan in plans), copies, len(plans) - copies, dict(reasons))
