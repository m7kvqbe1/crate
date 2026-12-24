import numpy as np
import pytest

from crate import copies
from crate.cluster import Track


def track(
    title: str | None,
    artist: str | None = "Velvet Orchard",
    path: str = "/music/a.flac",
    duration: float = 300,
    bpm: float = 124,
    sound: tuple[float, ...] = (1, 0),
) -> Track:
    return Track(
        path=path, artist=artist, title=title, bpm=bpm, key="8A", rms_db=-10, danceability=1, onset_rate=4, styles=(),
        activations=np.zeros(2, dtype=np.float32), embedding=np.array(sound, dtype=np.float32), duration=duration,
    )


@pytest.mark.parametrize(
    ("a", "b", "sound", "seconds", "likeness"),
    [
        (track("Night Drive"), track("Harbour Lights", artist="Marble Fox"), 0.9996, 0.8, "same audio"),
        (track("Night Drive"), track("Harbour Lights", artist="Marble Fox"), 0.9995, 1, "same audio"),
        (track("Night Drive"), track("Harbour Lights", artist="Marble Fox"), 0.9994, 0.8, None),
        (track("Night Drive"), track("Harbour Lights", artist="Marble Fox"), 0.9996, 1.2, None),
        (track("Night Drive"), track("Night Drive"), 0.96, 7.5, "same song"),
        (track("Night Drive"), track("Night Drive"), 0.95, 8, "same song"),
        (track("Night Drive"), track("Night Drive"), 0.96, 8.5, None),
        (track("Night Drive", bpm=124), track("Night Drive", bpm=124.8), 0.91, 1.4, "other master"),
        (track("Night Drive", bpm=124), track("Night Drive", bpm=125), 0.9, 1.5, "other master"),
        (track("Night Drive", bpm=124), track("Night Drive", bpm=125.5), 0.91, 1.4, None),
        (track("Night Drive"), track("Night Drive"), 0.91, 2, None),
        (track("Night Drive"), track("Night Drive"), 0.89, 1, None),
    ],
)
def test_tells_copies_of_one_recording_by_sound_length_and_tempo(
    a: Track, b: Track, sound: float, seconds: float, likeness: copies.Likeness | None
) -> None:
    assert copies.likeness(a, b, sound, seconds) == likeness


@pytest.mark.parametrize(
    ("first", "second", "likeness"),
    [
        ("Night Drive (Dub)", "Night Drive", None),
        ("Night Drive (Instrumental)", "Night Drive", None),
        ("Night Drive - Harbour Remix", "Night Drive", None),
        ("Night Drive (Extended Mix)", "Night Drive (Radio Edit)", None),
        ("Night Drive (Harbour Remix)", "Night Drive (Lantern Remix)", None),
        ("Night Drive (Harbour Remix 2)", "Night Drive (Harbour Remix 3)", None),
        ("Night Drive Part 2", "Night Drive Part 3", None),
        ("Night Drive (Original Mix)", "Night Drive", "same song"),
        ("Night Drive (2019 Remaster)", "Night Drive", "same song"),
        ("Night Drive (Harbour Remix)", "Night Drive (Harbor Remix)", "same song"),
        ("A1. Night Drive", "Night Drive", "same song"),
        ("Velvet Orchard - Night Drive", "Night Drive", "same song"),
        ("Night Drve", "Night Drive", "same song"),
        ("Harbour Lights", "Harbour Lites", "same song"),
        ("Night Drive (Sunset Mix)", "Sunset Mix", "same song"),
    ],
)
def test_matches_a_song_only_in_the_same_version(first: str, second: str, likeness: copies.Likeness | None) -> None:
    assert copies.likeness(track(first), track(second), 0.97, 3) == likeness


@pytest.mark.parametrize("title", ["Untitled", "Untitled 2", "Track 4", "B2", "07", None])
def test_needs_titles_to_call_two_tracks_one_song(title: str | None) -> None:
    assert copies.likeness(track(title), track(title), 0.97, 3) is None
    assert copies.likeness(track(title), track(title), 0.9999, 0.5) == "same audio"


@pytest.mark.parametrize(
    ("first", "second", "likeness"),
    [
        ("Velvet Orchard", "Marble Fox", None),
        ("Velvet Orchard", "Velvet Orchard feat. Marble Fox", "same song"),
        ("Velvet Orchard", "The Velvet Orchard", "same song"),
        ("Velvet Orchard", "Various Artists", "same song"),
        ("Velvet Orchard", None, "same song"),
    ],
)
def test_needs_one_artist_to_call_two_tracks_one_song(first: str | None, second: str | None, likeness: copies.Likeness | None) -> None:
    assert copies.likeness(track("Night Drive", first), track("Night Drive", second), 0.97, 3) == likeness


def test_finds_the_artist_in_the_title_of_the_other_copy() -> None:
    plain, labelled = track("Night Drive"), track("Velvet Orchard - Night Drive", artist="Lantern Records")
    assert copies.likeness(plain, labelled, 0.97, 3) == copies.likeness(labelled, plain, 0.97, 3) == "same song"


@pytest.mark.parametrize(
    ("title", "song", "extras"),
    [
        ("Night Drive", "night drive", []),
        ("The Night Drive (Original Mix)", "night drive", ["original", "mix"]),
        ("A1. Velvet Orchard - Night Drive", "night drive", []),
        ("Dıgı. Night Drive", "night drive", []),
        ("Night Drive - Harbour Remix [2019]", "night drive", ["2019", "harbour", "remix"]),
        ("Night Drive Dub", "night drive", ["dub"]),
        ("Dub", "dub", []),
        ("Nuit Électrique", "nuit electrique", []),
    ],
)
def test_splits_a_title_into_its_song_and_version(title: str, song: str, extras: list[str]) -> None:
    assert copies.split_title(title, copies.artist_names("Velvet Orchard")) == (song, extras)


def test_compares_only_tracks_within_twelve_seconds(monkeypatch: pytest.MonkeyPatch) -> None:
    tracks = [
        track("Night Drive", path="/a.flac", duration=300),
        track("Night Drive", path="/b.flac", duration=311.5),
        track("Night Drive", path="/c.flac", duration=312.5),
        track("Night Drive", path="/d.flac", duration=313, sound=(0.8, 0.6)),
    ]
    compared: list[tuple[str, str, float, float]] = []
    monkeypatch.setattr(copies, "likeness", lambda a, b, sound, seconds: compared.append((a.path, b.path, sound, seconds)))
    assert copies.groups(tracks) == []
    assert compared == [("/a.flac", "/b.flac", 1.0, 11.5), ("/b.flac", "/c.flac", 1.0, 1.0)]


def test_finds_the_same_pairs_a_chunk_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    rng = np.random.default_rng(0)
    tracks = [
        track(f"Tune {n}", path=f"/music/{n}.flac", duration=float(rng.uniform(200, 260)), sound=tuple(rng.normal(size=4) + 2))
        for n in range(40)
    ]
    embeddings = np.array([tune.embedding for tune in tracks])
    sound = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)
    expected = [
        (i, j)
        for i in range(len(tracks))
        for j in range(i + 1, len(tracks))
        if sound[i] @ sound[j] >= copies.CANDIDATE_SOUND and abs(tracks[i].duration - tracks[j].duration) <= copies.CANDIDATE_SECONDS
    ]
    monkeypatch.setattr(copies, "CHUNK", 3)
    assert len(expected) > 20
    assert sorted((i, j) for i, j, _, _ in copies.candidates(tracks)) == expected


def test_joins_a_chain_of_copies_into_one_group() -> None:
    tracks = [
        track("Night Drive", path="/music/1.mp3", duration=300),
        track("Night Drive", path="/music/2.mp3", duration=306),
        track("Night Drive", path="/music/3.mp3", duration=311),
        track("Harbour Lights", path="/music/4.mp3", duration=306, sound=(0, 1)),
    ]
    assert copies.likeness(tracks[0], tracks[2], 1.0, 11) is None
    assert [[copy.path for copy in group] for group in copies.groups(tracks)] == [["/music/1.mp3", "/music/2.mp3", "/music/3.mp3"]]


def test_finds_no_copies_in_an_empty_library() -> None:
    assert copies.groups([]) == []
