import json
import subprocess
from pathlib import Path

import pytest

from crate import cli, db, retag, retag_report
from crate.config import Config
from crate.discogs import Credit, Release, Track
from crate.retag import Song


def track(position: str, title: str, duration: str = "", kind: str = "track") -> Track:
    return Track(position=position, title=title, duration=duration, type_=kind)


def songs(*names: str, titles: tuple[str | None, ...] = (), lengths: tuple[float | None, ...] = ()) -> list[Song]:
    return [
        Song(f"/music/{name}.flac", order, None, None, (titles or (None,) * len(names))[order - 1], (lengths or (None,) * len(names))[order - 1])
        for order, name in enumerate(names, 1)
    ]


VINYL = [track("", "Side A", kind="heading"), track("A1", "Pepper"), track("A2", "Salt"), track("B1", "Vinegar")]
DOUBLE = [track("1-1", "Golden"), track("1-2", "Silver"), track("2-1", "Bronze")]
WITH_BONUS = [track("1", "Tide"), track("2", "Swell"), track("3", "Wake"), track("4", "Tide (Bonus Dub)")]
SINGLE = [track("A", "Raptures (Original Mix)", "6:10"), track("B", "Raptures (Dub)", "7:02")]


@pytest.mark.parametrize(
    ("files", "tracklist", "expected"),
    [
        (songs("A1 Pepper", "A2 Salt", "B1 Vinegar"), VINYL, [("A1", "high"), ("A2", "high"), ("B1", "high")]),
        (songs("01 Pepper", "02 Salt", "03 Vinegar"), VINYL, [("A1", "high"), ("A2", "high"), ("B1", "high")]),
        (songs("03 Vinegar", "01 Pepper"), VINYL, [("B1", "high"), ("A1", "high")]),
        (songs("1-01 Golden", "1-02 Silver", "2-01 Bronze"), DOUBLE, [("1-1", "high"), ("1-2", "high"), ("2-1", "high")]),
        (songs("0201 Bronze"), DOUBLE, [("2-1", "high")]),
        (songs("STRIKE151_A1_Pepper_Mill", "STRIKE151_B1_Vinegar"), [track("A1", "Pepper Mill"), track("B1", "Vinegar")], [("A1", "medium"), ("B1", "medium")]),
        (songs("Label 11 - A2 - Artist - Salt", "[ES 001] Artist - B1 - Vinegar"), VINYL, [("A2", "high"), ("B1", "high")]),
        (songs("01 Tide", "02 Swell", "03 Wake"), WITH_BONUS, [("1", "high"), ("2", "high"), ("3", "high")]),
        (songs("Artist - Wake"), WITH_BONUS, [("3", "medium")]),
        (songs("A1 Pepper", "A2 Salt", "B1 Vinegar", "B2 Mustard"), VINYL, [("A1", "high"), ("A2", "high"), ("B1", "high"), (None, "none")]),
        (songs("x", "y", titles=("Raptures (Dub)", "Raptures")), SINGLE, [("B", "medium"), ("A", "medium")]),
        (songs("Track 1", "Track 2", lengths=(422.0, 370.0)), SINGLE, [("B", "medium"), ("A", "medium")]),
        (songs("01 Something Else", "02 Nothing Alike"), SINGLE, [("A", "low"), ("B", "low")]),
        (songs("Tide", "Tide copy", titles=("Tide", "Tide")), [track("1", "Tide")], [("1", "medium"), (None, "none")]),
        (songs("01 Pepper", "02 Salt"), [track("A1", "Pepper", "3:00"), track("A2", "Salt", "4:00")], [("A1", "high"), ("A2", "high")]),
    ],
    ids=[
        "vinyl sides",
        "vinyl numbered files",
        "out of order",
        "multi-disc",
        "disc and track run together",
        "title at the end of the name",
        "position mid-name",
        "bonus track missing",
        "fewer files, title only",
        "more files than tracks",
        "mix names",
        "lengths only",
        "titles differ",
        "never two files to one track",
        "position and title",
    ],
)
def test_matches_files_to_the_tracklist(files: list[Song], tracklist: list[Track], expected: list[tuple[str | None, str]]) -> None:
    pairings = retag.paired(files, retag.entries(Release(tracklist=tracklist)))
    assert [(pairing.entry.track["position"] if pairing.entry else None, pairing.confidence) for pairing in pairings] == expected


def test_explains_each_match() -> None:
    [pairing] = retag.paired(songs("B1 Vinegar (Extended Mix)", lengths=(181.0,)), retag.entries(Release(tracklist=[*VINYL[1:3], track("B1", "Vinegar", "3:00")])))
    assert pairing.reasons == ["position B1 agrees", "titles agree apart from the mix", "length within 1 s", "1 files, 3 tracks on Discogs"]


def credit(name: str, join: str = "", anv: str = "") -> Credit:
    return Credit(name=name, join=join, anv=anv)


@pytest.mark.parametrize(
    ("artists", "expected"),
    [
        ([credit("Anton Zap")], "Anton Zap"),
        ([credit("Vakula", "&"), credit("Dusty Baron (2)")], "Vakula & Dusty Baron"),
        ([credit("A", ","), credit("B", "Feat."), credit("C")], "A, B Feat. C"),
        ([credit("Andrés (3)", anv="Dez Andrés")], "Dez Andrés"),
        ([credit("Barker", ""), credit("Baumecker")], "Barker, Baumecker"),
    ],
)
def test_credits_artists_as_discogs_joins_them(artists: list[Credit], expected: str) -> None:
    assert retag.credited(artists) == expected


RELEASE = Release(
    id=42,
    title="Pepper Exchange EP",
    year=0,
    released="2016-03-04",
    artists=[credit("Anton Zap (2)")],
    labels=[{"name": "Ethereal Sound (3)", "catno": "ES 001"}],
    genres=["Electronic"],
    styles=["Deep House", "House"],
    tracklist=[track("A1", "Pepper"), track("A2", "Salt (Dub)") | {"artists": [credit("Guest")]}],
)


def test_proposes_tags_from_the_release() -> None:
    assert retag.proposed(RELEASE, retag.entries(RELEASE)[1]) == {
        "artist": "Guest",
        "title": "Salt (Dub)",
        "album": "Pepper Exchange EP",
        "albumartist": "Anton Zap",
        "label": "Ethereal Sound",
        "catalognumber": "ES 001",
        "year": "2016",
        "tracknumber": "2",
        "position": "A2",
        "genre": "Deep House, House",
        "discogs_release_id": "42",
        "discogs_url": "https://www.discogs.com/release/42",
    }


@pytest.mark.parametrize(
    ("changes", "field", "expected"),
    [
        ({"labels": [{"name": "White", "catno": "none"}]}, "catalognumber", None),
        ({"styles": []}, "genre", "Electronic"),
        ({"year": 1998}, "year", "1998"),
        ({"released": ""}, "year", None),
    ],
)
def test_falls_back_when_discogs_leaves_a_field_out(changes: dict[str, object], field: str, expected: str | None) -> None:
    release = Release(**{**RELEASE, **changes})
    assert retag.proposed(release, retag.entries(release)[0]).get(field) == expected


def tagged(path: Path, **tags: str) -> Path:
    metadata = [part for name, value in tags.items() for part in ("-metadata", f"{name}={value}")]
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=1", *metadata, str(path)]
    subprocess.run(command, check=True)
    return path


@pytest.fixture
def library(tmp_path: Path) -> tuple[Config, list[Path]]:
    folder = tmp_path / "Anton Zap - Pepper Exchange EP"
    folder.mkdir()
    files = [
        tagged(folder / "01 Pepper.flac", title="Pepper", artist="Anton Zap", genre="Deep House"),
        tagged(folder / "02 Salt.mp3", title="Salt", publisher="Old Label"),
        folder / "03 Broken.flac",
    ]
    files[2].write_bytes(b"not audio")
    connection = db.connect(tmp_path / "home" / "state.db")
    connection.execute("INSERT INTO releases (key, source, discogs_id) VALUES ('folder:anton', 'folder', 42)")
    connection.executemany("INSERT INTO tracks (path, root, size, mtime, release_key) VALUES (?, '/', 0, 0, 'folder:anton')", [(str(path),) for path in files])
    connection.commit()
    return Config(home=tmp_path / "home"), files


def test_plans_without_touching_the_music(library: tuple[Config, list[Path]], tmp_path: Path) -> None:
    config, files = library
    before = [(path.read_bytes(), path.stat().st_mtime_ns) for path in files]
    asked: list[int] = []
    out = tmp_path / "out"
    outcome = retag.plan(config, lambda discogs_id: asked.append(discogs_id) or RELEASE, out)
    retag.plan(config, lambda discogs_id: pytest.fail("fetched a release it already had"), out)
    plan = retag.save(outcome, out)
    document = json.loads(plan.read_text())
    entries = {Path(file["path"]).name: file for file in document["files"]}
    assert asked == [42]
    assert [(path.read_bytes(), path.stat().st_mtime_ns) for path in files] == before
    assert {name: (file["format"], file["position"], file["confidence"]) for name, file in entries.items()} == {
        "01 Pepper.flac": ("vorbis", "A1", "high"),
        "02 Salt.mp3": ("id3", "A2", "high"),
        "03 Broken.flac": (None, None, "none"),
    }
    assert entries["02 Salt.mp3"]["current"]["label"] == "Old Label"
    assert entries["01 Pepper.flac"]["changes"] == [field for field in entries["01 Pepper.flac"]["proposed"] if field not in ("artist", "title")]
    assert entries["03 Broken.flac"]["reasons"][0] == "can't read the file's tags"


def test_reports_the_plan_worst_first(library: tuple[Config, list[Path]], tmp_path: Path) -> None:
    config, _ = library
    plan = retag.save(retag.plan(config, lambda discogs_id: RELEASE, tmp_path / "out"), tmp_path / "out")
    text = retag_report.report(plan)
    page = (tmp_path / "out" / "report.html").read_text()
    assert text.splitlines()[:3] == [
        "Files: 3 (2 high, 0 medium, 0 low, 1 none)",
        "Files whose tags would change: 2",
        "Releases: 1 matched against Discogs, 0 with every file high",
    ]
    assert (tmp_path / "out" / "summary.txt").read_text() == text + "\n"
    assert page.index("03 Broken.flac") < page.index("01 Pepper.flac")


@pytest.mark.parametrize(("fetch", "said"), [(lambda discogs_id: RELEASE, "Dry run only, no music files changed"), (None, "No Discogs token yet")])
def test_runs_from_the_command_line(
    library: tuple[Config, list[Path]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    fetch: object,
    said: str,
) -> None:
    config, _ = library
    monkeypatch.setenv("CRATE_HOME", str(config.home))
    monkeypatch.setattr(cli.discogs, "token_release", lambda path: fetch)
    try:
        cli.main(["retag", "--out", str(tmp_path / "out")])
    except SystemExit as stopped:
        print(stopped.code)
    assert said in capsys.readouterr().out
