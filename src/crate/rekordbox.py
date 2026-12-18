import json
import math
import sqlite3
import urllib.parse
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from crate import camelot, cluster, db, heads, notes, progress, tree
from crate.analyse import style_classes
from crate.cluster import Playlist
from crate.config import Config
from crate.device import timeline
from crate.mix import analysis
from crate.mix.model import BEATS_PER_BAR, Grid
from crate.notes import Note
from crate.tree import Node, clean

TRACK_QUERY = (
    "SELECT tracks.*, analysis.bpm, analysis.key, analysis.scale, analysis.duration"
    " FROM tracks LEFT JOIN analysis USING (path) ORDER BY path"
)
KINDS = {".mp3": "MP3 File", ".flac": "FLAC File", ".wav": "WAV File", ".aiff": "AIFF File", ".aif": "AIFF File", ".m4a": "M4A File"}


@dataclass(frozen=True)
class Timing:
    grid: Grid
    lead: float = 0.0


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


def tempo(timing: Timing) -> ET.Element | None:
    grid = timing.grid
    if not grid.mixable:
        return None
    first = math.ceil(grid.beat(-timing.lead) - 1e-9)
    start = float(grid.times(np.array([first]))[0]) + timing.lead
    return ET.Element(
        "TEMPO", Inizio=f"{start:.3f}", Bpm=f"{grid.bpm:.2f}", Metro=f"{BEATS_PER_BAR}/4", Battito=str(first % BEATS_PER_BAR + 1)
    )


def lead(path: str) -> float | None:
    if Path(path).suffix.lower() != ".mp3":
        return 0.0
    try:
        header = timeline.parse(Path(path))
    except (OSError, timeline.Mp3Error):
        return None
    return timeline.offset(header).samples / header.sample_rate


def timings(config: Config, paths: list[str]) -> dict[str, Timing]:
    grids = analysis.grids(config, paths)
    leads = {path: lead(path) for path, grid in grids.items() if grid.mixable}
    return {path: Timing(grids[path], start) for path, start in leads.items() if start is not None}


def musical_fields(row: sqlite3.Row, marker: ET.Element | None) -> dict[str, str]:
    bpm = marker.get("Bpm") if marker is not None else (f"{row['bpm']:.2f}" if row["bpm"] else None)
    fields = {
        "AverageBpm": bpm,
        "Tonality": camelot.camelot(row["key"], row["scale"]),
        "TotalTime": str(math.floor(row["duration"])) if row["duration"] else None,
    }
    return {name: value for name, value in fields.items() if value is not None}


def track(track_id: int, row: sqlite3.Row, note: Note | None, timing: Timing | None = None) -> ET.Element:
    path = Path(row["path"])
    marker = tempo(timing) if timing else None
    attributes = {
        "TrackID": str(track_id),
        "Name": clean(row["title"] or path.stem),
        "Artist": clean(row["artist"]),
        "Album": clean(row["album"]),
        "Genre": clean(row["genre"]),
        "Kind": KINDS.get(path.suffix.lower(), "Audio File"),
        "Size": str(row["size"]),
        "Location": location(row["path"]),
        **musical_fields(row, marker),
        **deck_fields(note),
    }
    element = ET.Element("TRACK", attributes)
    if marker is not None:
        element.append(marker)
    return element


def document(
    vibes: list[Playlist],
    mixes: list[Playlist],
    sets: list[Playlist],
    saved: list[Playlist],
    rows: list[sqlite3.Row],
    deck: dict[str, Note],
    timings: Mapping[str, Timing] | None = None,
) -> ET.ElementTree:
    crate = tree.crate(vibes, mixes, sets, saved)
    wanted = set(tree.paths(crate))
    included = [row for row in rows if row["path"] in wanted]
    ids = {row["path"]: index for index, row in enumerate(included, 1)}
    collection = ET.Element("COLLECTION", Entries=str(len(included)))
    beats = timings or {}
    collection.extend(track(ids[row["path"]], row, deck.get(row["path"]), beats.get(row["path"])) for row in included)
    playlists = ET.Element("PLAYLISTS")
    playlists.append(folder("ROOT", [element(crate, ids)]))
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
    rows = connection.execute(TRACK_QUERY).fetchall()
    report(0.3, "spotting vocals")
    deck = deck_notes(config, connection, playlists["vibes"])
    saved = tree.saved_runs(config.runs_path, config.backups_dir)
    report(0.6, "reading beat grids")
    beats = timings(config, [row["path"] for row in rows])
    report(0.7, "writing rekordbox.xml")
    xml = document(playlists["vibes"], playlists["mixes"], playlists.get("roles", []), saved, rows, deck, beats)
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
        "beat grids": len(xml.getroot().findall("COLLECTION/TRACK/TEMPO")),
    }
