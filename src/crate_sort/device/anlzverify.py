import struct
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from functools import partial

HEADER = 28
HEADER_TAIL = (1, 0x10000, 0x10000, 0)
DAT_ORDER = ("PPTH", "PVBR", "PQTZ", "PWAV", "PWV2", "PCOB", "PCOB")
EXT_ORDER = ("PPTH", "PWV3", "PCOB", "PCOB", "PCO2", "PCO2")
HEADS = {"PPTH": 16, "PVBR": 16, "PQTZ": 24, "PWAV": 20, "PWV2": 20, "PWV3": 24, "PCOB": 24, "PCO2": 20}
VBR_TAG = 1620
VBR_ENTRIES = 400
GRID_MARK = 0x00080000
PREVIEW_MARK = 0x00010000
DETAIL_MARK = 0x00960000
PREVIEW_COLUMNS = {"PWAV": 400, "PWV2": 100}
PREVIEW_HEIGHTS = {"PWAV": range(2, 26), "PWV2": range(1, 16)}
PREVIEW_WHITENESS = {"PWAV": range(6), "PWV2": range(1)}
CUE_KINDS = (1, 0)
NO_MEMORY_CUES = 0xFFFFFFFF


class AnlzError(ValueError):
    pass


@dataclass(frozen=True)
class Section:
    kind: str
    head: bytes
    body: bytes


@dataclass(frozen=True)
class Vbr:
    entries: tuple[int, ...]
    trailer: int


@dataclass(frozen=True)
class Anlz:
    sections: tuple[Section, ...]

    def find(self, kind: str) -> list[Section]:
        return [found for found in self.sections if found.kind == kind]

    def first(self, kind: str) -> Section | None:
        return next(iter(self.find(kind)), None)


def words(data: bytes, count: int, at: int = 0) -> tuple[int, ...]:
    return struct.unpack_from(f">{count}I", data, at)


def read_sections(data: bytes) -> Iterator[Section]:
    at = HEADER
    while at < len(data):
        if at + 12 > len(data):
            raise AnlzError(f"section header at {at} runs past the end")
        kind = data[at : at + 4].decode("latin-1")
        head_size, size = words(data, 2, at + 4)
        if not 12 <= head_size <= size or at + size > len(data):
            raise AnlzError(f"{kind} at {at} has lengths {head_size}/{size}")
        yield Section(kind, data[at + 12 : at + head_size], data[at + head_size : at + size])
        at += size


def parse(data: bytes) -> Anlz:
    if len(data) < HEADER or data[:4] != b"PMAI":
        raise AnlzError("not a PMAI file")
    if words(data, 1, 4)[0] != HEADER or words(data, 1, 8)[0] != len(data):
        raise AnlzError(f"header says {words(data, 2, 4)} for a {len(data)}-byte file")
    return Anlz(tuple(read_sections(data)))


def path(found: Anlz) -> str:
    section = found.first("PPTH")
    return section.body.decode("utf-16-be").removesuffix("\0") if section else ""


def vbr(found: Anlz) -> Vbr | None:
    section = found.first("PVBR")
    if section is None or len(section.body) < 4 * (VBR_ENTRIES + 1):
        return None
    values = words(section.body, VBR_ENTRIES + 1)
    return Vbr(values[:VBR_ENTRIES], values[VBR_ENTRIES])


def beats(found: Anlz) -> list[tuple[int, int, int]]:
    section = found.first("PQTZ")
    return list(struct.iter_unpack(">HHI", section.body)) if section else []


def columns(found: Anlz, kind: str) -> bytes:
    section = found.first(kind)
    return section.body if section else b""


def heights(values: bytes) -> list[int]:
    return [value & 0x1F for value in values]


def whiteness(values: bytes) -> list[int]:
    return [value >> 5 for value in values]


def order_problems(found: Anlz, expected: Sequence[str], strict: bool) -> list[str]:
    kinds = tuple(section.kind for section in found.sections)
    leading = kinds[: len(expected)] if not strict else kinds
    return [] if leading == tuple(expected) else [f"sections are {list(kinds)}, expected {list(expected)}"]


def head_problems(found: Anlz) -> Iterator[str]:
    for section in found.sections:
        expected = HEADS.get(section.kind)
        if expected is not None and len(section.head) + 12 != expected:
            yield f"{section.kind} has a {len(section.head) + 12}-byte header, expected {expected}"


def path_problems(section: Section, file_path: str | None) -> Iterator[str]:
    (length,) = words(section.head, 1)
    if length != len(section.body) or not section.body.endswith(b"\0\0") or len(section.body) % 2:
        yield f"PPTH says {length} bytes for a {len(section.body)}-byte path"
        return
    found = section.body.decode("utf-16-be", errors="replace")[:-1]
    if file_path is not None and found != file_path:
        yield f"PPTH is {found!r}, expected {file_path!r}"


def vbr_problems(section: Section) -> Iterator[str]:
    if len(section.body) + len(section.head) + 12 != VBR_TAG or words(section.head, 1) != (0,):
        yield f"PVBR is {len(section.body) + len(section.head) + 12} bytes"


def grid_problems(section: Section) -> Iterator[str]:
    zero, mark, count = words(section.head, 3)
    if (zero, mark) != (0, GRID_MARK) or len(section.body) != 8 * count:
        yield f"PQTZ header {(zero, mark, count)} for {len(section.body)} bytes of beats"
        return
    found = list(struct.iter_unpack(">HHI", section.body))
    if any(not 1 <= number <= 4 for number, _, _ in found):
        yield "PQTZ beat numbers fall outside 1-4"
    if any(following != number % 4 + 1 for (number, _, _), (following, _, _) in zip(found, found[1:])):
        yield "PQTZ beat numbers do not count 1-4 in turn"
    if any(tempo == 0 for _, tempo, _ in found):
        yield "PQTZ has a beat with no tempo"
    if any(later <= earlier for (_, _, earlier), (_, _, later) in zip(found, found[1:])):
        yield "PQTZ beat times do not rise"


def preview_problems(section: Section) -> Iterator[str]:
    size, mark = words(section.head, 2)
    if (size, mark) != (PREVIEW_COLUMNS[section.kind], PREVIEW_MARK) or len(section.body) != size:
        yield f"{section.kind} header {(size, mark)} for {len(section.body)} columns"
        return
    allowed_heights, allowed_whiteness = PREVIEW_HEIGHTS[section.kind], PREVIEW_WHITENESS[section.kind]
    if not set(heights(section.body)) <= set(allowed_heights):
        found = heights(section.body)
        yield f"{section.kind} heights {min(found)}-{max(found)} fall outside {allowed_heights.start}-{allowed_heights.stop - 1}"
    if not set(whiteness(section.body)) <= set(allowed_whiteness):
        yield f"{section.kind} whiteness reaches {max(whiteness(section.body))}"


def detail_problems(section: Section) -> Iterator[str]:
    entry, count, mark = words(section.head, 3)
    if (entry, mark) != (1, DETAIL_MARK) or len(section.body) != count:
        yield f"PWV3 header {(entry, count, mark)} for {len(section.body)} columns"
    if not section.body:
        yield "PWV3 has no columns"


def cue_problems(section: Section) -> Iterator[str]:
    kind, _, count, memory = struct.unpack(">IHHI", section.head)
    if kind not in CUE_KINDS or (count == 0 and (memory != NO_MEMORY_CUES or section.body)):
        yield f"PCOB header {(kind, count, memory)} with {len(section.body)} bytes of cues"


def extended_cue_problems(section: Section) -> Iterator[str]:
    kind, count, _ = struct.unpack(">IHH", section.head)
    if kind not in CUE_KINDS or (count == 0 and section.body):
        yield f"PCO2 header {(kind, count)} with {len(section.body)} bytes of cues"


def cue_order_problems(found: Anlz, kind: str) -> list[str]:
    kinds = tuple(words(section.head, 1)[0] for section in found.find(kind))
    return [] if kinds in ((), CUE_KINDS) else [f"{kind} lists come as types {kinds}, expected hot then memory"]


CHECKS: dict[str, Callable[[Section], Iterator[str]]] = {
    "PVBR": vbr_problems,
    "PQTZ": grid_problems,
    "PWAV": preview_problems,
    "PWV2": preview_problems,
    "PWV3": detail_problems,
    "PCOB": cue_problems,
    "PCO2": extended_cue_problems,
}


def checks(file_path: str | None) -> dict[str, Callable[[Section], Iterator[str]]]:
    return {**CHECKS, "PPTH": partial(path_problems, file_path=file_path)}


def section_problems(found: Anlz, file_path: str | None) -> list[str]:
    known = checks(file_path)
    sized = [section for section in found.sections if HEADS.get(section.kind) == len(section.head) + 12]
    return [
        *head_problems(found),
        *(problem for section in sized for problem in known[section.kind](section)),
        *cue_order_problems(found, "PCOB"),
        *cue_order_problems(found, "PCO2"),
    ]


def file_problems(name: str, data: bytes, expected: Sequence[str], file_path: str | None, strict: bool) -> list[str]:
    try:
        found = parse(data)
    except (AnlzError, struct.error, UnicodeDecodeError) as error:
        return [f"{name}: {error}"]
    if words(data, 4, 12) != HEADER_TAIL:
        return [f"{name}: header words are {words(data, 4, 12)}"]
    return [f"{name}: {problem}" for problem in [*order_problems(found, expected, strict), *section_problems(found, file_path)]]


def problems(dat: bytes, ext: bytes, file_path: str | None = None, strict: bool = True) -> list[str]:
    found = [*file_problems("DAT", dat, DAT_ORDER, file_path, strict), *file_problems("EXT", ext, EXT_ORDER, file_path, strict)]
    if not found and path(parse(dat)) != path(parse(ext)):
        found.append("DAT and EXT name different files")
    return found
