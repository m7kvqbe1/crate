import json
import math
import sqlite3
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from crate import camelot, cluster, db, heads, notes, progress, tree
from crate.analyse import MAX_SECONDS, style_classes
from crate.cluster import Playlist
from crate.config import Config
from crate.device import timeline
from crate.files import staged
from crate.mix import analysis
from crate.mix.model import BEATS_PER_BAR, KICK_BLOCK_BEATS, Grid
from crate.notes import Note
from crate.tree import Node, clean

TRACK_QUERY = (
    "SELECT tracks.*, analysis.bpm, analysis.key, analysis.scale, analysis.duration"
    " FROM tracks LEFT JOIN analysis USING (path) ORDER BY path"
)
SEGMENT_FIT = 0.009
DECK_TEXT = str.maketrans(
    {
        **dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015\u2212", "-"),
        **dict.fromkeys("\u2018\u2019\u201a\u201b\u2032", "'"),
        **dict.fromkeys("\u201c\u201d\u201e\u201f\u2033", '"'),
        "\u2026": "...",
        **dict.fromkeys(["\u00a0", "\u1680", *map(chr, range(0x2000, 0x200B)), "\u202f", "\u205f", "\u3000"], " "),
        **dict.fromkeys("\u200b\u200c\u200d\u2060\ufeff"),
    }
)
KINDS = {".mp3": "MP3 File", ".flac": "FLAC File", ".wav": "WAV File", ".aiff": "AIFF File", ".aif": "AIFF File", ".m4a": "M4A File"}


@dataclass(frozen=True)
class Sent:
    path: str
    size: int


@dataclass(frozen=True)
class Timing:
    grid: Grid
    lead: float = 0.0


def location(path: str) -> str:
    return "file://localhost" + urllib.parse.quote(path, safe="/")


def deck_text(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(DECK_TEXT)


def folder(name: str, children: list[ET.Element]) -> ET.Element:
    node = ET.Element("NODE", Type="0", Name=deck_text(name), Count=str(len(children)))
    node.extend(children)
    return node


def playlist(node: Node, ids: dict[str, int]) -> ET.Element:
    keys = [ids[path] for path in node.tracks or () if path in ids]
    element = ET.Element("NODE", Name=deck_text(node.name), Type="1", KeyType="0", Entries=str(len(keys)))
    element.extend(ET.Element("TRACK", Key=str(key)) for key in keys)
    return element


def element(node: Node, ids: dict[str, int]) -> ET.Element:
    return folder(node.name, [element(child, ids) for child in node.children]) if node.is_folder else playlist(node, ids)


def deck_fields(note: Note | None) -> dict[str, str]:
    if note is None:
        return {}
    return {"Colour": note.colour, "Comments": clean(note.comment), "Grouping": clean(note.vibe)}


def marker(start: float, bpm: float, beat: int) -> ET.Element:
    return ET.Element("TEMPO", Inizio=f"{start:.3f}", Bpm=f"{bpm:.2f}", Metro=f"{BEATS_PER_BAR}/4", Battito=str(beat % BEATS_PER_BAR + 1))


def chords(grid: Grid, starts: np.ndarray, ends: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    last = np.maximum(ends - 1, starts + 1)
    own = 60.0 * (last - starts) / (grid.times(last) - grid.times(starts))
    spanned = 60.0 * (ends - starts) / (grid.times(ends) - grid.times(starts))
    return own, spanned


def block_ends(starts: np.ndarray) -> np.ndarray:
    return (starts // KICK_BLOCK_BEATS + 1) * KICK_BLOCK_BEATS


def segment_starts(grid: Grid, first: int, lead: float, duration: float) -> np.ndarray:
    beats = np.arange(first, math.ceil(grid.beat(duration - lead)) + KICK_BLOCK_BEATS)
    blocks = beats[(beats == first) | (beats % KICK_BLOCK_BEATS == 0)]
    own, spanned = chords(grid, blocks, block_ends(blocks))
    starts = np.union1d(blocks, block_ends(blocks)[np.abs(own / spanned - 1.0) > SEGMENT_FIT] - 1)
    return starts[(grid.times(starts) + lead < duration) | (starts == first)]


def segment_bpms(grid: Grid, starts: np.ndarray) -> np.ndarray:
    own, _ = chords(grid, starts, np.append(starts[1:], block_ends(starts[-1:])))
    return own


def tempos(timing: Timing, duration: float | None) -> tuple[ET.Element, ...]:
    grid = timing.grid
    if not grid.gridded:
        return ()
    first = math.ceil(grid.beat(-timing.lead) - 1e-9)
    if not duration:
        return (marker(grid.time(first) + timing.lead, grid.bpm, first),)
    starts = segment_starts(grid, first, timing.lead, duration)
    return tuple(
        marker(float(start), float(bpm), int(beat))
        for beat, start, bpm in zip(starts, grid.times(starts) + timing.lead, segment_bpms(grid, starts))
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
    leads = {path: lead(path) for path, grid in grids.items() if grid.gridded}
    return {path: Timing(grids[path], start) for path, start in leads.items() if start is not None}


def musical_fields(row: sqlite3.Row, grid: Grid | None) -> dict[str, str]:
    bpm = grid.bpm if grid else row["bpm"]
    fields = {
        "AverageBpm": f"{bpm:.2f}" if bpm else None,
        "Tonality": camelot.camelot(row["key"], row["scale"]),
        "TotalTime": str(math.floor(row["duration"])) if row["duration"] and row["duration"] < MAX_SECONDS else None,
    }
    return {name: value for name, value in fields.items() if value is not None}


def track(track_id: int, row: sqlite3.Row, note: Note | None, timing: Timing | None = None, sent: Sent | None = None) -> ET.Element:
    found = sent or Sent(row["path"], row["size"])
    path = Path(found.path)
    markers = tempos(timing, row["duration"]) if timing else ()
    attributes = {
        "TrackID": str(track_id),
        "Name": deck_text(clean(row["title"] or path.stem)),
        "Artist": clean(row["artist"]),
        "Album": clean(row["album"]),
        "Genre": clean(row["genre"]),
        "Kind": KINDS.get(path.suffix.lower(), "Audio File"),
        "Size": str(found.size),
        "Location": location(found.path),
        **musical_fields(row, timing.grid if markers else None),
        **deck_fields(note),
    }
    element = ET.Element("TRACK", attributes)
    element.extend(markers)
    return element


def document(
    vibes: list[Playlist],
    mixes: list[Playlist],
    sets: list[Playlist],
    saved: list[Playlist],
    rows: list[sqlite3.Row],
    deck: dict[str, Note],
    timings: Mapping[str, Timing] | None = None,
    sent: Mapping[str, Sent] | None = None,
) -> ET.ElementTree:
    crate = tree.crate(vibes, mixes, sets, saved)
    wanted = set(tree.paths(crate))
    included = [row for row in rows if row["path"] in wanted]
    ids = {row["path"]: index for index, row in enumerate(included, 1)}
    collection = ET.Element("COLLECTION", Entries=str(len(included)))
    beats, files = timings or {}, sent or {}
    collection.extend(
        track(ids[row["path"]], row, deck.get(row["path"]), beats.get(row["path"]), files.get(row["path"])) for row in included
    )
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
    with staged(config.rekordbox_xml_path, ".xml") as temporary:
        xml.write(temporary, encoding="UTF-8", xml_declaration=True)
    report(1.0, "done")
    print(config.rekordbox_xml_path)
    return {
        "tracks": len(xml.getroot().findall("COLLECTION/TRACK")),
        "crates": len(playlists["vibes"]),
        "tempo playlists": len(playlists["mixes"]),
        "role playlists": len(playlists.get("roles", [])),
        "runs": len(saved),
        "vocal tracks": sum(note.vocal for note in deck.values()),
        "beat grids": len(xml.getroot().findall("COLLECTION/TRACK/TEMPO")),
    }
