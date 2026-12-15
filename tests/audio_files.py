import json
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


def plain_wav(rate: int, depth: int, channels: int = 2) -> Recipe:
    def make(path: Path) -> Path:
        t = np.arange(int(rate * SECONDS)) / rate
        signal = np.stack([0.2 * np.sin(2 * np.pi * tone * t) for tone in TONES[:channels]], axis=1)
        samples = np.round(signal * (2 ** (depth - 1) - 1)).astype("<i4")
        with wave.open(str(path), "wb") as out:
            out.setnchannels(channels)
            out.setsampwidth(depth // 8)
            out.setframerate(rate)
            out.writeframes(samples.view(np.uint8).reshape(-1, 4)[:, : depth // 8].tobytes())
        return path

    return make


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
    "cbr_lame.mp3": lame_style(ffmpeg(*CBR)),
    "vbr.mp3": ffmpeg("-c:a", "libmp3lame", "-q:a", "4"),
    "abr.mp3": ffmpeg("-c:a", "libmp3lame", "-abr", "1", "-b:a", "192k"),
    "noxing.mp3": ffmpeg(*CBR, "-write_xing", "0"),
    "mono.mp3": ffmpeg(*CBR, channels=1),
    "mpeg2.mp3": ffmpeg("-c:a", "libmp3lame", "-b:a", "64k", rate=22050),
    "flac44_16.flac": ffmpeg("-c:a", "flac", "-sample_fmt", "s16"),
    "wav16_44.wav": plain_wav(44100, 16),
    "aiff16_44.aiff": ffmpeg("-c:a", "pcm_s16be", "-f", "aiff"),
}


def build(folder: Path) -> dict[str, Path]:
    return {name: recipe(folder / name) for name, recipe in RECIPES.items()}


def ffprobe(path: Path, entries: str) -> dict[str, str]:
    command = ["ffprobe", "-v", "error", "-select_streams", "a:0", "-count_packets", "-show_entries", entries, "-of", "json", str(path)]
    return json.loads(subprocess.run(command, check=True, capture_output=True).stdout)["streams"][0]
