import os
import struct
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest

from crate.device import reuse
from crate.device.reuse import Held, Offer
from crate.device.verify import TrackRow
from crate.rekordbox import Sent

EMPTY = b"PMAI" + struct.pack(">II", 0x1C, 0x1C) + bytes(16)
WAVES = b"PWAV" + struct.pack(">II", 12, 16) + b"wave"
ROW = TrackRow(1, "Song", "/Contents/A/B/Song.mp3", "/PIONEER/USBANLZ/P001/00000001/ANLZ0000.DAT", 0, 0, 0, 0, 0, 1, 100, 0)


def analysis(path: str, *rest: bytes) -> bytes:
    return reuse.renamed(EMPTY + b"".join(rest), path)


def test_renames_the_analysed_file_and_keeps_the_rest() -> None:
    data = analysis("/Contents/A/B/Song.mp3", WAVES)
    moved = reuse.renamed(data, "/Users/me/Music/Söng.mp3")
    assert reuse.path_in(moved) == "/Users/me/Music/Söng.mp3"
    assert reuse.sections(moved)[1] == WAVES
    assert struct.unpack_from(">I", moved, 8)[0] == len(moved)
    assert reuse.path_in(reuse.renamed(EMPTY + WAVES, "/x.mp3")) == "/x.mp3"


@pytest.mark.parametrize("data", [b"", b"RIFF" + bytes(24), EMPTY + b"PWAV" + struct.pack(">II", 12, 99)])
def test_refuses_what_is_not_an_analysis_file(data: bytes) -> None:
    with pytest.raises(ValueError):
        reuse.sections(data)


def track(total: str | None = "300", bpm: str | None = "124.00") -> ET.Element:
    element = ET.Element("TRACK", {"Location": "file://localhost/m/Song.mp3", **({"TotalTime": total} if total else {})})
    if bpm:
        ET.SubElement(element, "TEMPO", Inizio="0.120", Bpm=bpm, Metro="4/4", Battito="1")
    return element


@pytest.mark.parametrize(
    ("changed", "target", "version", "same"),
    [
        (track(), "aiff", "baken 4.20.0", True),
        (track(bpm="125.00"), "aiff", "baken 4.20.0", False),
        (track(bpm=None), "aiff", "baken 4.20.0", False),
        (track(total="301"), "aiff", "baken 4.20.0", False),
        (track(), "mp3", "baken 4.20.0", False),
        (track(), "aiff", "baken 4.21.0", False),
    ],
    ids=["unchanged", "new tempo", "grid gone", "new length", "other format", "other baken version"],
)
def test_fingerprints_the_source_and_the_xml_timing(tmp_path: Path, changed: ET.Element, target: str, version: str, same: bool) -> None:
    source = tmp_path / "Song.mp3"
    source.write_bytes(b"x")
    before = reuse.fingerprint(str(source), track(), "aiff", "baken 4.20.0")
    assert (before == reuse.fingerprint(str(source), changed, target, version)) == same


def test_fingerprint_follows_the_source_file(tmp_path: Path) -> None:
    source = tmp_path / "Song.mp3"
    source.write_bytes(b"x")
    before = reuse.fingerprint(str(source), track(), "aiff", "baken 4.20.0")
    os.utime(source, (source.stat().st_atime, source.stat().st_mtime + 60))
    assert reuse.fingerprint(str(source), track(), "aiff", "baken 4.20.0") not in (before, None)
    source.unlink()
    assert reuse.fingerprint(str(source), track(), "aiff", "baken 4.20.0") is None


FILES = {"/m/Song.mp3": Sent("/m/Song.mp3", 100), "/m/Other.mp3": Sent("/m/Other.mp3", 50)}
HELD = {"/m/Song.mp3": Held(ROW.file_path, "p1")}


@pytest.mark.parametrize(
    ("files", "held", "rows", "marks", "offered"),
    [
        (FILES, HELD, [ROW], {"/m/Song.mp3": "p1"}, True),
        (FILES, HELD, [ROW], {"/m/Song.mp3": "p2"}, False),
        (FILES, HELD, [ROW], {}, False),
        (FILES, {}, [ROW], {"/m/Song.mp3": "p1"}, False),
        (FILES, HELD, [], {"/m/Song.mp3": "p1"}, False),
        (FILES, HELD, [replace(ROW, size=99)], {"/m/Song.mp3": "p1"}, False),
        (FILES, HELD, [replace(ROW, analyze_path="")], {"/m/Song.mp3": "p1"}, False),
        ({**FILES, "/n/Song.mp3": Sent("/n/Song.mp3", 70)}, HELD, [ROW], {"/m/Song.mp3": "p1"}, False),
    ],
    ids=["unchanged", "changed", "unreadable source", "never recorded", "gone from stick", "other size", "no analysis", "shared name"],
)
def test_offers_only_unchanged_analysis_under_a_unique_name(
    files: dict[str, Sent], held: dict[str, Held], rows: list[TrackRow], marks: dict[str, str], offered: bool
) -> None:
    found = reuse.offers(list(files), files, held, {row.file_path: row for row in rows}, marks)
    assert found == ({"/m/Song.mp3": Offer(rows[0], "/m/Song.mp3")} if offered else {})


def stick_with(tmp_path: Path, suffixes: tuple[str, ...], named: str = ROW.file_path) -> Path:
    stick = tmp_path / "stick"
    dat = stick / ROW.analyze_path.lstrip("/")
    dat.parent.mkdir(parents=True)
    for suffix in suffixes:
        dat.with_suffix(suffix).write_bytes(analysis(named, WAVES))
    return stick


@pytest.mark.parametrize(
    ("suffixes", "named", "laid"),
    [
        ((".DAT", ".EXT", ".2EX"), ROW.file_path, ["ANLZ0000.2EX", "ANLZ0000.DAT", "ANLZ0000.EXT"]),
        ((".DAT", ".EXT"), ROW.file_path, ["ANLZ0000.DAT", "ANLZ0000.EXT"]),
        ((".DAT",), ROW.file_path, []),
        ((".EXT",), ROW.file_path, []),
        ((".DAT", ".EXT"), "/Contents/A/B/Another.mp3", []),
    ],
    ids=["all three", "no 2EX", "no EXT", "no DAT", "another track's"],
)
def test_lays_out_the_sticks_analysis_under_the_tracks_own_path(
    tmp_path: Path, suffixes: tuple[str, ...], named: str, laid: list[str]
) -> None:
    root = tmp_path / "root"
    assert reuse.lay_out(stick_with(tmp_path, suffixes, named), root, Offer(ROW, "/m/Song.mp3")) == bool(laid)
    found = sorted(root.glob("*/*/*"))
    assert [path.name for path in found] == laid
    assert all(path.parent.relative_to(root) == Path("P001/00000001-ANLZ0000") for path in found)
    assert {reuse.path_in(path.read_bytes()) for path in found} <= {"/m/Song.mp3"}
    assert all(reuse.sections(path.read_bytes())[1] == WAVES for path in found)


NEIGHBOUR = replace(ROW, id=2, file_path="/Contents/A/B/Next.mp3", analyze_path="/PIONEER/USBANLZ/P001/00000001/ANLZ0001.DAT")


def write_analysis(stick: Path, row: TrackRow, named: dict[str, str]) -> None:
    dat = stick / row.analyze_path.lstrip("/")
    dat.parent.mkdir(parents=True, exist_ok=True)
    for suffix, path in named.items():
        dat.with_suffix(suffix).write_bytes(analysis(path, suffix.encode()))


def test_keeps_tracks_that_share_a_hash_folder_apart(tmp_path: Path) -> None:
    stick, root = tmp_path / "stick", tmp_path / "root"
    write_analysis(stick, ROW, {suffix: ROW.file_path for suffix in (".DAT", ".EXT", ".2EX")})
    write_analysis(stick, NEIGHBOUR, {suffix: NEIGHBOUR.file_path for suffix in (".DAT", ".EXT")})
    assert reuse.lay_out(stick, root, Offer(ROW, "/m/Song.mp3"))
    assert reuse.lay_out(stick, root, Offer(NEIGHBOUR, "/m/Next.mp3"))
    found = {
        str(folder.relative_to(root)): {path.name: reuse.path_in(path.read_bytes()) for path in sorted(folder.iterdir())}
        for folder in sorted(root.glob("*/*"))
    }
    assert len(found) == 2
    assert sorted(found.values(), key=len) == [
        {"ANLZ0000.DAT": "/m/Next.mp3", "ANLZ0000.EXT": "/m/Next.mp3"},
        {"ANLZ0000.2EX": "/m/Song.mp3", "ANLZ0000.DAT": "/m/Song.mp3", "ANLZ0000.EXT": "/m/Song.mp3"},
    ]


@pytest.mark.parametrize("suffix", [".EXT", ".2EX"], ids=["EXT", "2EX"])
def test_refuses_analysis_whose_siblings_name_another_track(tmp_path: Path, suffix: str) -> None:
    stick, root = tmp_path / "stick", tmp_path / "root"
    write_analysis(stick, ROW, {**{name: ROW.file_path for name in (".DAT", ".EXT", ".2EX")}, suffix: NEIGHBOUR.file_path})
    assert not reuse.lay_out(stick, root, Offer(ROW, "/m/Song.mp3"))
    assert list(root.glob("*/*/*")) == []


def test_a_refused_track_leaves_its_neighbours_folder_alone(tmp_path: Path) -> None:
    stick, root = tmp_path / "stick", tmp_path / "root"
    write_analysis(stick, ROW, {suffix: ROW.file_path for suffix in (".DAT", ".EXT")})
    write_analysis(stick, NEIGHBOUR, {".DAT": NEIGHBOUR.file_path, ".EXT": ROW.file_path})
    assert reuse.lay_out(stick, root, Offer(ROW, "/m/Song.mp3"))
    assert not reuse.lay_out(stick, root, Offer(NEIGHBOUR, "/m/Next.mp3"))
    assert sorted(path.name for path in root.glob("*/*/*")) == ["ANLZ0000.DAT", "ANLZ0000.EXT"]
