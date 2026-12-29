import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from crate import cluster, db, tools
from crate.cluster import Curated, Track

CLASSES = ["Electronic---Deep House", "Electronic---Techno", "Jazz---Fusion", "Funk / Soul---Disco"]


def make_track(
    path: str, group: int, bpm: float, rng: np.random.Generator, styles: tuple[str, ...] = (), genres: tuple[str, ...] = ()
) -> Track:
    centre = np.zeros(64, dtype=np.float32)
    centre[group * 8 : group * 8 + 8] = 1
    activations = np.full(len(CLASSES), 0.05, dtype=np.float32)
    activations[group] = 0.9
    return Track(
        path=path,
        artist="Artist",
        title=path,
        bpm=bpm,
        key="8A",
        rms_db=-14 + rng.normal(),
        danceability=1.5 + rng.normal() * 0.1,
        onset_rate=5 + rng.normal(),
        styles=styles,
        activations=activations,
        embedding=centre + rng.normal(scale=0.05, size=64).astype(np.float32),
        genres=genres,
    )


@pytest.fixture
def tracks() -> list[Track]:
    rng = np.random.default_rng(0)
    return [
        make_track(f"/{group}/{n}.flac", group, bpm, rng)
        for group, bpm in [(0, 120), (1, 132), (2, 100)]
        for n in range(15)
    ]


@pytest.fixture
def styled() -> list[Track]:
    rng = np.random.default_rng(0)
    return [
        make_track(f"/{group}/{n}.flac", group, bpm, rng, (style,), (genre,))
        for group, bpm, style, genre in [(0, 120, "Deep House", "Electronic"), (1, 132, "Techno", "Electronic"), (2, 100, "Fusion", "Jazz")]
        for n in range(15)
    ]


def test_groups_tracks_that_sound_alike(tracks: list[Track]) -> None:
    vibes = cluster.vibe_playlists(tracks, CLASSES, []).playlists
    assert sorted(sorted({path.split("/")[1] for path in vibe["tracks"]}) for vibe in vibes) == [["0"], ["1"], ["2"]]


@pytest.mark.parametrize("crates", [2, 3])
def test_sorts_a_new_library_into_the_number_of_crates_set(tracks: list[Track], crates: int) -> None:
    vibes = cluster.vibe_playlists(tracks, CLASSES, [], crates=crates).playlists
    assert len(vibes) == crates
    assert sorted(path for vibe in vibes for path in vibe["tracks"]) == sorted(track.path for track in tracks)


def test_names_and_files_playlists_by_style(styled: list[Track]) -> None:
    vibes = {vibe["folder"]: vibe["name"] for vibe in cluster.vibe_playlists(styled, CLASSES, []).playlists}
    assert vibes == {"House": "Deep House", "Techno": "Techno", "Jazz": "Fusion"}


def test_names_a_crate_by_its_family_when_no_style_is_true_of_most_of_it(tracks: list[Track]) -> None:
    vibes = {vibe["folder"]: vibe["name"] for vibe in cluster.vibe_playlists(tracks, CLASSES, []).playlists}
    assert vibes == {"House": "House", "Techno": "Techno", "Jazz": "Jazz"}


def test_names_crates_by_the_tempo_of_their_beat_grids(styled: list[Track]) -> None:
    halved = [replace(track, bpm=track.bpm / 2) for track in styled]
    tempos = {track.path: track.bpm for track in styled}
    vibes = {vibe["folder"]: vibe["name"] for vibe in cluster.vibe_playlists(halved, CLASSES, [], tempos=tempos).playlists}
    assert vibes == {"House": "Deep House · 120–120", "Techno": "Techno · 132–132", "Jazz": "Fusion · 100–100"}


@pytest.mark.parametrize(
    "deep",
    [
        [124.0 + n for n in range(7)],
        [100.0] * 8 + [150.0] * 7,
    ],
)
def test_leaves_the_tempo_out_of_a_name_when_under_half_is_gridded_or_it_spreads_too_wide(
    styled: list[Track], deep: list[float]
) -> None:
    tempos = dict(zip([track.path for track in styled if track.path.startswith("/0/")], deep))
    vibes = {vibe["folder"]: vibe["name"] for vibe in cluster.vibe_playlists(styled, CLASSES, [], tempos=tempos).playlists}
    assert vibes == {"House": "Deep House", "Techno": "Techno", "Jazz": "Fusion"}


@pytest.mark.parametrize(
    ("saved", "deep", "name"),
    [
        ("Deep House · 60–61", [120.0] * 15, "Deep House · 120–120"),
        ("Deep House · Minimal · 60–61 (2)", [120.0] * 15, "Deep House · Minimal · 120–120 (2)"),
        ("Deep House · 60–61", [100.0] * 8 + [150.0] * 7, "Deep House"),
        ("Deep House · 60–61 (2)", [100.0] * 8 + [150.0] * 7, "Deep House (2)"),
        ("Deep House · 60–61", [120.0] * 7, "Deep House · 60–61"),
        ("Sunday", [120.0] * 15, "Sunday"),
        ("Side B · 2", [120.0] * 15, "Side B · 2"),
    ],
)
def test_brings_the_tempo_in_a_saved_crates_name_up_to_date(tracks: list[Track], saved: str, deep: list[float], name: str) -> None:
    paths = [track.path for track in tracks if track.path.startswith("/0/")]
    curated: list[Curated] = [{"name": saved, "folder": "Mine", "tracks": paths}]
    assert cluster.vibe_playlists(tracks, CLASSES, curated, tempos=dict(zip(paths, deep))).playlists[0]["name"] == name


def test_new_tracks_join_the_closest_curated_playlist(tracks: list[Track]) -> None:
    curated: list[Curated] = [
        {"name": "Sunday", "folder": "Mine", "tracks": [t.path for t in tracks if t.path.startswith("/0/")][:10]},
    ]
    vibes = cluster.vibe_playlists(tracks, CLASSES, curated).playlists
    sunday = next(vibe for vibe in vibes if vibe["name"] == "Sunday")
    assert len(sunday["tracks"]) == 15
    assert all(vibe.get("new") for vibe in vibes if vibe["name"] != "Sunday")


@pytest.mark.parametrize(("loose", "made"), [(12, [12]), (11, [])])
def test_makes_a_new_crate_only_from_twelve_or_more_unsaved_tracks_that_sound_alike(tracks: list[Track], loose: int, made: list[int]) -> None:
    jazz = [track for track in tracks if track.path.startswith("/2/")]
    curated: list[Curated] = [
        {"name": name, "folder": "Mine", "tracks": [track.path for track in tracks if track.path.startswith(f"/{group}/")]}
        for group, name in [(0, "Sunday"), (1, "Peak")]
    ]
    vibes = cluster.vibe_playlists(tracks[:30] + jazz[:loose], CLASSES, curated).playlists
    assert [len(vibe["tracks"]) for vibe in vibes if vibe.get("new")] == made
    assert sum(len(vibe["tracks"]) for vibe in vibes if vibe["id"] == "unsorted") == loose - sum(made)


def test_proposes_no_crate_from_unsaved_tracks_that_are_under_half_of_their_group() -> None:
    near = np.array([2.0, 1.0]) / np.sqrt(5)
    matrix = np.array([[1.0, 0.0]] * 15 + [near] * 13)
    grown, fresh, unsorted = cluster.refreshed(matrix, [list(range(15))], list(range(15, 28)), list(range(28)), cluster.MERGE_COHERENCE)
    assert ([len(group) for group in grown], fresh, unsorted) == ([28], [], [])


def test_adds_new_tracks_to_the_saved_crate_they_sound_like(tracks: list[Track]) -> None:
    rng = np.random.default_rng(1)
    more = [make_track(f"/0/more-{n}.flac", 0, 120, rng) for n in range(13)]
    curated: list[Curated] = [{"name": "Sunday", "folder": "Mine", "tracks": [track.path for track in tracks[:15]]}]
    vibes = cluster.vibe_playlists(tracks[:15] + more, CLASSES, curated).playlists
    assert [(vibe["name"], len(vibe["tracks"])) for vibe in vibes] == [("Sunday", 28)]


def test_breaks_up_a_new_crate_that_drops_under_twelve_tracks() -> None:
    lean = np.array([2.0, 1.0, 0.0]) / np.sqrt(5)
    matrix = np.array([[1.0, 0.0, 0.0]] * 3 + [[0.0, 1.0, 0.0]] * 11 + [lean] * 2)
    moved, alive = cluster.placed(matrix, [[0, 1, 2]], np.arange(3, 16), np.full(13, 1), frozenset({1}))
    assert (moved.tolist(), alive) == ([-1] * 11 + [0, 0], frozenset())


@pytest.mark.parametrize(("closeness", "home"), [(0.65, 0), (0.55, -1)])
def test_adds_a_new_track_to_a_saved_crate_it_is_close_enough_to(closeness: float, home: int) -> None:
    matrix = np.array([[1.0, 0.0], [closeness, np.sqrt(1 - closeness**2)]])
    assert cluster.placed(matrix, [[0]], np.array([1]), np.array([-1]), frozenset())[0].tolist() == [home]


def test_refreshes_at_the_threshold_it_is_given_and_reports_the_one_it_found(tracks: list[Track]) -> None:
    low, high = cluster.SEARCH_RANGE
    assert low < cluster.vibe_playlists(tracks, CLASSES, []).merge_coherence < high
    curated: list[Curated] = [{"name": "Sunday", "folder": "Mine", "tracks": [tracks[0].path]}]
    assert cluster.vibe_playlists(tracks, CLASSES, curated, merge_coherence=0.8).merge_coherence == 0.8


@pytest.mark.parametrize(
    ("name", "folder", "auto_folder", "shown"),
    [
        ("Deep House · 118–122", "House", True, ("House", "Deep House · 118–122")),
        ("Deep House · 110–114", "House", True, ("House", "Deep House · 120–120")),
        ("Techno · 118–122", "House", True, ("House", "Deep House · 120–120")),
        ("Techno · 118–122", "Techno", True, ("House", "Deep House · 120–120")),
        ("Techno · 118–122", "Mine", False, ("Mine", "Deep House · 120–120")),
    ],
)
def test_keeps_a_name_crate_gave_while_it_is_still_true(
    styled: list[Track], name: str, folder: str, auto_folder: bool, shown: tuple[str, str]
) -> None:
    deep = [track.path for track in styled if track.path.startswith("/0/")]
    curated: list[Curated] = [{"name": name, "folder": folder, "tracks": deep, "auto_name": True, "auto_folder": auto_folder}]
    saved = cluster.vibe_playlists(styled, CLASSES, curated, tempos=dict.fromkeys(deep, 120.0)).playlists[0]
    assert (saved["folder"], saved["name"]) == shown
    assert (saved["auto_name"], saved.get("auto_folder", False)) == (True, auto_folder)


@pytest.mark.parametrize(
    ("first", "second", "names"),
    [
        (("Deep House · 118–118", True), ("Deep House · 124–124", True), ["Deep House · 118–118 (1)", "Deep House · 124–124 (2)"]),
        (("Deep House", False), ("Deep House · 124–124", True), ["Deep House", "Deep House · 124–124 (2)"]),
        (("Deep House · 118–118 (2)", True), ("Deep House · 124–124 (1)", True), ["Deep House · 118–118 (2)", "Deep House · 124–124 (1)"]),
        (("Deep House · 118–118", True), ("Deep House · 124–124 (2)", True), ["Deep House · 118–118", "Deep House · 124–124 (2)"]),
    ],
)
def test_numbers_saved_crates_whose_names_crate_gave_read_the_same(first: tuple[str, bool], second: tuple[str, bool], names: list[str]) -> None:
    rng = np.random.default_rng(0)
    apart = np.zeros(64, dtype=np.float32)
    apart[40:48] = 1
    slow = [make_track(f"/a/{n}.flac", 0, 118, rng, ("Deep House",), ("Electronic",)) for n in range(10)]
    quick = [
        replace(make_track(f"/b/{n}.flac", 0, 124, rng, ("Deep House",), ("Electronic",)), embedding=apart + rng.normal(scale=0.05, size=64).astype(np.float32))
        for n in range(10)
    ]
    techno = [make_track(f"/t/{n}.flac", 1, 132, rng, ("Techno",), ("Electronic",)) for n in range(15)]
    jazz = [make_track(f"/j/{n}.flac", 2, 100, rng, ("Fusion",), ("Jazz",)) for n in range(15)]
    halves = [[track.path for track in slow], [track.path for track in quick]]
    curated: list[Curated] = [
        {"name": name, "folder": "House", "tracks": half, "auto_name": auto, "auto_folder": auto} for (name, auto), half in zip((first, second), halves)
    ]
    tempos = {**dict.fromkeys(halves[0], 118.0), **dict.fromkeys(halves[1], 124.0)}
    playlists = cluster.vibe_playlists(slow + quick + techno + jazz, CLASSES, curated, tempos=tempos).playlists
    assert [playlist["name"] for playlist in playlists[:2]] == names


def test_keeps_a_name_true_of_another_family_when_you_chose_the_folder() -> None:
    rng = np.random.default_rng(0)
    heard_techno = np.array([0.3, 0.9, 0.05, 0.05], dtype=np.float32)
    deep = [replace(make_track(f"/d/{n}.flac", 0, 124, rng, ("Deep House",), ("Electronic",)), activations=heard_techno) for n in range(10)]
    techno = [make_track(f"/t/{n}.flac", 1, 130, rng, ("Techno",), ("Electronic",)) for n in range(6)]
    jazz = [make_track(f"/j/{n}.flac", 2, 100, rng, ("Fusion",), ("Jazz",)) for n in range(15)]
    curated: list[Curated] = [
        {"name": "Deep House", "folder": "Mine", "tracks": [track.path for track in deep + techno], "auto_name": True},
        {"name": "Fusion", "folder": "Jazz", "tracks": [track.path for track in jazz], "auto_name": True, "auto_folder": True},
    ]
    saved = cluster.vibe_playlists(deep + techno + jazz, CLASSES, curated).playlists[0]
    assert (saved["folder"], saved["name"]) == ("Mine", "Deep House")


def test_folds_a_new_crate_no_word_tells_apart_into_the_saved_crate_it_sounds_like(styled: list[Track]) -> None:
    tempos = {track.path: track.bpm for track in styled}
    first = cluster.vibe_playlists(styled, CLASSES, [], tempos=tempos)
    curated: list[Curated] = [
        {"name": vibe["name"], "folder": vibe["folder"], "tracks": vibe["tracks"], "auto_name": True, "auto_folder": True}
        for vibe in first.playlists
        if vibe["id"] != "unsorted"
    ]
    rng = np.random.default_rng(1)
    more = [make_track(f"/2/more-{n}.flac", 2, 100, rng, ("Fusion",), ("Jazz",)) for n in range(15)]
    after = cluster.vibe_playlists(styled + more, CLASSES, curated, tempos={**tempos, **dict.fromkeys((t.path for t in more), 100.0)}, merge_coherence=first.merge_coherence)
    assert [(vibe["name"], len(vibe["tracks"]), vibe.get("new", False)) for vibe in after.playlists if vibe["folder"] == "Jazz"] == [("Fusion · 100–100", 30, False)]


@pytest.mark.parametrize(
    ("staying", "new", "names"),
    [
        (["House"], ["House"], ["House (2)"]),
        (["House · 118–126"], ["House · 121–127"], ["House · 121–127 (2)"]),
        (["House · 118–126 (1)", "House · 120–124 (2)"], ["House · 121–127"], ["House · 121–127 (3)"]),
        (["House · 118–126 (2)"], ["House · 121–127", "House · 122–128"], ["House · 121–127 (1)", "House · 122–128 (3)"]),
    ],
)
def test_numbers_new_crates_clear_of_the_names_that_stay(staying: list[str], new: list[str], names: list[str]) -> None:
    playlists: list[cluster.Playlist] = [{"name": name, "folder": "House"} for name in staying + new]
    renamed = cluster.unique_names(playlists, frozenset(range(len(staying))))
    assert [playlist["name"] for playlist in renamed] == staying + names


@pytest.mark.parametrize(
    ("name", "tolerance", "kept"),
    [
        ("Deep House · 118–122", 3, "Deep House · 118–122"),
        ("Deep House · 118–122 (2)", 3, "Deep House · 118–122 (2)"),
        ("Deep House · 117–122", 3, "Deep House · 120–120"),
        ("Deep House · 118–122", 0, "Deep House · 120–120"),
    ],
)
def test_moves_the_tempo_in_a_name_crate_gave_only_when_an_end_shifts_by_three(name: str, tolerance: int, kept: str) -> None:
    assert cluster.saved_name(name, [120.0] * 10, tolerance) == kept


def test_marks_the_crates_it_names_as_its_own(tracks: list[Track]) -> None:
    vibes = cluster.vibe_playlists(with_tools(tracks), CLASSES, [], DJ_TOOLS).playlists
    assert all(vibe.get("auto_name") and vibe.get("auto_folder") for vibe in vibes if vibe["id"] != "unsorted")


def test_describes_a_saved_crate_like_a_new_one(styled: list[Track]) -> None:
    curated: list[Curated] = [{"name": "Sunday", "folder": "Mine", "tracks": [t.path for t in styled if t.path.startswith("/0/")]}]
    saved = next(vibe for vibe in cluster.vibe_playlists(styled, CLASSES, curated).playlists if vibe["name"] == "Sunday")
    fresh = next(vibe for vibe in cluster.vibe_playlists(styled, CLASSES, []).playlists if vibe["folder"] == "House")
    assert saved["tracks"] == fresh["tracks"]
    assert saved["description"] == fresh["description"]
    assert "energy. Styles: Deep House 100%" in saved["description"]


def test_drops_curated_tracks_that_have_gone(tracks: list[Track]) -> None:
    curated: list[Curated] = [{"name": "Gone", "folder": "Mine", "tracks": ["/missing.flac"]}]
    assert "Gone" not in [vibe["name"] for vibe in cluster.vibe_playlists(tracks, CLASSES, curated).playlists]


DJ_TOOLS = {"/tools/1.flac": tools.VOCALS, "/tools/2.flac": tools.VOCALS, "/tools/3.flac": tools.LOOPS}


def with_tools(tracks: list[Track]) -> list[Track]:
    rng = np.random.default_rng(6)
    return tracks + [make_track(path, 0, bpm, rng) for path, bpm in zip(DJ_TOOLS, (96, 90, 110))]


def toolboxes(vibes: list[cluster.Playlist]) -> list[tuple[str, str, list[str], bool]]:
    return [(vibe["id"], vibe["name"], vibe["tracks"], vibe.get("new", False)) for vibe in vibes if vibe["folder"] == tools.FOLDER]


def test_keeps_the_name_of_a_tools_crate_you_moved_to_another_folder(tracks: list[Track]) -> None:
    vocals = [path for path, kind in DJ_TOOLS.items() if kind == tools.VOCALS]
    curated: list[Curated] = [{"name": tools.VOCALS, "folder": "Mine", "tracks": vocals, "auto_name": True}]
    vibes = cluster.vibe_playlists(with_tools(tracks), CLASSES, curated, DJ_TOOLS).playlists
    assert [(vibe["folder"], vibe["name"]) for vibe in vibes if vibe["id"] == "curated-0"] == [("Mine", tools.VOCALS)]


def test_files_dj_tools_in_crates_of_their_own(tracks: list[Track]) -> None:
    vibes = cluster.vibe_playlists(with_tools(tracks), CLASSES, [], DJ_TOOLS).playlists
    assert toolboxes(vibes) == [
        ("tools-0", "Acapellas & Vocals", ["/tools/2.flac", "/tools/1.flac"], False),
        ("tools-1", "Loops & Locked Grooves", ["/tools/3.flac"], False),
    ]
    music = [vibe["tracks"] for vibe in vibes if vibe["folder"] != tools.FOLDER]
    assert sorted(sorted({path.split("/")[1] for path in paths}) for paths in music) == [["0"], ["1"], ["2"]]


def test_leaves_dj_tools_out_of_the_sound_of_the_library(tracks: list[Track]) -> None:
    music = list(range(len(tracks)))
    matrix = cluster.music_features(with_tools(tracks), CLASSES, music)
    assert np.array_equal(matrix[music], cluster.crate_features(tracks, CLASSES))
    assert not matrix[len(tracks) :].any()


def test_gives_each_track_the_same_unit_length_fingerprint_every_time(tracks: list[Track]) -> None:
    first = cluster.crate_features(tracks, CLASSES)
    assert first.dtype == np.float64
    assert np.allclose(np.linalg.norm(first, axis=1), 1)
    assert np.array_equal(first, cluster.crate_features(tracks, CLASSES))


def test_keeps_tools_in_the_saved_crates_they_are_in(tracks: list[Track]) -> None:
    deep = [track.path for track in tracks if track.path.startswith("/0/")]
    curated: list[Curated] = [{"name": "Sunday", "folder": "Mine", "tracks": [*deep, "/tools/1.flac"]}]
    vibes = cluster.vibe_playlists(with_tools(tracks), CLASSES, curated, DJ_TOOLS).playlists
    assert sorted(next(vibe for vibe in vibes if vibe["name"] == "Sunday")["tracks"]) == sorted([*deep, "/tools/1.flac"])
    assert toolboxes(vibes) == [
        ("tools-0", "Acapellas & Vocals", ["/tools/2.flac"], True),
        ("tools-1", "Loops & Locked Grooves", ["/tools/3.flac"], True),
    ]


@pytest.mark.parametrize(
    ("folder", "vocals"),
    [
        (tools.FOLDER, ("curated-0", "Acapellas & Vocals", ["/tools/2.flac", "/tools/1.flac"], False)),
        ("Mine", ("tools-0", "Acapellas & Vocals", ["/tools/2.flac"], True)),
    ],
)
def test_adds_new_tools_to_a_saved_tools_crate_in_the_tools_folder(
    tracks: list[Track], folder: str, vocals: tuple[str, str, list[str], bool]
) -> None:
    curated: list[Curated] = [{"name": tools.VOCALS, "folder": folder, "tracks": ["/tools/1.flac"]}]
    vibes = cluster.vibe_playlists(with_tools(tracks), CLASSES, curated, DJ_TOOLS).playlists
    assert toolboxes(vibes) == [vocals, ("tools-1", "Loops & Locked Grooves", ["/tools/3.flac"], True)]


@pytest.mark.parametrize(
    ("bpm", "name"),
    [(60.0, "Under 80"), (79.9, "Under 80"), (80.0, "80–83"), (121.5, "120–123"), (159.0, "156–159"), (174.0, "160+")],
)
def test_bands_bpm(bpm: float, name: str) -> None:
    assert cluster.band_name([cluster.bpm_band(bpm)]) == name


@pytest.mark.parametrize(("bpm", "name"), [(119.6, "120–123 BPM"), (119.4, "116–119 BPM"), (64.0, "Under 80 BPM")])
def test_rounds_a_tempo_before_banding_it(bpm: float, name: str) -> None:
    rng = np.random.default_rng(1)
    assert [mix["name"] for mix in cluster.mix_playlists([make_track(f"/{n}.flac", 0, bpm, rng) for n in range(3)])] == [name]


def test_bands_gridded_tracks_by_their_grid_tempo() -> None:
    rng = np.random.default_rng(1)
    halved = [make_track(f"/h/{n}.flac", 0, 64, rng) for n in range(3)]
    gridless = [make_track(f"/g/{n}.flac", 0, 121, rng) for n in range(3)]
    mixes = cluster.mix_playlists(halved + gridless, {track.path: 128.4 for track in halved})
    assert [(mix["name"], sorted(mix["tracks"])) for mix in mixes] == [
        ("120–123 BPM", [track.path for track in gridless]),
        ("128–131 BPM", [track.path for track in halved]),
    ]


def test_splits_busy_bands_by_energy() -> None:
    rng = np.random.default_rng(1)
    busy = [make_track(f"/b/{n}.flac", 0, 121, rng) for n in range(cluster.SPLIT_BAND_OVER + 5)]
    quiet = [make_track(f"/q/{n}.flac", 0, 101, rng) for n in range(5)]
    names = [mix["name"] for mix in cluster.mix_playlists(busy + quiet)]
    assert names == ["100–103 BPM", "120–123 BPM · low energy", "120–123 BPM · mid energy", "120–123 BPM · high energy"]


@pytest.mark.parametrize(
    ("sizes", "runs"),
    [
        ({120: 50, 124: 50}, [[120], [124]]),
        ({116: 10, 120: 10, 124: 50}, [[116, 120, 124]]),
        ({100: 10, 120: 50}, [[100], [120]]),
        ({120: 50, 152: 20, 156: 5, 160: 40}, [[120], [152, 156, 160]]),
        ({148: 40, 152: 20, 156: 5}, [[148, 152, 156]]),
        ({144: 40, 148: 40, 152: 5}, [[144], [148, 152]]),
    ],
)
def test_combines_sparse_neighbouring_bands(sizes: dict[int, int], runs: list[list[int]]) -> None:
    assert cluster.band_runs(sizes) == runs


@pytest.mark.parametrize(
    ("run", "name"),
    [([76, 80], "Under 84"), ([152, 156, 160], "152+"), ([116, 120], "116–123")],
)
def test_names_combined_bands(run: list[int], name: str) -> None:
    assert cluster.band_name(run) == name


def test_merges_playlists_that_sound_alike() -> None:
    rng = np.random.default_rng(4)
    matrix = cluster.normalise_rows(np.vstack([np.eye(4)[[0] * 6 + [1] * 6] + rng.normal(scale=0.05, size=(12, 4)), np.eye(4)[[0] * 6] + rng.normal(scale=0.05, size=(6, 4))]))
    assert sorted(sorted(group) for group in cluster.merge_similar(matrix, [list(range(6)), list(range(6, 12)), list(range(12, 18))])) == [
        [0, 1, 2, 3, 4, 5, 12, 13, 14, 15, 16, 17],
        list(range(6, 12)),
    ]


def around(direction: list[float], count: int, rng: np.random.Generator) -> np.ndarray:
    return np.array(direction) + rng.normal(scale=0.02, size=(count, len(direction)))


def test_merges_big_playlists_that_sound_alike() -> None:
    matrix = cluster.normalise_rows(around([1, 0, 0, 0], 160, np.random.default_rng(2)))
    assert cluster.merge_similar(matrix, [list(range(80)), list(range(80, 160))]) == [list(range(160))]


def test_breaks_up_a_small_group_that_does_not_hang_together() -> None:
    rng = np.random.default_rng(3)
    matrix = cluster.normalise_rows(np.vstack([
        around([1, 0, 0, 0], 15, rng), around([0, 1, 0, 0], 15, rng), around([0.89, 0, 0.45, 0], 4, rng), around([0, 0, 0, 1], 4, rng),
    ]))
    groups, unsorted = cluster.grouped(matrix, [list(range(15)), list(range(15, 30)), list(range(30, 38))], 0.9)
    assert sorted(map(sorted, groups)) == [[*range(15), 30, 31, 32, 33], list(range(15, 30))]
    assert unsorted == [34, 35, 36, 37]


def test_settles_each_track_in_the_crate_it_sits_closest_to() -> None:
    rng = np.random.default_rng(4)
    matrix = cluster.normalise_rows(np.vstack([around([1, 0, 0, 0], 14, rng), around([0, 1, 0, 0], 16, rng)]))
    groups, unsorted = cluster.grouped(matrix, [list(range(15)), list(range(15, 30))], 0.9)
    assert sorted(map(sorted, groups)) == [list(range(14)), list(range(14, 30))]
    assert unsorted == []


@pytest.mark.parametrize(("crates", "expected"), [(2, [[*range(30)], [*range(30, 60)]]), (4, [[*range(n, n + 15)] for n in range(0, 60, 15)])])
def test_sorts_into_the_number_of_crates_asked_for(crates: int, expected: list[list[int]]) -> None:
    rng = np.random.default_rng(5)
    near = [0.25, 0.968]
    matrix = cluster.normalise_rows(np.vstack([
        around([1, 0, 0, 0], 15, rng), around([*near, 0, 0], 15, rng), around([0, 0, 1, 0], 15, rng), around([0, 0, *near], 15, rng),
    ]))
    groups, unsorted, _ = cluster.sized_groups(matrix, list(range(60)), crates)
    assert sorted(map(sorted, groups)) == expected
    assert unsorted == []


def test_files_a_discogs_style_under_the_class_heard_most_at_a_quarter_of_what_is_heard() -> None:
    classes = ["Electronic---Disco", "Funk / Soul---Disco", "Electronic---Techno"]
    rng = np.random.default_rng(6)
    heard = [[0.1, 0.6, 0.3], [0.0, 0.0, 1.0], [0.2, 0.5, 0.3]]
    tracks = [
        replace(make_track(f"/{n}.flac", 0, 120, rng, ("Disco",)), activations=np.array(row, dtype=np.float32)) for n, row in enumerate(heard)
    ]
    style = cluster.crate_features(tracks, classes)[1, -len(classes):]
    assert style[0] == 0
    assert style[1] / style[2] == pytest.approx(cluster.TAG_WEIGHT)


def test_orders_mix_playlists_by_camelot_key() -> None:
    rng = np.random.default_rng(2)
    keyed = [
        Track(**{**make_track(f"/{code}.flac", 0, 120, rng).__dict__, "key": code})
        for code in ["9A", None, "1B", "8A", "1A"]
    ]
    assert cluster.mix_playlists(keyed)[0]["tracks"] == ["/1A.flac", "/1B.flac", "/8A.flac", "/9A.flac", "/None.flac"]


def test_ranks_no_energies_for_no_tracks() -> None:
    assert cluster.energies([]).shape == (0,)


@pytest.mark.parametrize(
    ("crates", "names"),
    [
        ([("House", "Deep"), ("House", "Deep"), ("Techno", "Deep")], ["Deep (1)", "Deep (2)", "Deep"]),
        ([("House", "House · 115–130"), ("House", "House · 119–127")], ["House · 115–130 (1)", "House · 119–127 (2)"]),
        ([("House", "House · 115–130"), ("House", "House")], ["House · 115–130 (1)", "House (2)"]),
        ([("House", "House · 115–130"), ("House", "Deep House · 119–127")], ["House · 115–130", "Deep House · 119–127"]),
        ([("House", "House · 115–130 (1)"), ("House", "House · 119–127 (1)")], ["House · 115–130 (1)", "House · 119–127 (2)"]),
    ],
)
def test_numbers_crates_whose_names_match_once_the_tempo_is_left_out(crates: list[tuple[str, str]], names: list[str]) -> None:
    playlists: list[cluster.Playlist] = [{"folder": folder, "name": name} for folder, name in crates]
    assert [playlist["name"] for playlist in cluster.unique_names(playlists)] == names


@pytest.mark.parametrize(
    ("saved", "names"),
    [
        ([("House", "House · 115–130 (1)", True), ("House", "House · 119–127 (1)", True)], ["House · 115–130 (1)", "House · 119–127 (2)"]),
        ([("House", "House · 119–127 (2)", True), ("House", "Deep House · 118–124", True)], ["House · 119–127", "Deep House · 118–124"]),
        ([("House", "House · 119–127 (2)", False), ("House", "Deep House · 118–124", True)], ["House · 119–127 (2)", "Deep House · 118–124"]),
        ([("Tools", "Loops & Locked Grooves", True), ("Tools", "Loops & Locked Grooves · 120–125", True)], ["Loops & Locked Grooves", "Loops & Locked Grooves · 120–125"]),
    ],
)
def test_settles_the_numbers_of_saved_crates(saved: list[tuple[str, str, bool]], names: list[str]) -> None:
    playlists: list[cluster.Playlist] = [{"folder": folder, "name": name, "auto_name": auto} for folder, name, auto in saved]
    assert [playlist["name"] for playlist in cluster.unique_names(playlists, cluster.settled(playlists))] == names


def test_leaves_spoken_word_styles_out_of_names() -> None:
    rng = np.random.default_rng(3)
    classes = ["Electronic---Deep House", "Non-Music---Comedy", "Electronic---Techno", "Jazz---Fusion"]
    talky = [Track(**{**make_track(f"/{n}.flac", 1, 120, rng).__dict__, "activations": np.array([0.4, 0.9, 0.05, 0.05], dtype=np.float32)}) for n in range(12)]
    assert [(vibe["folder"], vibe["name"]) for vibe in cluster.vibe_playlists(talky, classes, []).playlists] == [("House", "House")]


def test_files_a_crate_under_its_family() -> None:
    rng = np.random.default_rng(5)
    classes = ["Folk, World, & Country---Indian Classical", "Electronic---Techno", "Jazz---Fusion", "Funk / Soul---Disco"]
    folk = [make_track(f"/{n}.flac", 0, 140, rng) for n in range(12)]
    assert cluster.vibe_playlists(folk, classes, []).playlists[0]["folder"] == "Folk & World"


def test_lists_a_style_once_when_two_genres_share_its_name() -> None:
    rng = np.random.default_rng(4)
    classes = ["Electronic---Electro", "Electronic---Techno", "Hip Hop---Electro", "Jazz---Fusion"]
    electro = [
        replace(make_track(f"/{n}.flac", 1, 125, rng, ("Electro",)), activations=np.array([0.9, 0.6, 0.5, 0.05], dtype=np.float32))
        for n in range(12)
    ]
    description = cluster.vibe_playlists(electro, classes, []).playlists[0]["description"]
    assert description.split("Styles: ")[1] == "Electro 100%"


def recording(path: str, title: str | None, duration: float, direction: list[float], size: int = 100) -> Track:
    return Track(
        path=path, artist="Drexciya", title=title, bpm=125, key="2A", rms_db=-10, danceability=1, onset_rate=4, styles=(),
        activations=np.zeros(2, dtype=np.float32), embedding=np.array(direction, dtype=np.float32), duration=duration, size=size,
    )


@pytest.mark.parametrize(
    ("tracks", "kept"),
    [
        ([recording("/a.mp3", "Sighting", 300, [1, 0], 900), recording("/b.flac", "Sighting", 301, [1, 0.01], 100)], ["/b.flac"]),
        ([recording("/a.mp3", "Sighting", 300, [1, 0], 900), recording("/b.mp3", "Sighting", 300, [1, 0], 100)], ["/a.mp3"]),
        ([recording("/a.flac", "Untitled", 300, [1, 0]), recording("/b.flac", "Untitled", 420, [1, 0])], ["/a.flac", "/b.flac"]),
        ([recording("/a.flac", "Untitled", 300, [1, 0]), recording("/b.flac", "Untitled", 300, [0, 1])], ["/a.flac", "/b.flac"]),
        ([recording("/a.flac", "Sighting", 300, [1, 0]), recording("/b.flac", "Other", 300, [1, 0])], ["/a.flac", "/b.flac"]),
        ([recording("/a.flac", None, 300, [1, 0]), recording("/b.flac", None, 300, [1, 0])], ["/a.flac", "/b.flac"]),
    ],
)
def test_keeps_one_copy_of_each_recording(tracks: list[Track], kept: list[str]) -> None:
    assert [track.path for track in cluster.distinct(tracks)] == kept


def copy_of(path: str, title: str, size: int) -> Track:
    return Track(
        path=path, artist="Velvet Orchard", title=title, bpm=124, key="8A", rms_db=-10, danceability=1, onset_rate=4, styles=(),
        activations=np.zeros(2, dtype=np.float32), embedding=np.array([1, 0], dtype=np.float32), duration=300, size=size,
    )


@pytest.mark.parametrize(
    ("tracks", "kept"),
    [
        ([copy_of("/a.mp3", "Night Drive", 900), copy_of("/b.flac", "Harbour Lights", 100)], ["/b.flac"]),
        ([copy_of("/a.mp3", "Night Drive", 100), copy_of("/b.mp3", "Harbour Lights", 900)], ["/b.mp3"]),
        ([copy_of("/a.mp3", "Night Drive", 500), copy_of("/b.mp3", "Harbour Lights", 500)], ["/a.mp3"]),
    ],
)
def test_keeps_the_best_copy_of_a_recording_under_another_name(tracks: list[Track], kept: list[str]) -> None:
    assert [track.path for track in cluster.without_copies(tracks)] == kept


def stored(connection: sqlite3.Connection, path: str, title: str, size: int, duration: float, sound: list[float]) -> None:
    connection.execute("INSERT OR IGNORE INTO releases (key, artist, source) VALUES ('r', 'Velvet Orchard', 'tags')")
    connection.execute(
        "INSERT INTO tracks (path, root, size, mtime, title, release_key) VALUES (?, '/music', ?, 0, ?, 'r')", (path, size, title)
    )
    connection.execute(
        "INSERT INTO analysis (path, mtime, duration, bpm, key, scale, rms_db, danceability, onset_rate, activations, embedding)"
        " VALUES (?, 0, ?, 124, 'A', 'minor', -9, 1, 4, ?, ?)",
        (path, duration, np.zeros(2, dtype=np.float16).tobytes(), np.array(sound, dtype=np.float16).tobytes()),
    )


def test_drops_the_copies_distinct_leaves_after_it_runs(tmp_path: Path) -> None:
    with closing(db.connect(tmp_path / "crate.db")) as connection:
        stored(connection, "/music/p.flac", "Night Drive", 100, 300, [1, 0.346])
        stored(connection, "/music/q.mp3", "Night Drive", 900, 303, [1, 0])
        stored(connection, "/music/r.mp3", "Harbour Lights", 500, 303, [1, 0])
        stored(connection, "/music/s.flac", "Lantern", 100, 400, [0, 1])
        stored(connection, "/music/t.mp3", "Lantern (Original Mix)", 900, 400, [0, 1])
        assert [track.path for track in cluster.load_tracks(connection)] == ["/music/p.flac", "/music/r.mp3", "/music/s.flac"]


@pytest.mark.parametrize(
    ("styles", "expected", "source"),
    [
        (None, ("Deep House", "Techno"), "genre"),
        ("[]", ("Deep House", "Techno"), "genre"),
        ('["Electro"]', ("Electro",), "discogs"),
    ],
)
def test_falls_back_to_genre_tags_when_discogs_lists_no_styles(
    tmp_path: Path, styles: str | None, expected: tuple[str, ...], source: cluster.StyleSource
) -> None:
    with closing(db.connect(tmp_path / "crate.db")) as connection:
        connection.execute("INSERT INTO releases (key, artist, source, styles) VALUES ('r', 'Artist', 'tags', ?)", (styles,))
        connection.execute(
            "INSERT INTO tracks (path, root, size, mtime, title, genre, release_key)"
            " VALUES ('/a.flac', '/', 1, 0, 'A', 'Deep House / Techno', 'r')"
        )
        connection.execute(
            "INSERT INTO analysis (path, mtime, duration, bpm, key, scale, rms_db, danceability, onset_rate, activations, embedding)"
            " VALUES ('/a.flac', 0, 300, 124, 'A', 'minor', -9, 1, 4, ?, ?)",
            (np.zeros(2, dtype=np.float16).tobytes(), np.zeros(2, dtype=np.float16).tobytes()),
        )
        assert [(track.styles, track.style_source) for track in cluster.load_tracks(connection)] == [(expected, source)]
