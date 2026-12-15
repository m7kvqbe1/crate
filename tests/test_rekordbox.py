import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from crate_sort import db, rekordbox
from crate_sort.cluster import Playlist
from crate_sort.notes import Note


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
    mixes: list[Playlist] = [{"name": "120–123 BPM", "folder": "Mix", "tracks": ["/Music/Tunes/A & B - C#.mp3", "/Music/Tunes/Röyksopp - Eple.flac"]}]
    rows = connection.execute("SELECT * FROM tracks ORDER BY path").fetchall()
    deck = {"/Music/Tunes/Röyksopp - Eple.flac": Note(energy=8, vocal=True, styles=("Downtempo", "Synth-pop", "Ambient"), vibe="Deep · 118–122")}
    saved: list[Playlist] = [{"name": "Friday", "tracks": ["/Music/Tunes/Röyksopp - Eple.flac", "/Music/Tunes/Not Playlisted.wav"]}]
    sets: list[Playlist] = [
        {"name": "Warm-up", "folder": "House", "tracks": ["/Music/Tunes/Röyksopp - Eple.flac"]},
        {"name": "Peak time", "folder": "House", "tracks": ["/Music/Tunes/A & B - C#.mp3"]},
        {"name": "Peak time", "folder": "Techno", "tracks": ["/Music/Tunes/A & B - C#.mp3"]},
    ]
    return rekordbox.document(vibes, mixes, sets, saved, rows, deck).getroot()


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


def test_nests_crates_by_folder_and_mixes_under_crate_sort(tree: ET.Element) -> None:
    root = tree.find("PLAYLISTS/NODE[@Name='ROOT']/NODE[@Name='Crate Sort']")
    assert [node.get("Name") for node in root.iterfind("NODE")] == ["Crates", "Mix", "Roles", "Runs"]
    assert [node.get("Name") for node in root.iterfind("NODE[@Name='Crates']/NODE")] == ["Acid", "Deep House"]
    deep = root.find("NODE[@Name='Crates']/NODE[@Name='Deep House']/NODE")
    assert (deep.get("Name"), deep.get("Type"), deep.get("Entries")) == ("Deep · 118–122", "1", "1")


def test_keeps_mix_playlist_order(tree: ET.Element) -> None:
    ids = {track.get("Name"): track.get("TrackID") for track in tree.iterfind("COLLECTION/TRACK")}
    mix = tree.find(".//NODE[@Name='Mix']/NODE")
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
    run = tree.find("PLAYLISTS/NODE/NODE[@Name='Crate Sort']/NODE[@Name='Runs']/NODE[@Name='Friday']")
    assert [key.get("Key") for key in run.iterfind("TRACK")] == [ids["Eple"], ids["Not Playlisted"]]


def test_files_role_playlists_by_family(tree: ET.Element) -> None:
    roles = tree.find("PLAYLISTS/NODE/NODE[@Name='Crate Sort']/NODE[@Name='Roles']")
    assert [(family.get("Name"), [node.get("Name") for node in family]) for family in roles] == [
        ("House", ["Warm-up", "Peak time"]),
        ("Techno", ["Peak time"]),
    ]
