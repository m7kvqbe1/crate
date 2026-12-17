import unicodedata
from pathlib import Path

import pytest

from crate.device import sync
from crate.device.sync import Existing

SIDECAR_BYTES = sync.APPLE_DOUBLE + bytes(4092)


def make(root: Path, files: dict[str, bytes]) -> None:
    for stick_path, data in files.items():
        target = sync.location(root, stick_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def listing(root: Path) -> list[str]:
    return sorted(sync.stick_path(root, path) for path in root.rglob("*") if path.is_file())


def test_puts_files_in_place_through_a_temporary_copy(tmp_path: Path) -> None:
    source = tmp_path / "source.mp3"
    source.write_bytes(b"audio" * 1000)
    sync.copy(source, tmp_path / "stick/Contents/A/B/one.mp3")
    sync.put(tmp_path / "stick/PIONEER/rekordbox/export.pdb", b"first")
    sync.put(tmp_path / "stick/PIONEER/rekordbox/export.pdb", b"second")
    assert (tmp_path / "stick/Contents/A/B/one.mp3").read_bytes() == b"audio" * 1000
    assert (tmp_path / "stick/PIONEER/rekordbox/export.pdb").read_bytes() == b"second"
    assert listing(tmp_path / "stick") == ["/Contents/A/B/one.mp3", "/PIONEER/rekordbox/export.pdb"]


def test_failed_write_leaves_the_old_file_and_no_temporary_one(tmp_path: Path) -> None:
    target = tmp_path / "PIONEER/rekordbox/export.pdb"
    make(tmp_path, {"/PIONEER/rekordbox/export.pdb": b"old"})

    def broken(out: object) -> None:
        raise OSError("stick unplugged")

    with pytest.raises(OSError, match="unplugged"):
        sync.write(target, broken)
    assert target.read_bytes() == b"old"
    assert listing(tmp_path) == ["/PIONEER/rekordbox/export.pdb"]


def test_lists_what_is_already_on_the_stick_ignoring_case(tmp_path: Path) -> None:
    make(
        tmp_path,
        {
            "/Contents/DAFT PUNK/Homework/Da Funk.mp3": b"x",
            "/Contents/DAFT PUNK/Homework/._Da Funk.mp3": SIDECAR_BYTES,
            "/Contents/DAFT PUNK/Homework/.crate-sort-abc.mp3": b"x",
            "/PIONEER/USBANLZ/P016/0000875E/ANLZ0000.DAT": b"x",
            "/PIONEER/CDJ/history.dat": b"x",
            "/Music/loose.mp3": b"x",
        },
    )
    assert sync.existing(tmp_path) == Existing(
        files={
            "/contents/daft punk/homework/da funk.mp3": "/Contents/DAFT PUNK/Homework/Da Funk.mp3",
            "/pioneer/usbanlz/p016/0000875e/anlz0000.dat": "/PIONEER/USBANLZ/P016/0000875E/ANLZ0000.DAT",
        },
        folders={"/contents/daft punk": "/Contents/DAFT PUNK", "/contents/daft punk/homework": "/Contents/DAFT PUNK/Homework"},
    )


@pytest.mark.parametrize(
    ("asked", "found"),
    [
        ("/Contents/Daft Punk/Homework/Da Funk.mp3", True),
        ("/Contents/daft punk/Homework/Da Funk.mp3", False),
        ("/Contents/Daft Punk/Homework/DA FUNK.mp3", False),
        ("/Contents/Daft Punk/Homework/Missing.mp3", False),
        ("/Contents/Royksopp/Röyksopp.mp3", False),
        ("/", False),
    ],
)
def test_finds_only_exact_directory_entries(tmp_path: Path, asked: str, found: bool) -> None:
    make(
        tmp_path,
        {"/Contents/Daft Punk/Homework/Da Funk.mp3": b"x", "/Contents/Royksopp/" + unicodedata.normalize("NFD", "Röyksopp.mp3"): b"x"},
    )
    assert sync.entries(tmp_path)(unicodedata.normalize("NFC", asked)) is found


def test_finds_temporary_copies_and_apple_double_files_where_crate_writes(tmp_path: Path) -> None:
    make(
        tmp_path,
        {
            "/._Contents": SIDECAR_BYTES,
            "/._PIONEER": SIDECAR_BYTES,
            "/PIONEER/._USBANLZ": SIDECAR_BYTES,
            "/Contents/A/._B": SIDECAR_BYTES,
            "/Contents/A/B/._one.mp3": SIDECAR_BYTES,
            "/Contents/A/B/.crate-sort-x1y2.aiff": b"half a transcode",
            "/Contents/A/B/._notes.txt": b"someone's own file",
            "/PIONEER/rekordbox/.crate-sort-q.pdb": b"half a database",
            "/PIONEER/CDJ/._history.dat": SIDECAR_BYTES,
            "/Music/._loose.mp3": SIDECAR_BYTES,
            "/._Music": SIDECAR_BYTES,
        },
    )
    assert [sync.stick_path(tmp_path, path) for path in sync.leftovers(tmp_path)] == [
        "/._Contents",
        "/._PIONEER",
        "/Contents/A/._B",
        "/Contents/A/B/._one.mp3",
        "/Contents/A/B/.crate-sort-x1y2.aiff",
        "/PIONEER/._USBANLZ",
        "/PIONEER/rekordbox/.crate-sort-q.pdb",
    ]


def test_removes_files_and_the_folders_they_leave_empty(tmp_path: Path) -> None:
    make(
        tmp_path,
        {
            "/Contents/A/B/one.mp3": b"x",
            "/Contents/A/C/two.mp3": b"x",
            "/Contents/D/E/three.mp3": b"x",
            "/PIONEER/USBANLZ/P016/0000875E/ANLZ0000.DAT": b"x",
            "/PIONEER/USBANLZ/P016/0000875E/ANLZ0000.EXT": b"x",
        },
    )
    (tmp_path / "Contents/Empty").mkdir()
    removed = [
        "/Contents/A/B/one.mp3",
        "/Contents/D/E/three.mp3",
        "/Contents/Gone/four.mp3",
        "/PIONEER/USBANLZ/P016/0000875E/ANLZ0000.DAT",
        "/PIONEER/USBANLZ/P016/0000875E/ANLZ0000.EXT",
    ]
    assert sync.remove(tmp_path, removed) == [path for path in removed if "Gone" not in path]
    sync.prune(tmp_path, removed)
    assert sorted(sync.stick_path(tmp_path, path) for path in tmp_path.rglob("*")) == [
        "/Contents",
        "/Contents/A",
        "/Contents/A/C",
        "/Contents/A/C/two.mp3",
        "/Contents/Empty",
        "/PIONEER",
        "/PIONEER/USBANLZ",
    ]


def test_cleans_only_the_leftovers_it_finds(tmp_path: Path) -> None:
    make(
        tmp_path,
        {
            "/._Contents": SIDECAR_BYTES,
            "/Contents/A/B/one.mp3": b"x",
            "/Contents/A/B/._one.mp3": SIDECAR_BYTES,
            "/Contents/A/B/.crate-sort-x1y2.aiff": b"half a transcode",
            "/Contents/A/B/._notes.txt": b"someone's own file",
            "/._Music": SIDECAR_BYTES,
            "/PIONEER/.crate/manifest.json": b"{}",
            "/PIONEER/.crate/.crate-sort-x3y4.json": b"half a record",
        },
    )
    assert [sync.stick_path(tmp_path, path) for path in sync.clean(tmp_path)] == [
        "/._Contents",
        "/Contents/A/B/._one.mp3",
        "/Contents/A/B/.crate-sort-x1y2.aiff",
        "/PIONEER/.crate/.crate-sort-x3y4.json",
    ]
    assert listing(tmp_path) == ["/._Music", "/Contents/A/B/._notes.txt", "/Contents/A/B/one.mp3", "/PIONEER/.crate/manifest.json"]


def test_prunes_folders_that_hold_only_macos_sidecars(tmp_path: Path) -> None:
    make(
        tmp_path,
        {
            "/Contents/._A": SIDECAR_BYTES,
            "/Contents/A/._B": SIDECAR_BYTES,
            "/Contents/A/B/one.mp3": b"x",
            "/Contents/A/B/._one.mp3": SIDECAR_BYTES,
            "/Contents/C/two.mp3": b"x",
            "/Contents/C/._notes": b"someone's own file",
        },
    )
    removed = ["/Contents/A/B/one.mp3", "/Contents/C/two.mp3"]
    sync.remove(tmp_path, removed)
    sync.prune(tmp_path, removed)
    assert sorted(sync.stick_path(tmp_path, path) for path in tmp_path.rglob("*")) == ["/Contents", "/Contents/C", "/Contents/C/._notes"]
