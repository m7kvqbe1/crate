import math
import sqlite3
import xml.etree.ElementTree as ET
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import audio_files
import fake_grids
import numpy as np
import pytest

from crate import db, rekordbox
from crate.cluster import Playlist
from crate.config import Config
from crate.mix import analysis
from crate.mix import grid as beat_grid
from crate.mix.model import BEATS_PER_BAR, Grid
from crate.notes import Note
from crate.rekordbox import Timing


def grid(bar_zero: float, steady: bool = True, downbeat: float = 0.9, warp: tuple[tuple[float, float], ...] = ()) -> Grid:
    return Grid(bpm=120.0, bar_zero=bar_zero, steady=steady, residual_ms=4.0, downbeat_confidence=downbeat, warp=warp)


@pytest.fixture
def tree(tmp_path: Path) -> ET.Element:
    connection = db.connect(tmp_path / "state.db")
    connection.executemany(
        "INSERT INTO tracks (path, root, size, mtime, artist, title, release_key) VALUES (?, '/', 10, 0, ?, ?, 'x')",
        [
            ("/Music/Tunes/Röyksopp - Eple.flac", "Röyksopp", "Eple"),
            ("/Music/Tunes/A & B - C#.mp3", "A & B", "C#"),
            ("/Music/Tunes/Not Playlisted.wav", None, None),
            ("/Music/Tunes/Zed - Loose.wav", "Zed", "Loose"),
        ],
    )
    vibes: list[Playlist] = [
        {"name": "Deep · 118–122", "folder": "Deep House", "tracks": ["/Music/Tunes/Röyksopp - Eple.flac", "/gone.mp3"]},
        {"name": "Acid", "folder": "Acid", "tracks": ["/Music/Tunes/A & B - C#.mp3"]},
    ]
    connection.executemany(
        "INSERT INTO analysis (path, mtime, duration, bpm, key, scale) VALUES (?, 0, ?, ?, ?, ?)",
        [
            ("/Music/Tunes/Röyksopp - Eple.flac", 305.4, 121.996, "A", "minor"),
            ("/Music/Tunes/A & B - C#.mp3", 290.0, 119.7, "F#", "major"),
        ],
    )
    mixes: list[Playlist] = [{"name": "120–123 BPM", "folder": "Mix", "tracks": ["/Music/Tunes/A & B - C#.mp3", "/Music/Tunes/Röyksopp - Eple.flac"]}]
    rows = connection.execute(rekordbox.TRACK_QUERY).fetchall()
    deck = {"/Music/Tunes/Röyksopp - Eple.flac": Note(energy=8, vocal=True, styles=("Downtempo", "Synth-pop", "Ambient"), vibe="Deep · 118–122")}
    saved: list[Playlist] = [{"name": "Friday", "tracks": ["/Music/Tunes/Röyksopp - Eple.flac", "/Music/Tunes/Not Playlisted.wav"]}]
    sets: list[Playlist] = [
        {"name": "Warm-up", "folder": "House", "tracks": ["/Music/Tunes/Röyksopp - Eple.flac"]},
        {"name": "Peak time", "folder": "House", "tracks": ["/Music/Tunes/A & B - C#.mp3"]},
        {"name": "Peak time", "folder": "Techno", "tracks": ["/Music/Tunes/A & B - C#.mp3"]},
    ]
    timings = {"/Music/Tunes/A & B - C#.mp3": Timing(grid(0.2), 0.05)}
    return rekordbox.document(vibes, mixes, sets, saved, rows, deck, timings).getroot()


def test_only_includes_playlisted_tracks_in_the_collection(tree: ET.Element) -> None:
    names = [track.get("Name") for track in tree.iterfind("COLLECTION/TRACK")]
    assert names == ["C#", "Not Playlisted", "Eple"]
    assert tree.find("COLLECTION").get("Entries") == "3"


@pytest.mark.parametrize(
    ("path", "location"),
    [
        ("/Music/Tunes/Röyksopp - Eple.flac", "file://localhost/Music/Tunes/R%C3%B6yksopp%20-%20Eple.flac"),
        ("/Music/Tunes/A & B - C#.mp3", "file://localhost/Music/Tunes/A%20%26%20B%20-%20C%23.mp3"),
    ],
)
def test_encodes_locations_as_rekordbox_expects(path: str, location: str) -> None:
    assert rekordbox.location(path) == location


def test_nests_crates_by_folder_and_mixes_under_crate(tree: ET.Element) -> None:
    root = tree.find("PLAYLISTS/NODE[@Name='ROOT']/NODE[@Name='Crate']")
    assert [node.get("Name") for node in root.iterfind("NODE")] == ["Crates", "Tempo", "Roles", "Runs"]
    assert [node.get("Name") for node in root.iterfind("NODE[@Name='Crates']/NODE")] == ["Acid", "Deep House"]
    deep = root.find("NODE[@Name='Crates']/NODE[@Name='Deep House']/NODE")
    assert (deep.get("Name"), deep.get("Type"), deep.get("Entries")) == ("Deep · 118-122", "1", "1")


@pytest.mark.parametrize(
    ("parent", "names"),
    [("NODE[@Name='Crates']/NODE[@Name='Deep House']", ["Deep · 118-122"]), ("NODE[@Name='Tempo']", ["120-123 BPM"])],
)
def test_writes_plain_hyphens_in_playlist_names_for_the_deck(tree: ET.Element, parent: str, names: list[str]) -> None:
    found = tree.find(f"PLAYLISTS/NODE[@Name='ROOT']/NODE[@Name='Crate']/{parent}")
    assert [node.get("Name") for node in found.iterfind("NODE")] == names


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Don’t Stop", "Don't Stop"),
        ("‘Quoted’ ‚Low‛ 5′", "'Quoted' 'Low' 5'"),
        ("“Live” „Low‟ 7″", '"Live" "Low" 7"'),
        ("A‐B‑C‒D–E—F―G−H", "A-B-C-D-E-F-G-H"),
        ("Wait…", "Wait..."),
        ("No Break En Em Thin Narrow Maths　Wide Ogham", "No Break En Em Thin Narrow Maths Wide Ogham"),
        ("Zero​Width‌Join‍ers⁠and﻿BOM", "ZeroWidthJoinersandBOM"),
        ("Māori Piña", "Māori Piña"),
        ("Bucureşti ăœțụ ∞ ⅓", "Bucureşti ăœțụ ∞ ⅓"),
        ("Plain", "Plain"),
    ],
)
def test_maps_punctuation_the_deck_cannot_show(text: str, shown: str) -> None:
    assert rekordbox.deck_text(text) == shown


@pytest.fixture
def titled(tmp_path: Path) -> ET.Element:
    connection = db.connect(tmp_path / "state.db")
    connection.executemany(
        "INSERT INTO tracks (path, root, size, mtime, artist, album, title, release_key) VALUES (?, '/', 10, 0, ?, ?, ?, 'x')",
        [
            ("/Music/Sade – Diamond’s Life/01 Smooth’s.flac", "Sade – Adu’s", "Diamond’s Life", "Smooth’s – Live​"),
            ("/Music/Māori/Untitled – “Demo”.mp3", "Māori Band", "Wait…", None),
        ],
    )
    rows = connection.execute(rekordbox.TRACK_QUERY).fetchall()
    vibes: list[Playlist] = [{"name": "Titles", "folder": "Titles", "tracks": [row["path"] for row in rows]}]
    return rekordbox.document(vibes, [], [], [], rows, {}).getroot()


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("/Music/Sade – Diamond’s Life/01 Smooth’s.flac", "Smooth's - Live"),
        ("/Music/Māori/Untitled – “Demo”.mp3", 'Untitled - "Demo"'),
    ],
)
def test_writes_deck_safe_punctuation_in_track_titles(titled: ET.Element, path: str, name: str) -> None:
    track = next(track for track in titled.iterfind("COLLECTION/TRACK") if track.get("Location") == rekordbox.location(path))
    assert track.get("Name") == name


@pytest.mark.parametrize(
    ("path", "artist", "album"),
    [
        ("/Music/Sade – Diamond’s Life/01 Smooth’s.flac", "Sade – Adu’s", "Diamond’s Life"),
        ("/Music/Māori/Untitled – “Demo”.mp3", "Māori Band", "Wait…"),
    ],
)
def test_leaves_what_lays_out_the_stick_as_tagged(titled: ET.Element, path: str, artist: str, album: str) -> None:
    track = next(track for track in titled.iterfind("COLLECTION/TRACK") if track.get("Location") == rekordbox.location(path))
    assert (track.get("Artist"), track.get("Album")) == (artist, album)


def test_keeps_tempo_playlist_order(tree: ET.Element) -> None:
    ids = {track.get("Name"): track.get("TrackID") for track in tree.iterfind("COLLECTION/TRACK")}
    mix = tree.find(".//NODE[@Name='Tempo']/NODE")
    assert [key.get("Key") for key in mix.iterfind("TRACK")] == [ids["C#"], ids["Eple"]]


@pytest.mark.parametrize(
    ("text", "cleaned"),
    [("Now I\x19m In Love", "Now I’m In Love"), ("Tab\tand\x00null", "Tabandnull"), (None, ""), ("Plain", "Plain")],
)
def test_strips_characters_xml_cannot_hold(text: str | None, cleaned: str) -> None:
    assert rekordbox.clean(text) == cleaned


def test_puts_deck_notes_on_tracks(tree: ET.Element) -> None:
    eple = tree.find("COLLECTION/TRACK[@Name='Eple']")
    assert (eple.get("Colour"), eple.get("Comments"), eple.get("Grouping")) == ("0xFFA500", "E8 · vocal · Downtempo, Synth-pop", "Deep · 118–122")
    assert tree.find("COLLECTION/TRACK[@Name='C#']").get("Comments") is None


def test_exports_runs_in_the_order_they_were_built(tree: ET.Element) -> None:
    ids = {track.get("Name"): track.get("TrackID") for track in tree.iterfind("COLLECTION/TRACK")}
    run = tree.find("PLAYLISTS/NODE/NODE[@Name='Crate']/NODE[@Name='Runs']/NODE[@Name='Friday']")
    assert [key.get("Key") for key in run.iterfind("TRACK")] == [ids["Eple"], ids["Not Playlisted"]]


def test_files_role_playlists_by_family(tree: ET.Element) -> None:
    roles = tree.find("PLAYLISTS/NODE/NODE[@Name='Crate']/NODE[@Name='Roles']")
    assert [(family.get("Name"), [node.get("Name") for node in family]) for family in roles] == [
        ("House", ["Warm-up", "Peak time"]),
        ("Techno", ["Peak time"]),
    ]


def test_writes_bpm_key_and_length_from_analysis(tree: ET.Element) -> None:
    eple = tree.find("COLLECTION/TRACK[@Name='Eple']")
    assert (eple.get("AverageBpm"), eple.get("Tonality"), eple.get("TotalTime")) == ("122.00", "8A", "305")
    assert eple.find("TEMPO") is None


def test_leaves_tempo_and_key_out_of_unanalysed_tracks(tree: ET.Element) -> None:
    track = tree.find("COLLECTION/TRACK[@Name='Not Playlisted']")
    assert (track.get("AverageBpm"), track.get("Tonality"), track.get("TotalTime")) == (None, None, None)


@pytest.mark.parametrize(("duration", "total"), [(305.4, "305"), (1199.9, "1199"), (1200.0, None), (None, None)])
def test_leaves_the_length_of_tracks_analysis_cut_short_to_the_stick(duration: float | None, total: str | None) -> None:
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute("SELECT 120.0 AS bpm, 'A' AS key, 'minor' AS scale, ? AS duration", (duration,)).fetchone()
    assert rekordbox.musical_fields(row, None).get("TotalTime") == total


def test_writes_the_beat_grid_and_its_bpm_for_gridded_tracks(tree: ET.Element) -> None:
    track = tree.find("COLLECTION/TRACK[@Name='C#']")
    markers = track.findall("TEMPO")
    assert track.get("AverageBpm") == "120.00"
    assert (len(markers), markers[0].attrib) == (37, {"Inizio": "0.250", "Bpm": "120.00", "Metro": "4/4", "Battito": "1"})


@pytest.mark.parametrize(
    ("bar_zero", "lead", "inizio", "battito"),
    [(0.2, 0.0, "0.200", "1"), (-0.3, 0.0, "0.200", "2"), (0.2, 0.05, "0.250", "1"), (1.9, 0.0, "0.400", "2"), (0.0, 0.0, "0.000", "1")],
)
def test_starts_the_grid_on_the_first_beat_of_the_track(bar_zero: float, lead: float, inizio: str, battito: str) -> None:
    marker = rekordbox.tempos(Timing(grid(bar_zero), lead), 60.0)[0]
    assert (marker.get("Inizio"), marker.get("Battito")) == (inizio, battito)


@pytest.mark.parametrize(
    ("bar_zero", "lead", "markers"),
    [
        (0.2, 0.05, [("0.250", "120.00", "1"), ("8.250", "120.00", "1"), ("16.250", "120.00", "1")]),
        (1.9, 0.0, [("0.400", "120.00", "2"), ("1.900", "120.00", "1"), ("9.900", "120.00", "1"), ("17.900", "120.00", "1")]),
    ],
)
def test_starts_a_marker_on_every_kick_block_until_the_track_ends(
    bar_zero: float, lead: float, markers: list[tuple[str, str, str]]
) -> None:
    found = rekordbox.tempos(Timing(grid(bar_zero), lead), 20.0)
    assert [(marker.get("Inizio"), marker.get("Bpm"), marker.get("Battito")) for marker in found] == markers


@pytest.mark.parametrize("duration", [None, 0.0])
def test_writes_one_marker_when_the_length_is_unknown(duration: float | None) -> None:
    found = rekordbox.tempos(Timing(replace(grid(0.2), bpm=123.995), 0.0), duration)
    assert [(marker.get("Inizio"), marker.get("Bpm")) for marker in found] == [("0.200", "124.00")]


def test_writes_no_grid_it_cannot_trust() -> None:
    assert rekordbox.tempos(Timing(grid(0.2, steady=False), 0.0), 60.0) == ()


def baken_count(x: float, step: int | None) -> int:
    rounded = max(math.floor(x + 0.5), 1)
    if step is None:
        return rounded

    def fits(count: int) -> bool:
        return abs(x - count) <= count * 0.01

    if fits(rounded) and rounded % 4 == step:
        return rounded
    first = 4 if step == 0 else step
    nearest = first + 4 * max(math.floor((x - first) / 4 + 0.5), 0)
    return nearest if fits(nearest) else first


def baken_beats(markers: tuple[ET.Element, ...], duration: float) -> list[tuple[int, int]]:
    tempos = [(float(marker.get("Inizio")) * 1000, float(marker.get("Bpm")), int(marker.get("Battito"))) for marker in markers]
    battitos = [battito for _, _, battito in tempos]
    bar_steps = all(1 <= battito <= 4 for battito in battitos) and len(set(battitos)) > 1

    def count(index: int) -> int:
        start, bpm, battito = tempos[index]
        period = 60000.0 / bpm
        most = max(math.ceil(duration / period), 0) + 4
        if index + 1 == len(tempos):
            return min(most, max(math.ceil((duration - start) / period), 0))
        following, _, next_battito = tempos[index + 1]
        return min(baken_count((following - start) / period, (next_battito + 4 - battito) % 4 if bar_steps else None), most)

    return [
        ((battito - 1 + step) % 4 + 1, math.floor(start + step * 60000.0 / bpm + 0.5))
        for index, (start, bpm, battito) in enumerate(tempos)
        for step in range(count(index))
    ]


def kick_warped(bpm: float, bar_zero: float, shifts: tuple[float, ...]) -> Grid:
    steady = Grid(bpm=bpm, bar_zero=bar_zero, steady=True, residual_ms=4.0, downbeat_confidence=0.9)
    knots = beat_grid.simplified(beat_grid.warp_knots(steady, np.arange(len(shifts)), np.array(shifts)), beat_grid.WARP_TOLERANCE)
    return replace(steady, warp=tuple((float(time), float(shift)) for time, shift in knots))


SHIFTS = (0.0, 0.001, 0.002, 0.012, 0.011, 0.013, -0.009, -0.01, -0.008, -0.007, 0.004, 0.005, 0.0, -0.001, 0.02, 0.019, -0.003, 0.0)


def analysed_beats(found: Grid, duration: float, lead: float) -> list[tuple[int, int]]:
    index = np.arange(math.floor(found.beat(-lead)) - 1, math.ceil(found.beat(duration - lead)) + 2)
    times = found.times(index) + lead
    kept = (times >= 0) & (times < duration)
    return [(int(number), int(time)) for number, time in zip(index[kept] % BEATS_PER_BAR + 1, np.floor(times[kept] * 1000 + 0.5))]


@pytest.mark.parametrize(
    ("found", "lead", "duration"),
    [
        (Grid(124.0, 0.3, True, 4.0, 0.9, warp=((10.0, 0.012), (200.0, -0.004))), 0.0, 300.0),
        (Grid(124.0, 0.3, True, 4.0, 0.9, warp=((10.0, -0.02), (100.0, 0.0), (250.0, 0.006))), 0.05, 300.0),
        (Grid(123.995, 0.1, True, 4.0, 0.9), 0.0, 420.0),
        (Grid(128.0049, 0.1, True, 4.0, 0.9), 0.026, 480.0),
        (Grid(174.005, 0.1, True, 4.0, 0.9), 0.0, 420.0),
        (Grid(72.003, 0.4, True, 4.0, 0.9), 0.0, 420.0),
        (kick_warped(124.0, 0.3, SHIFTS), 0.0, 170.0),
        (kick_warped(124.0, 1.9, SHIFTS), 0.0, 170.0),
        (kick_warped(174.0, 0.75, SHIFTS), 0.026, 120.0),
        (kick_warped(98.5, 0.2, SHIFTS), 0.05, 230.0),
    ],
)
def test_the_stick_expands_the_markers_onto_every_analysed_beat(found: Grid, lead: float, duration: float) -> None:
    expanded = baken_beats(rekordbox.tempos(Timing(found, lead), duration), duration * 1000)
    analysed = analysed_beats(found, duration, lead)
    assert [number for number, _ in expanded] == [number for number, _ in analysed]
    assert max(abs(got - want) for (_, got), (_, want) in zip(expanded, analysed)) <= 1


@pytest.mark.parametrize("bar_zero", [0.75, 1.9])
def test_a_kick_jump_too_big_for_one_tempo_gets_a_marker_of_its_own(bar_zero: float) -> None:
    found = kick_warped(174.0, bar_zero, (0.0, 0.03, -0.03, 0.03, -0.03, 0.0))
    expanded = baken_beats(rekordbox.tempos(Timing(found, 0.0), 60.0), 60000.0)
    analysed = analysed_beats(found, 60.0, 0.0)
    assert [number for number, _ in expanded] == [number for number, _ in analysed]
    assert max(abs(got - want) for (_, got), (_, want) in zip(expanded, analysed)) <= 1


@pytest.mark.parametrize("duration", [None, 20.0])
def test_writes_a_steady_grid_even_when_its_downbeat_is_unclear(duration: float | None) -> None:
    clear, unclear = (rekordbox.tempos(Timing(grid(0.2, downbeat=downbeat), 0.0), duration) for downbeat in (0.9, 0.1))
    assert [marker.attrib for marker in unclear] == [marker.attrib for marker in clear] != []


def test_lays_the_markers_of_an_unclear_downbeat_along_the_drift_the_stick_analyses() -> None:
    found = kick_warped(124.0, 0.3, SHIFTS)
    expanded = baken_beats(rekordbox.tempos(Timing(replace(found, downbeat_confidence=0.1), 0.0), 170.0), 170000.0)
    analysed = analysed_beats(found, 170.0, 0.0)
    assert [number for number, _ in expanded] == [number for number, _ in analysed]
    assert max(abs(got - want) for (_, got), (_, want) in zip(expanded, analysed)) <= 1


def test_times_every_steady_grid_in_the_library(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    grids = {"/m/clear.flac": grid(0.2), "/m/unclear.flac": grid(0.3, downbeat=0.1), "/m/unsteady.flac": grid(0.2, steady=False)}
    with closing(db.connect(config.database_path)) as connection:
        connection.executemany("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/m', 1, 1, 'x')", [(path,) for path in grids])
        for path, found in grids.items():
            analysis.store(connection, path, 1.0, replace(fake_grids.steady(path), grid=found))
    assert rekordbox.timings(config, list(grids)) == {path: Timing(grids[path]) for path in ("/m/clear.flac", "/m/unclear.flac")}


@pytest.fixture(scope="module")
def files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    return audio_files.build(tmp_path_factory.mktemp("leads"))


@pytest.mark.parametrize(("name", "samples"), [("cbr_lame.mp3", 529 + 576 + 1152), ("cbr_lavc.mp3", 529 + 576), ("noxing.mp3", 0)])
def test_mp3_grids_start_where_the_deck_starts_the_audio(files: dict[str, Path], name: str, samples: int) -> None:
    assert rekordbox.lead(str(files[name])) == samples / 44100


def test_other_formats_start_at_zero(tmp_path: Path) -> None:
    assert rekordbox.lead(str(tmp_path / "track.aiff")) == 0.0


def test_an_unreadable_mp3_gets_no_grid(tmp_path: Path) -> None:
    broken = tmp_path / "broken.mp3"
    broken.write_bytes(b"not audio")
    assert rekordbox.lead(str(broken)) is None


def test_leaves_the_last_rekordbox_xml_whole_when_writing_the_new_one_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = Config(home=tmp_path, roots=())
    config.playlists_path.write_text('{"vibes": [], "mixes": [], "roles": []}')
    config.rekordbox_xml_path.write_text("<DJ_PLAYLISTS>last time</DJ_PLAYLISTS>")

    def cut_short(self: ET.ElementTree, target: Path, **_: object) -> None:
        Path(target).write_text("<DJ_PLAYLISTS")
        raise OSError("No space left on device")

    monkeypatch.setattr(rekordbox.ET.ElementTree, "write", cut_short)
    with pytest.raises(OSError):
        rekordbox.export(config)
    assert config.rekordbox_xml_path.read_text() == "<DJ_PLAYLISTS>last time</DJ_PLAYLISTS>"
    assert [path.name for path in tmp_path.glob("*.xml")] == ["rekordbox.xml"]


def test_replaces_rekordbox_xml_with_the_new_library(tmp_path: Path) -> None:
    config = Config(home=tmp_path, roots=())
    config.playlists_path.write_text('{"vibes": [], "mixes": [], "roles": []}')
    config.rekordbox_xml_path.write_text("<DJ_PLAYLISTS>last time</DJ_PLAYLISTS>")
    rekordbox.export(config)
    assert ET.parse(config.rekordbox_xml_path).getroot().find("PRODUCT").get("Name") == "rekordbox"
    assert [path.name for path in tmp_path.glob("*.xml")] == ["rekordbox.xml"]
