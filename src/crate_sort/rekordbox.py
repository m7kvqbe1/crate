import json
import sqlite3
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

from crate_sort import cluster, db, heads, notes, progress, tree
from crate_sort.analyse import style_classes
from crate_sort.cluster import Playlist
from crate_sort.config import Config
from crate_sort.notes import Note
from crate_sort.tree import Node, clean

KINDS = {".mp3": "MP3 File", ".flac": "FLAC File", ".wav": "WAV File", ".aiff": "AIFF File", ".aif": "AIFF File", ".m4a": "M4A File"}


def location(path: str) -> str:
    return "file://localhost" + urllib.parse.quote(path, safe="/")


def folder(name: str, children: list[ET.Element]) -> ET.Element:
    node = ET.Element("NODE", Type="0", Name=name, Count=str(len(children)))
    node.extend(children)
    return node


def playlist(node: Node, ids: dict[str, int]) -> ET.Element:
    keys = [ids[path] for path in node.tracks or () if path in ids]
    element = ET.Element("NODE", Name=node.name, Type="1", KeyType="0", Entries=str(len(keys)))
    element.extend(ET.Element("TRACK", Key=str(key)) for key in keys)
    return element


def element(node: Node, ids: dict[str, int]) -> ET.Element:
    return folder(node.name, [element(child, ids) for child in node.children]) if node.is_folder else playlist(node, ids)


def deck_fields(note: Note | None) -> dict[str, str]:
    if note is None:
        return {}
    return {"Colour": note.colour, "Comments": clean(note.comment), "Grouping": clean(note.vibe)}


def track(track_id: int, row: sqlite3.Row, note: Note | None) -> ET.Element:
    path = Path(row["path"])
    attributes = {
        "TrackID": str(track_id),
        "Name": clean(row["title"] or path.stem),
        "Artist": clean(row["artist"]),
        "Album": clean(row["album"]),
        "Genre": clean(row["genre"]),
        "Kind": KINDS.get(path.suffix.lower(), "Audio File"),
        "Size": str(row["size"]),
        "Location": location(row["path"]),
        **deck_fields(note),
    }
    return ET.Element("TRACK", attributes)


def document(
    vibes: list[Playlist],
    mixes: list[Playlist],
    sets: list[Playlist],
    saved: list[Playlist],
    rows: list[sqlite3.Row],
    deck: dict[str, Note],
) -> ET.ElementTree:
    crate_sort = tree.crate_sort(vibes, mixes, sets, saved)
    wanted = set(tree.paths(crate_sort))
    included = [row for row in rows if row["path"] in wanted]
    ids = {row["path"]: index for index, row in enumerate(included, 1)}
    collection = ET.Element("COLLECTION", Entries=str(len(included)))
    collection.extend(track(ids[row["path"]], row, deck.get(row["path"])) for row in included)
    playlists = ET.Element("PLAYLISTS")
    playlists.append(folder("ROOT", [element(crate_sort, ids)]))
    root = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    root.append(ET.Element("PRODUCT", Name="rekordbox", Version="6.0.0", Company="AlphaTheta"))
    root.append(collection)
    root.append(playlists)
    ET.indent(root)
    return ET.ElementTree(root)


def deck_notes(config: Config, connection: sqlite3.Connection, vibes: list[Playlist]) -> dict[str, Note]:
    tracks = cluster.load_tracks(connection)
    if not tracks:
        return {}
    vocals = heads.predict(config.models_dir, tracks, notes.VOCAL_HEAD)
    return notes.build(tracks, style_classes(config.models_dir), vocals, vibes)


def export(config: Config) -> dict[str, int]:
    report = progress.reporter(interval=0)
    report(0.0, "loading playlists")
    playlists = json.loads(config.playlists_path.read_text())
    connection = db.connect(config.database_path)
    rows = connection.execute("SELECT * FROM tracks ORDER BY path").fetchall()
    report(0.3, "spotting vocals")
    deck = deck_notes(config, connection, playlists["vibes"])
    saved = tree.saved_runs(config.runs_path)
    report(0.7, "writing rekordbox.xml")
    xml = document(playlists["vibes"], playlists["mixes"], playlists.get("roles", []), saved, rows, deck)
    xml.write(config.rekordbox_xml_path, encoding="UTF-8", xml_declaration=True)
    report(1.0, "done")
    print(config.rekordbox_xml_path)
    return {
        "tracks": len(xml.getroot().findall("COLLECTION/TRACK")),
        "crates": len(playlists["vibes"]),
        "mix playlists": len(playlists["mixes"]),
        "role playlists": len(playlists.get("roles", [])),
        "runs": len(saved),
        "vocal tracks": sum(note.vocal for note in deck.values()),
    }
