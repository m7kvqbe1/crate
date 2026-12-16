import mmap
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

Family = Literal["lame", "lavc", "other", "none"]
Data = bytes | mmap.mmap

DECODER_DELAY = 529
TRIMMED_FAMILIES: frozenset[Family] = frozenset({"lame", "lavc"})
ENCODER_FAMILIES: dict[bytes, Family] = {b"LAME": "lame", b"Lavc": "lavc", b"Lavf": "lavc"}
PVBR_ENTRIES = 400
PVBR_FRAME_SAMPLES = 1152

MPEG1, MPEG2, MPEG25 = 3, 2, 0
MONO = 3
SAMPLE_RATES = {MPEG1: (44100, 48000, 32000), MPEG2: (22050, 24000, 16000), MPEG25: (11025, 12000, 8000)}
LOW_BITRATES = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
BITRATES = {MPEG1: (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320), MPEG2: LOW_BITRATES, MPEG25: LOW_BITRATES}
FRAME_SAMPLES = {MPEG1: 1152, MPEG2: 576, MPEG25: 576}
SIDE_INFO = {(MPEG1, False): 32, (MPEG1, True): 17, (MPEG2, False): 17, (MPEG2, True): 9, (MPEG25, False): 17, (MPEG25, True): 9}
STREAM_BITS = 0xFFFE0C00
MODE_EXTENSION = 0x30
XING_NAMES = (b"Xing", b"Info")
XING_FIELDS = {1: 4, 2: 4, 4: 100, 8: 4}
VBR_TAGS = frozenset({"Xing", "VBRI"})
VBRI_OFFSET = 36
END_TAGS = (b"TAG", b"APETAGEX", b"LYRICSBEGIN", b"ID3")
SCAN_BYTES = 1 << 20


class Mp3Error(ValueError):
    pass


@dataclass(frozen=True)
class Frame:
    version: int
    bitrate: int
    sample_rate: int
    size: int
    mode_byte: int

    @property
    def channel_mode(self) -> int:
        return self.mode_byte >> 6

    @property
    def mono(self) -> bool:
        return self.channel_mode == MONO

    @property
    def samples(self) -> int:
        return FRAME_SAMPLES[self.version]


@dataclass(frozen=True)
class Tag:
    name: str
    frames: int | None
    encoder: bytes
    delay: int
    padding: int


@dataclass(frozen=True)
class Mp3Header:
    tag: str
    encoder: str
    family: Family
    delay: int
    padding: int
    frames: int
    declared_frames: int | None
    counted: bool
    played: bool
    vbr: bool
    bitrate: int
    sample_rate: int
    channels: int
    samples_per_frame: int
    trailing: int

    @property
    def counted_frames(self) -> int:
        return self.frames + self.counted

    @property
    def duration(self) -> float:
        return self.counted_frames * self.samples_per_frame / self.sample_rate


@dataclass(frozen=True)
class Offset:
    samples: int
    milliseconds: float


@lru_cache(maxsize=4096)
def decode(word: int) -> Frame | None:
    version, layer = word >> 19 & 3, word >> 17 & 3
    bitrate_index, rate_index = word >> 12 & 15, word >> 10 & 3
    if word >> 21 != 0x7FF or version not in FRAME_SAMPLES or layer != 1 or not 0 < bitrate_index < 15 or rate_index == 3:
        return None
    bitrate, rate = BITRATES[version][bitrate_index], SAMPLE_RATES[version][rate_index]
    size = FRAME_SAMPLES[version] // 8 * bitrate * 1000 // rate + (word >> 9 & 1)
    return Frame(version, bitrate, rate, size, word & 0xFF)


def word_at(data: Data, position: int) -> int:
    raw = data[position : position + 4]
    return int.from_bytes(raw, "big") if len(raw) == 4 else 0


def frame_at(data: Data, position: int) -> Frame | None:
    return decode(word_at(data, position))


def syncsafe(raw: bytes) -> int:
    return raw[0] << 21 | raw[1] << 14 | raw[2] << 7 | raw[3]


def tag_size(data: Data, position: int) -> int:
    footer = 10 if data[position + 5] & 0x10 else 0
    return 10 + syncsafe(data[position + 6 : position + 10]) + footer


def tags_end(data: Data) -> int:
    position = 0
    while data[position : position + 3] == b"ID3" and len(data) >= position + 10:
        position += tag_size(data, position)
    return position


def confirmed(data: Data, position: int) -> bool:
    frame = frame_at(data, position)
    following = word_at(data, position + frame.size) if frame else 0
    return frame is not None and decode(following) is not None and following & STREAM_BITS == word_at(data, position) & STREAM_BITS


def syncs(data: Data, start: int, end: int) -> Iterator[int]:
    position = data.find(b"\xff", start, end)
    while position >= 0:
        yield position
        position = data.find(b"\xff", position + 1, end)


def first_frame(data: Data) -> int:
    start = tags_end(data)
    found = next((position for position in syncs(data, start, start + SCAN_BYTES) if confirmed(data, position)), None)
    if found is None:
        raise Mp3Error("no MPEG Layer III frames")
    return found


def walk(data: Data, start: int) -> Iterator[int]:
    stream, position = word_at(data, start) & STREAM_BITS, start
    while (word := word_at(data, position)) & STREAM_BITS == stream and (frame := decode(word)) and position + frame.size <= len(data):
        yield word
        position += frame.size


def number(data: Data, position: int) -> int:
    return int.from_bytes(data[position : position + 4], "big")


def delays(encoder: bytes, raw: bytes) -> tuple[int, int]:
    if encoder[:4] not in ENCODER_FAMILIES or len(raw) < 3:
        return 0, 0
    return raw[0] << 4 | raw[1] >> 4, (raw[1] & 0x0F) << 8 | raw[2]


def xing(data: Data, position: int, frame: Frame) -> Tag | None:
    start = position + 4 + SIDE_INFO[frame.version, frame.mono]
    name = bytes(data[start : start + 4])
    if name not in XING_NAMES:
        return None
    flags = number(data, start + 4)
    lame = start + 8 + sum(size for bit, size in XING_FIELDS.items() if flags & bit)
    encoder = bytes(data[lame : lame + 9])
    delay, padding = delays(encoder, bytes(data[lame + 21 : lame + 24]))
    return Tag(name.decode(), number(data, start + 8) if flags & 1 else None, encoder, delay, padding)


def vbri(data: Data, position: int) -> Tag | None:
    start = position + VBRI_OFFSET
    if data[start : start + 4] != b"VBRI":
        return None
    return Tag("VBRI", number(data, start + 14), b"", 0, 0)


def printable(encoder: bytes) -> str:
    text = encoder.split(b"\0")[0].decode("latin-1")
    return text if text.isprintable() else ""


def encoder_family(tag: Tag | None) -> Family:
    return ENCODER_FAMILIES.get(tag.encoder[:4], "other") if tag else "none"


def same_flags(header: Frame, following: Frame) -> bool:
    return header.mode_byte & ~MODE_EXTENSION == following.mode_byte & ~MODE_EXTENSION


def trailing(data: Data, end: int) -> int:
    rest = data[end : end + 16]
    return 0 if not rest or rest.startswith(END_TAGS) else len(data) - end


def bitrates(audio: Counter[int]) -> Counter[int]:
    return sum((Counter({decode(word).bitrate: count}) for word, count in audio.items()), Counter())


def summarise(tag: Tag | None, words: list[int], left: int) -> Mp3Header:
    audio = Counter(words[1:] if tag else words)
    if not audio:
        raise Mp3Error("no audio frames after the header frame")
    header, following = decode(words[0]), decode(words[1] if tag else words[0])
    rates, total = bitrates(audio), len(words) - bool(tag)
    return Mp3Header(
        tag=tag.name if tag else "",
        encoder=printable(tag.encoder) if tag else "",
        family=encoder_family(tag),
        delay=tag.delay if tag else 0,
        padding=tag.padding if tag else 0,
        frames=total,
        declared_frames=tag.frames if tag else None,
        counted=tag is not None and same_flags(header, following),
        played=tag is not None and header.channel_mode == following.channel_mode,
        vbr=(tag is not None and tag.name in VBR_TAGS) or len(rates) > 1,
        bitrate=round(sum(rate * count for rate, count in rates.items()) / total),
        sample_rate=following.sample_rate,
        channels=1 if following.mono else 2,
        samples_per_frame=following.samples,
        trailing=left,
    )


def read(data: Data) -> Mp3Header:
    start = first_frame(data)
    words = list(walk(data, start))
    end = start + sum(decode(word).size * count for word, count in Counter(words).items())
    return summarise(xing(data, start, decode(words[0])) or vbri(data, start), words, trailing(data, end))


def parse(path: Path) -> Mp3Header:
    with path.open("rb") as file:
        if not path.stat().st_size:
            raise Mp3Error("empty file")
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
            return read(data)


def trimmed(header: Mp3Header) -> int:
    return DECODER_DELAY + header.delay if header.family in TRIMMED_FAMILIES else 0


def silence(header: Mp3Header) -> int:
    return header.samples_per_frame if header.played else 0


def offset(header: Mp3Header) -> Offset:
    samples = trimmed(header) + silence(header)
    return Offset(samples, samples * 1000 / header.sample_rate)


def length(header: Mp3Header) -> int:
    return (header.frames + header.played) * header.samples_per_frame


def pvbr(frames: int) -> bytes:
    return bytes(4 * PVBR_ENTRIES) + (frames * PVBR_FRAME_SAMPLES).to_bytes(4, "big")
