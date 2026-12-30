import json
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
import seeded

from crate import heads, propose, resort, review, tools
from crate.cluster import Curated, Playlist
from crate.config import Config
from crate.files import fingerprint, save_json

CLASSES = [*seeded.STYLES, "Folk, World, & Country---Celtic"]


def silent(models_dir: Path, tracks: list[object], head: str) -> np.ndarray:
    return np.zeros(len(tracks), dtype=np.float32)


def crate(name: str, folder: str, numbers: range | list[int], **flags: bool) -> Curated:
    return {"name": name, "folder": folder, "tracks": [f"/music/{number}.flac" for number in numbers], **flags}


def vibe(identity: str, numbers: range | list[int]) -> Playlist:
    return {"id": identity, "name": identity, "folder": "", "tracks": [f"/music/{number}.flac" for number in numbers]}


@pytest.fixture
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Config:
    config = Config(home=tmp_path, roots=())
    seeded.style_model(config)
    seeded.analysed(config, range(36))
    config.playlists_path.write_text(json.dumps(review.UNBUILT_LIBRARY))
    monkeypatch.setattr(heads, "predict", silent)
    return config


def applied(config: Config) -> int:
    found = resort.preview(config)
    return resort.apply(config, found["token"], found["vibes"], found["merge_coherence"])


def build(config: Config) -> list[Playlist]:
    crates = [{**vibe("vibe-0", range(18)), "auto_name": True, "auto_folder": True}, {**vibe("vibe-1", range(18, 36)), "auto_name": True}]
    config.playlists_path.write_text(json.dumps({"vibes": crates, "mixes": [], "merge_coherence": 0.8, "curated_hash": fingerprint(config.curated_path)}))
    return crates


def saved_with_new_names(config: Config) -> None:
    review.save(config, [{**each, "name": f"{each['name']} mine"} for each in review.library(config)["vibes"]])


@pytest.mark.parametrize(
    ("saved", "made"),
    [
        (crate("Deep House", "House", [], auto_name=True), True),
        (crate(tools.LOOPS, tools.FOLDER, []), True),
        (crate("Techno · House · 120–128", "Techno", []), True),
        (crate("Techno · House, Techno · 120–128 (2)", "Techno", []), True),
        (crate("Celtic · 90–120", "Folk & World & Country", []), True),
        (crate("Techno · House", "Techno", []), True),
        (crate("Techno", "Techno", []), True),
        (crate("House, Techno", "Techno", []), False),
        (crate("Techno · House · 120–128", "Mine", []), False),
        (crate("Sunday · 120–128", "Techno", []), False),
        (crate("Techno · House, Techno, Celtic · 120–128", "Techno", []), False),
    ],
)
def test_tells_names_crate_gave_from_names_you_typed(saved: Curated, made: bool) -> None:
    assert resort.made_by_crate(saved, resort.old_folders(CLASSES)) is made


@pytest.mark.parametrize(
    ("old", "new", "taken"),
    [
        ([crate("Sunday", "Mine", range(10))], [vibe("vibe-0", range(20))], {0: 0}),
        ([crate("Sunday", "Mine", range(10))], [vibe("vibe-0", [*range(4), *range(20, 28)]), vibe("unsorted", range(4, 10))], {0: 0}),
        ([crate("Sunday", "Mine", range(10))], [vibe("vibe-0", [*range(3), *range(20, 47)]), vibe("unsorted", range(3, 10))], {}),
        ([crate("Sunday", "Mine", range(10))], [vibe("unsorted", range(10)), vibe("tools-0", range(10))], {}),
        ([crate("Small", "Mine", range(5)), crate("Big", "Mine", range(5, 15))], [vibe("vibe-0", range(15))], {1: 0}),
        ([crate("First", "Mine", range(5)), crate("Second", "Mine", range(5, 10))], [vibe("vibe-0", range(10))], {0: 0}),
        ([crate("Techno · 120–128", "Techno", range(4)), crate("Sunday", "Mine", range(4, 8))], [vibe("vibe-0", range(8))], {1: 0}),
    ],
)
def test_carries_a_typed_name_to_the_new_crate_most_of_its_tracks_went_to(old: list[Curated], new: list[Playlist], taken: dict[int, int]) -> None:
    assert resort.carried(old, [not resort.made_by_crate(saved, resort.old_folders(CLASSES)) for saved in old], new) == taken


def test_previews_a_fresh_sort_that_keeps_your_names_and_writes_nothing(library: Config) -> None:
    library.curated_path.write_text(json.dumps([crate("Sunday", "Mine", range(0, 36, 2)), crate("Odd ones", "Mine", [1, 3, 9, 17, 25, 29])]))
    before = sorted((path.name, path.read_bytes()) for path in library.home.iterdir() if path.is_file() and path.suffix == ".json")
    found = resort.preview(library)
    assert sorted((path.name, path.read_bytes()) for path in library.home.iterdir() if path.is_file() and path.suffix == ".json") == before
    assert [(vibe["folder"], vibe["name"], len(vibe["tracks"])) for vibe in found["vibes"]] == [
        ("Mine", "Sunday", 18), ("Techno", "Techno", 9), ("Unsorted", "Unsorted", 9)
    ]
    assert (found["before"], found["after"], found["staying"]) == ({"crates": 0, "unsorted": 0}, {"crates": 2, "unsorted": 9}, 18 / 24)
    assert (found["carried"], found["dropped"]) == ([{"name": "Sunday", "folder": "Mine", "tracks": 18}], [{"name": "Odd ones", "folder": "Mine", "tracks": 6}])
    assert found["token"] == fingerprint(library.curated_path)


@pytest.mark.parametrize(("typed", "other"), [("Fast Techno · 130–138", "Fast Techno · 124–129"), ("Fast Techno · 130–138 (2)", "Fast Techno · 124–129 (1)")])
def test_numbers_a_fresh_crate_that_reads_the_same_as_a_name_you_typed(library: Config, monkeypatch: pytest.MonkeyPatch, typed: str, other: str) -> None:
    library.curated_path.write_text(json.dumps([crate("Fast Techno", "Techno", range(12), auto_folder=True)]))
    fresh: list[Playlist] = [
        {**vibe("vibe-0", range(12)), "name": typed, "folder": "Techno", "auto_name": True, "auto_folder": True},
        {**vibe("vibe-1", range(12, 24)), "name": other, "folder": "Techno", "auto_name": True, "auto_folder": True},
    ]
    monkeypatch.setattr(propose, "vibes", lambda *_: (fresh, 0.8))
    assert [found["name"] for found in resort.preview(library)["vibes"]] == ["Fast Techno", "Fast Techno · 124–129 (2)"]


def test_keeps_an_undo_point_that_outlasts_the_save_backups(library: Config) -> None:
    old = [crate("Sunday", "Mine", range(0, 36, 2))]
    library.curated_path.write_text(json.dumps(old))
    library.playlists_path.write_text(json.dumps({"vibes": [{**vibe("curated-0", range(0, 36, 2)), "name": "Sunday"}], "mixes": [], "merge_coherence": 0.8}))
    assert applied(library) == 2
    shown = json.loads(library.playlists_path.read_text())
    assert ([vibe["id"] for vibe in shown["vibes"]], shown["curated_hash"]) == (["curated-0", "curated-1", "unsorted"], fingerprint(library.curated_path))
    for number in range(11):
        review.save(library, [{**shown["vibes"][0], "name": f"Sunday {number}"}])
    assert resort.undo_point(library) == {"made": json.loads(library.resort_path.read_text())["made"], "crates": 1, "changed": True}
    assert resort.undo(library) == 1
    assert json.loads(library.curated_path.read_text()) == old
    restored = json.loads(library.playlists_path.read_text())
    assert (restored["merge_coherence"], restored.get("curated_hash")) == (0.8, None)
    assert (resort.undo_point(library), library.resort_path.exists()) == (None, False)


def test_refuses_to_re_sort_crates_saved_since_the_preview(library: Config) -> None:
    found = resort.preview(library)
    library.curated_path.write_text("[]")
    with pytest.raises(resort.Refused, match="changed since this preview"):
        resort.apply(library, found["token"], found["vibes"], found["merge_coherence"])
    assert not library.resort_path.exists()


def test_refuses_to_re_sort_a_library_that_has_never_been_sorted(library: Config) -> None:
    library.playlists_path.unlink()
    with pytest.raises(resort.Refused, match="update your library first"):
        resort.preview(library)
    with pytest.raises(resort.Refused, match="update your library first"):
        resort.apply(library, "", [], 0.8)
    assert sorted(path.name for path in library.home.iterdir() if path.suffix == ".json") == []


def test_re_sorts_from_the_backup_of_a_broken_saved_crates_file(library: Config) -> None:
    save_json(library.curated_path, library.backups_dir, [crate("Sunday", "Mine", range(0, 36, 2))])
    save_json(library.curated_path, library.backups_dir, [crate("Sunday", "Mine", range(0, 36, 3))])
    library.curated_path.write_text("{not json")
    assert applied(library) == 2


def test_counts_the_crates_an_undo_puts_back_before_anything_is_saved(library: Config) -> None:
    built = [vibe("vibe-0", range(12)), vibe("vibe-1", range(12, 24)), vibe("vibe-2", range(24, 30)), vibe("unsorted", range(30, 36))]
    library.playlists_path.write_text(json.dumps({"vibes": built, "mixes": [], "merge_coherence": 0.8}))
    applied(library)
    made = json.loads(library.resort_path.read_text())["made"]
    assert resort.undo_point(library) == {"made": made, "crates": 3, "changed": False}


@pytest.mark.parametrize("steps", [[applied], [applied, applied], [applied, saved_with_new_names]], ids=["re-sort", "re-sort twice", "re-sort and save"])
def test_keeps_the_names_crate_gave_when_it_undoes_a_re_sort_made_before_anything_is_saved(library: Config, steps: list[Callable[[Config], object]]) -> None:
    crates = build(library)
    for step in steps:
        step(library)
    resort.undo(library)
    assert (review.library(library)["vibes"], library.curated_path.exists()) == (crates, False)


def test_keeps_the_names_crate_gave_when_it_undoes_a_re_sort_made_after_saving_no_crates(library: Config) -> None:
    save_json(library.curated_path, library.backups_dir, [])
    crates = build(library)
    applied(library)
    resort.undo(library)
    assert (review.library(library)["vibes"], library.curated_path.read_text()) == (crates, "[]")


def test_undoes_back_past_re_sorts_with_no_saves_between(library: Config) -> None:
    old = [crate("Sunday", "Mine", range(0, 36, 2))]
    library.curated_path.write_text(json.dumps(old))
    applied(library)
    applied(library)
    resort.undo(library)
    assert json.loads(library.curated_path.read_text()) == old
    with pytest.raises(resort.Refused, match="no re-sort to undo"):
        resort.undo(library)


def test_puts_tracks_added_since_a_re_sort_in_unsorted_when_it_is_undone() -> None:
    restored = resort.topped_up([vibe("curated-0", range(4)), vibe("unsorted", [4])], [vibe("curated-0", [0, 1, 2, 5]), vibe("unsorted", [6])])
    assert [(each["id"], each["tracks"]) for each in restored] == [
        ("curated-0", ["/music/0.flac", "/music/1.flac", "/music/2.flac"]), ("unsorted", ["/music/5.flac", "/music/6.flac"])
    ]


@pytest.mark.parametrize(("flags", "folder"), [({"auto_folder": True}, ("House", True)), ({}, ("Mine", False))])
def test_lets_crate_choose_the_folder_of_a_name_it_carries_when_crate_chose_it_before(flags: dict[str, bool], folder: tuple[str, bool]) -> None:
    carried = resort.named({**vibe("vibe-0", range(3)), "folder": "House", "auto_name": True}, crate("Sunday", "Mine", range(3), **flags), {})
    assert (carried["name"], carried["folder"], carried.get("auto_folder", False), carried.get("auto_name", False)) == ("Sunday", *folder, False)


@pytest.mark.parametrize(
    ("payload", "asked"),
    [
        ({"token": "", "vibes": [], "merge_coherence": 0.8}, ("", [], 0.8)),
        ({"token": "abc", "vibes": [], "merge_coherence": 1}, ("abc", [], 1.0)),
        ({"vibes": [], "merge_coherence": 0.8}, resort.SEND_PREVIEW),
        ({"token": "", "vibes": {}, "merge_coherence": 0.8}, resort.SEND_PREVIEW),
        ({"token": "", "vibes": [], "merge_coherence": True}, resort.SEND_PREVIEW),
        ({"token": "", "vibes": [vibe("vibe-0", [1])], "merge_coherence": 0.8}, ("", [vibe("vibe-0", [1])], 0.8)),
        ({"token": "", "vibes": [{"id": "vibe-0"}], "merge_coherence": 0.8}, resort.SEND_PREVIEW),
        ({"token": "", "vibes": [{**vibe("vibe-0", []), "tracks": [1]}], "merge_coherence": 0.8}, resort.SEND_PREVIEW),
        ([], resort.SEND_PREVIEW),
    ],
)
def test_takes_back_only_a_whole_preview(payload: object, asked: tuple[str, list[Playlist], float] | str) -> None:
    assert resort.request_from(payload) == asked
