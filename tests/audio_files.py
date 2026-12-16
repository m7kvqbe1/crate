import json
import struct
import subprocess
import wave
from collections.abc import Callable
from pathlib import Path

import numpy as np

SECONDS = 3.0
TONES = (440, 660, 550, 770, 880, 990)
INFO_OFFSET = 4 + 32
CBR_320_FRAME = 144 * 320_000 // 44100

Recipe = Callable[[Path], Path]


def tones(channels: int, rate: int) -> str:
    voices = "|".join(f"0.2*sin(2*PI*{tone}*t)" for tone in TONES[:channels])
    return f"aevalsrc=exprs='{voices}':s={rate}:d={SECONDS}"


def ffmpeg(*args: str, rate: int = 44100, channels: int = 2) -> Recipe:
    def make(path: Path) -> Path:
        command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", tones(channels, rate), *args, str(path)]
        subprocess.run(command, check=True)
        return path

    return make


def tone_signal(rate: int, channels: int) -> np.ndarray:
    t = np.arange(int(rate * SECONDS)) / rate
    return np.stack([0.2 * np.sin(2 * np.pi * tone * t) for tone in TONES[:channels]], axis=1)


def plain_wav(rate: int, depth: int, channels: int = 2) -> Recipe:
    def make(path: Path) -> Path:
        samples = np.round(tone_signal(rate, channels) * (2 ** (depth - 1) - 1)).astype("<i4")
        with wave.open(str(path), "wb") as out:
            out.setnchannels(channels)
            out.setsampwidth(depth // 8)
            out.setframerate(rate)
            out.writeframes(samples.view(np.uint8).reshape(-1, 4)[:, : depth // 8].tobytes())
        return path

    return make


def chunk(name: bytes, payload: bytes) -> bytes:
    return name + struct.pack("<I", len(payload)) + payload


def float_wav(rate: int, channels: int = 2) -> Recipe:
    def make(path: Path) -> Path:
        data = tone_signal(rate, channels).astype("<f4").tobytes()
        frame = channels * 4
        fmt = struct.pack("<HHIIHHH", 3, channels, rate, rate * frame, frame, 32, 0)
        body = chunk(b"fmt ", fmt) + chunk(b"fact", struct.pack("<I", len(data) // frame)) + chunk(b"data", data)
        path.write_bytes(chunk(b"RIFF", b"WAVE" + body))
        return path

    return make


def burst_signal(rate: int) -> np.ndarray:
    rng = np.random.default_rng(3)
    starts = (np.cumsum(rng.uniform(0.15, 0.4, size=8)) * rate).astype(int)
    index = (starts[:, None] + np.arange(rate // 200)).ravel()
    signal = np.zeros(int(rate * SECONDS), dtype=np.float32)
    signal[index] = rng.uniform(-0.5, 0.5, size=index.size)
    return signal


def bursts(rate: int, *args: str) -> Recipe:
    def make(path: Path) -> Path:
        signal = burst_signal(rate)
        command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", str(rate), "-ac", "2", "-i", "-", *args, str(path)]
        subprocess.run(command, input=np.stack([signal, signal], axis=1).tobytes(), check=True)
        return path

    return make


def decode(path: Path, rate: int) -> np.ndarray:
    command = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(command, check=True, capture_output=True).stdout, dtype=np.float32)


def lame_style(base: Recipe) -> Recipe:
    def make(path: Path) -> Path:
        data = bytearray(base(path).read_bytes())
        start = data.index(b"Info") - INFO_OFFSET
        following = start + CBR_320_FRAME + (data[start + 2] >> 1 & 1)
        data[start + 3] = data[following + 3]
        encoder = data.index(b"Lavc", start)
        data[encoder : encoder + 9] = b"LAME3.100"
        path.write_bytes(bytes(data))
        return path

    return make


CBR = ("-c:a", "libmp3lame", "-b:a", "320k")
RECIPES: dict[str, Recipe] = {
    "cbr_lavc.mp3": ffmpeg(*CBR),
    "cbr_lavc_48k.mp3": ffmpeg(*CBR, rate=48000),
    "cbr_lavc_32k.mp3": ffmpeg(*CBR, rate=32000),
    "cbr_lame.mp3": lame_style(ffmpeg(*CBR)),
    "vbr.mp3": ffmpeg("-c:a", "libmp3lame", "-q:a", "4"),
    "abr.mp3": ffmpeg("-c:a", "libmp3lame", "-abr", "1", "-b:a", "192k"),
    "noxing.mp3": ffmpeg(*CBR, "-write_xing", "0"),
    "mono.mp3": ffmpeg(*CBR, channels=1),
    "mpeg2.mp3": ffmpeg("-c:a", "libmp3lame", "-b:a", "64k", rate=22050),
    "flac96_24.flac": ffmpeg("-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24", rate=96000),
    "flac44_16.flac": ffmpeg("-c:a", "flac", "-sample_fmt", "s16"),
    "flac_mono.flac": ffmpeg("-c:a", "flac", "-sample_fmt", "s16", channels=1),
    "alac.m4a": ffmpeg("-c:a", "alac", "-sample_fmt", "s16p"),
    "aac.m4a": ffmpeg("-c:a", "aac", "-b:a", "192k"),
    "aac96.m4a": ffmpeg("-c:a", "aac", "-b:a", "192k", rate=96000),
    "wav16_44.wav": plain_wav(44100, 16),
    "wav24_48.wav": plain_wav(48000, 24),
    "wav_mono.wav": plain_wav(44100, 16, channels=1),
    "wav96.wav": plain_wav(96000, 24),
    "wav24_ext.wav": ffmpeg("-c:a", "pcm_s24le", rate=48000),
    "wav_float.wav": float_wav(44100),
    "wav8.wav": ffmpeg("-c:a", "pcm_u8"),
    "aiff16_44.aiff": ffmpeg("-c:a", "pcm_s16be", "-f", "aiff"),
    "aiff24_48.aiff": ffmpeg("-c:a", "pcm_s24be", "-f", "aiff", rate=48000),
    "aiff_mono.aiff": ffmpeg("-c:a", "pcm_s16be", "-f", "aiff", channels=1),
    "aiff88.aiff": ffmpeg("-c:a", "pcm_s24be", "-f", "aiff", rate=88200),
    "aiff32.aiff": ffmpeg("-c:a", "pcm_s32be", "-f", "aiff"),
    "aifc.aiff": ffmpeg("-c:a", "pcm_s16le", "-f", "aiff"),
    "aiff_six.aiff": ffmpeg("-c:a", "pcm_s16be", "-f", "aiff", rate=48000, channels=6),
    "bursts96.flac": bursts(96000, "-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"),
    "bursts44.flac": bursts(44100, "-c:a", "flac", "-sample_fmt", "s16"),
    "bursts_vbr.mp3": bursts(44100, "-c:a", "libmp3lame", "-q:a", "2"),
}


def build(folder: Path) -> dict[str, Path]:
    return {name: recipe(folder / name) for name, recipe in RECIPES.items()}


def ffprobe(path: Path, entries: str) -> dict[str, str]:
    command = ["ffprobe", "-v", "error", "-select_streams", "a:0", "-count_packets", "-show_entries", entries, "-of", "json", str(path)]
    return json.loads(subprocess.run(command, check=True, capture_output=True).stdout)["streams"][0]


def pcm(path: Path) -> bytes:
    command = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "s16le", "-"]
    return subprocess.run(command, check=True, capture_output=True).stdout
