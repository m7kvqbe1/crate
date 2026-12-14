# crate-sort

Groups the music in `~/Music/Tunes` and `~/Music/Soulseek` into playlists and exports them to rekordbox.

- **Vibe playlists**: tracks that sound alike, using Discogs release styles plus the Essentia Discogs-EffNet style model.
- **Mix playlists**: 4-BPM bands, split by energy when a band gets large, ordered by Camelot key.
- **Roles**: warm-up, peak time and closing playlists for each dance family (House, Techno, Electro & Breaks). Drive comes from the Essentia mood models (party, aggressive, relaxed) plus tempo, loudness and percussiveness; peak time is the most driving fifth, warm-up the most relaxed danceable quarter, and closing the most emotional (happy or sad) of the middle.
- **What goes next**: for any track, the tracks you could mix into: within ±6% pitch (half- and double-time count), a Camelot-compatible key, ranked by how alike they sound, with whether energy lifts, holds or drops. Press → on a track in the review page and keep following suggestions to build a run, or use `crate next <search>`. Save a run and it lands in the Runs tab and in rekordbox under Crate Sort › Runs, in the order you built it; reruns never touch it.
- **Duplicates**: when the same recording exists twice (same artist and title, same length, same sound), only one copy is used, preferring lossless and then the larger file.
- **Deck notes**: every exported track carries an energy score (E1–E10) and a vocal flag in Comments, its vibe playlist in Grouping, and an energy colour, from blue (calm) to red (peak).

## Usage

```sh
uv sync
uv run crate scan       # find tracks, link Soulseek downloads to their wantlist release
uv run crate discogs    # look up Discogs genres and styles per release
uv run crate analyse    # BPM, key, energy, style predictions and embeddings
uv run crate cluster    # propose vibe, mix and role playlists
uv run crate review     # review and edit playlists in the browser
uv run crate export     # write rekordbox.xml
uv run crate next jamiroquai high times   # what to mix into after a track
uv run crate status
```

Every step is incremental. After new downloads land, `uv run crate all` reruns everything, then `crate review` to check the new tracks. Playlists saved from the review page are kept, and new tracks join the closest one.

State lives in `~/.crate-sort` (override with `CRATE_SORT_HOME`).

## rekordbox

1. Preferences → Advanced → Database → rekordbox xml → Imported Library: choose `~/.crate-sort/rekordbox.xml`.
2. Preferences → View → Layout: tick "rekordbox xml".
3. In the sidebar, open rekordbox xml → Playlists → Crate Sort, right-click a folder → Import Playlist.

Comments, Grouping and Colour come in with the tracks. To see them on the decks, pick them as browse columns in rekordbox's device settings before exporting to USB.
