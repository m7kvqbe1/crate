# crate-sort

Groups the music in your music folders (`~/Music/Tunes` and `~/Music/Soulseek` unless you choose others) into playlists and exports them to rekordbox.

- **Crates**: playlists of tracks that sound alike, using Discogs release styles plus the Essentia Discogs-EffNet style model.
- **Mix playlists**: 4-BPM bands, split by energy when a band gets large, ordered by Camelot key.
- **Roles**: warm-up, peak time and closing playlists for each dance family (House, Techno, Electro & Breaks). Drive comes from the Essentia mood models (party, aggressive, relaxed) plus tempo, loudness and percussiveness; peak time is the most driving fifth, warm-up the most relaxed danceable quarter, and closing the most emotional (happy or sad) of the middle.
- **What goes next**: for any track, the tracks you could mix into: within ±6% pitch (half- and double-time count), a Camelot-compatible key, ranked by how alike they sound, with whether energy lifts, holds or drops. Press → on a track in the review page and keep following suggestions to build a run, or use `crate next <search>`. Save a run and it lands in the Runs tab and in rekordbox under Crate Sort › Runs, in the order you built it; reruns never touch it.
- **Duplicates**: when the same recording exists twice (same artist and title, same length, same sound), only one copy is used, preferring lossless and then the larger file.
- **Deck notes**: every exported track carries an energy score (E1–E10) and a vocal flag in Comments, its crate in Grouping, and an energy colour, from blue (calm) to red (peak).

## Usage

```sh
uv sync
uv run crate scan       # find tracks, link Soulseek downloads to their wantlist release
uv run crate discogs    # look up Discogs genres and styles per release
uv run crate analyse    # BPM, key, energy, style predictions and embeddings
uv run crate cluster    # propose crates, mix and role playlists
uv run crate review     # review and edit playlists in the browser
uv run crate export     # write rekordbox.xml
uv run crate usb /Volumes/TOMDJ   # or straight onto a USB stick for the XDJ-700
uv run crate next jamiroquai high times   # what to mix into after a track
uv run crate status
```

Every step is incremental. After new downloads land, `uv run crate all` reruns everything, then `crate review` to check the new tracks. Playlists saved from the review page are kept, and new tracks join the closest one.

State lives in `~/.crate-sort` (override with `CRATE_SORT_HOME`). Music folders other than the defaults are saved as `roots` in `~/.crate-sort/settings.json`, and every command uses them.

## Running the pipeline from the review server

`crate review` can also run the steps for the desktop app. Each runs in the background as `python -m crate_sort <step>`, one after another, in pipeline order whatever order they're asked for:

- `POST /api/pipeline` with `{"steps": ["scan", "discogs", "analyse", "cluster", "export"]}` starts a run, or answers 409 while one is running.
- `GET /api/pipeline` shows the run: each step's state, progress and last line of output, plus the last 400 lines of output. A step that fails skips the rest.
- `POST /api/pipeline/stop` with `{}` ends the running step and skips the rest. Stopping `crate review` with Ctrl+C or `kill` does the same.
- `GET /api/status` shows what `crate status` shows, whether there are playlists yet and when `rekordbox.xml` was last written.

With `CRATE_PROGRESS=1` set, the steps print `@progress <share> <message>` lines as they go. With `CRATE_STOP_WITH_STDIN=1` set, they stop, with everything they started, once their standard input closes: the review server holds it open, so a step never outlives a server that crashes or is killed.

## Desktop app

Crate Sort also comes as a Mac app that starts `crate review` and shows the review page in its own window. Building it needs Rust, Node and uv, and the first build takes a few minutes. To build it and copy it into `/Applications`, replacing any older copy:

```sh
sh desktop/scripts/install.sh
```

The app runs `crate review` from the checkout it was built from, so run the script again if the checkout moves. Quitting the app (⌘Q, closing its window, or F10 on the review page) stops the review server and any mix being made. Files you download from the review page, such as a mix's MP3, go to your Downloads folder.

The app logs what it does, and everything the review server prints, to `~/.crate-sort/app.log` (or `app.log` in `CRATE_SORT_HOME`). When the log passes 5 MB it moves to `app.log.1` and a new one starts.

## Mixes

`crate mix` makes an actual DJ mix from the library:

- **Tracklist**: follows an energy arc through compatible keys and tempos. It never plays the same tune twice (other mixes, remixes and featured-artist credits of a tune count as the same tune) and keeps an artist from coming back too soon. If the crate runs out before the mix is long enough, the mix comes out shorter and `crate mix` says why; a start track that nothing can follow is refused.
- **Beatmatching**: every track is time-stretched onto one master tempo that drifts gently from track to track, at most 6% from its own tempo. Where two neighbours' keys would clash, one is pitched a semitone up or down, like nudging a turntable's pitch; planned energy boosts are left alone. Where a record's own timing wanders, or a section was edited in a few milliseconds early or late, the stretch follows its kick phrase by phrase, so the kicks stay locked. Transitions start on phrase lines.
- **Transitions**: picked per pair from each track's structure (intro, breakdowns, outro, where the bass and the vocals are). The options are bass-swap blends, long blends, drop swaps, filter sweeps, drum blends, echo outs and cuts. Where two vocals would clash, Demucs splits out the vocals so they hand over at the swap: the incoming vocal waits until the swap, and the outgoing vocal stops there.
- **Levels**: each track is levelled on its main section and trimmed to match at the handover, then the whole mix is mastered to −14 LUFS with a −1 dBTP limiter.
- **QA**: afterwards every transition is checked for kick alignment and drift (timed only where both tracks' kicks are playing, with drift read from the kick drum itself, so a percussion-only intro or hand-played congas don't read as a slipped beat), a deck mixed in well off the beat, two basslines at once (only where both tracks have one), level bumps or holes, and how steadily a beat tracker can follow the mix through the handover, and rated good, fair or poor.

A mix lands in `~/.crate-sort/mixes/<date>-<name>/`:
- `mix.mp3`, with chapter markers;
- `mix.cue`;
- `tracklist.txt`, with timestamps and transition notes;
- `mix.json`.

The review page's Mixes tab plays finished mixes and starts new ones.

```sh
uv run crate prepare                     # analyse a family ahead of time: beat grids, structure, vocals
uv run crate mix                         # a 60-minute House journey
uv run crate mix --family Techno --minutes 90 --arc rise
uv run crate mix --start floorplan never grow old   # open with a particular track
uv run crate mix --run "Sunday"          # mix a saved run in its own order
uv run crate mix --plan-only             # just the tracklist and transitions
uv run crate mix --preview               # quicker render with a lower-quality stretch
uv run crate mixes                       # list finished mixes
```

The first mix downloads the Beat This! and Demucs models into `~/.crate-sort/models`. Analysis is cached, so later mixes only analyse new tracks.

## rekordbox

1. Preferences → Advanced → Database → rekordbox xml → Imported Library: choose `~/.crate-sort/rekordbox.xml`.
2. Preferences → View → Layout: tick "rekordbox xml".
3. In the sidebar, open rekordbox xml → Playlists → Crate Sort, right-click a folder → Import Playlist.

Comments, Grouping and Colour come in with the tracks. To see them on the decks, pick them as browse columns in rekordbox's device settings before exporting to USB.

## USB stick (Pioneer XDJ-700)

`crate usb` writes the Crate Sort playlists straight onto a USB stick as a device library the XDJ-700 can browse, without rekordbox.

```sh
uv run crate usb /Volumes/TOMDJ --dry-run   # what would be copied, transcoded, kept and removed, and the space needed
uv run crate usb /Volumes/TOMDJ             # export: AIFF for anything the deck can't play
uv run crate usb /Volumes/TOMDJ --format mp3 --no-analysis
uv run crate usb --stage ~/stick-test       # the same layout in a plain folder, to inspect
```

- Files the deck plays as they are (CBR MP3, and 16- or 24-bit WAV and AIFF at 44.1 or 48 kHz) are copied. Everything else (FLAC, ALAC, AAC, VBR MP3, other sample rates) is transcoded to AIFF, or 320 kbps MP3 with `--format mp3`, straight onto the stick. Paths on the stick are plain ASCII.
- Waveforms and beat grids are built for every track (`--no-analysis` leaves them out). Beat grids come from the mix analysis (`crate prepare`) where a track has a steady one.
- `export.pdb` is written last, only after the new library passes its checks; the previous one is kept in `~/.crate-sort/device/<stick>/backups`.
- Run it again after changes: only new or changed tracks are copied, and audio crate-sort put there that's no longer in a playlist is removed. Nothing crate-sort didn't write is touched (`PIONEER/CDJ`, `RBFLTR.DAT`, your own files), and macOS `._` files in its folders are cleaned up.
- It refuses while rekordbox is running, on anything but the root of a FAT32, FAT16 or HFS+ stick, when there isn't room, and on a stick that already holds a rekordbox library (move its `PIONEER` folder aside first). It warns when the partition isn't the first one or isn't MBR type 0x0C, but never formats or repairs anything.
- Ctrl-C stops after the files in progress; run the same command again to carry on.

Before trusting it with TOMDJ, test on a **spare stick** first:

1. Note the deck's firmware version. Check the stick with `diskutil list`: partition 1 should be FAT32 with MBR type 0C. If it says 0B: `sudo fdisk -e /dev/diskN` (double-check N), then `setpid 1`, `0C`, `write`, `quit`.
2. Export 20–50 tracks: point `CRATE_SORT_HOME` at an APFS copy of `~/.crate-sort` (`cp -cR`) whose `playlists.json` holds just a crate or two.
3. Every round: quit rekordbox, export, eject properly, power-cycle the deck, then plug in.
4. Round A, `--no-analysis`: browse the playlist tree and menus, check the song count, load and play each format (MP3, AIFF, WAV, and transcoded FLAC, ALAC and AAC).
5. Round B, with analysis: waveforms, beat grid and quantize, MP3 cue alignment, a track with no grid, setting and recalling cues, and whether play history is written back.
6. Then the full library on TOMDJ. Write down what you see at every step.
