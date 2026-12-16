<p align="center"><img src="docs/logo.svg" alt="Crate" width="600"></p>

# Crate

Crate listens to your music and sorts it into crates you can browse, audition and mix from. It takes them to rekordbox, or straight onto a USB stick for a Pioneer XDJ-700 without rekordbox. It runs as a Mac app with a blue, MS-DOS-style interface you can drive from the keyboard, and as a `crate` command line.

- **Crates**: playlists of tracks that sound alike, using Discogs release styles plus the Essentia Discogs-EffNet style model.
- **Tempo playlists**: 4-BPM bands, split by energy when a band gets large, ordered by Camelot key.
- **Roles**: warm-up, peak time and closing playlists for each dance family (House, Techno, Electro & Breaks). Drive comes from the Essentia mood models (party, aggressive, relaxed) plus tempo, loudness and percussiveness; peak time is the most driving fifth, warm-up the most relaxed danceable quarter, and closing the most emotional (happy or sad) of the middle.
- **What goes next**: for any track, the tracks you could mix into: within ±6% pitch (half- and double-time count), a Camelot-compatible key, ranked by how alike they sound, with whether energy lifts, holds or drops. Press → on a track in the app and keep following suggestions to build a run (other versions of the tunes already in it are left out), or use `crate next <search>`. Save a run and it lands in the Runs tab and in rekordbox under Crate › Runs, in the order you built it; reruns never touch it.
- **Duplicates**: when the same recording exists twice (same artist and title, same length, same sound), only one copy is used, preferring lossless and then the larger file.
- **Deck notes**: every exported track carries an energy score (E1–E10) and a vocal flag in Comments, its crate in Grouping, and an energy colour, from blue (calm) to red (peak).
- **Mixes**: real DJ mixes made from your library, beatmatched, key-matched and mastered, with a tracklist and chapter markers.
- **USB sticks**: a Pioneer device library (`export.pdb`, waveforms and beat grids) written straight onto a FAT32 stick, as lossless AIFF or 320 kbps MP3.

## Install

1. Download `Crate_<version>_aarch64.dmg` from the [latest release](https://github.com/m7kvqbe1/crate/releases/latest). It needs a Mac with Apple silicon and macOS 15 or later.
2. Open the DMG and drag Crate into Applications.
3. Open Crate. It isn't signed by Apple, so the first time macOS says it can't check it for malicious software. Open System Settings › Privacy & Security, scroll down to Security and click **Open Anyway**, then open Crate again. If macOS still refuses, or blocks part of Crate while it sets up, clear the download flag in Terminal with `xattr -dr com.apple.quarantine /Applications/Crate.app` and open it again.
4. Crate uses ffmpeg to read your music. Until the app carries its own, install it with [Homebrew](https://brew.sh): `brew install ffmpeg`.
5. The first launch sets Crate up: it downloads Python and the audio analysis libraries (about 1 GB) into `~/Library/Application Support/Crate`, showing how far it's got. Later launches start straight away, and an update only downloads what changed.
6. Crate then asks for your music folders, a Discogs token (optional, but the crates come out sharper with it) and the analysis models, and builds your crates.

## Using the app

The tabs along the top open with Alt and their highlighted letter. The function keys along the bottom change with the tab: F1 lists every key, and F2 sets the clip length (15 seconds up to the full track) and auto-advance.

- **Crates, Tempo (the mix playlists), Roles and Runs**: browse and audition the playlists, move tracks between crates, and build runs with What goes next.
- **Mixes**: play finished mixes and make new ones.
- **Library**: the music folders, the Discogs token and the models, and updating the library (F5), with every step or just the ones you tick.
- **USB**: write the crates to a stick for the XDJ-700, as `crate usb` does. Pick the stick and the sound (Lossless turns FLAC and ALAC into AIFF, Smaller into 320 kbps MP3), check what a write would do (F6), write (F5), then eject (F7) before unplugging it. Every track gets a waveform, but only tracks that have been analysed for a mix get a beat grid, since the app can't run `crate prepare` yet.

Quitting the app (⌘Q, the Dock, closing its window, logging out, or F10 on the review page) asks first if you have unsaved changes, or while a stick is being written, a mix is being made or the library is updating. Quitting stops all of these along with the review server: a stick keeps the crates it had before that write, and writing to it again carries on; the next library update picks up where the last one stopped; a mix has to be made again. Files you download from the review page, such as a mix's MP3, go to your Downloads folder.

Every library update is incremental: only new or changed tracks are analysed, playlists you've saved are kept, and new tracks join the closest crate.

## Mixes

`crate mix` makes an actual DJ mix from the library:

- **Tracklist**: follows an energy arc through compatible keys and tempos. It never plays the same tune twice (other mixes, remixes and featured-artist credits of a tune count as the same tune) and keeps an artist from coming back too soon. If the crate runs out before the mix is long enough, the mix comes out shorter and `crate mix` says why; a start track that nothing can follow is refused.
- **Beatmatching**: every track is time-stretched onto one master tempo that drifts gently from track to track, at most 6% from its own tempo. Where two neighbours' keys would clash, one is pitched a semitone up or down, like nudging a turntable's pitch; planned energy boosts are left alone. Where a record's own timing wanders, or a section was edited in a few milliseconds early or late, the stretch follows its kick phrase by phrase, so the kicks stay locked. Transitions start on phrase lines.
- **Transitions**: picked per pair from each track's structure (intro, breakdowns, outro, where the bass and the vocals are). The options are bass-swap blends, long blends, drop swaps, filter sweeps, drum blends, echo outs and cuts. Where two vocals would clash, Demucs splits out the vocals so they hand over at the swap: the incoming vocal waits until the swap, and the outgoing vocal stops there.
- **Levels**: each track is levelled on its main section and trimmed to match at the handover, then the whole mix is mastered to −14 LUFS with a −1 dBTP limiter.
- **QA**: afterwards every transition is checked for kick alignment and drift (timed only where both tracks' kicks are playing, with drift read from the kick drum itself, so a percussion-only intro or hand-played congas don't read as a slipped beat), a deck mixed in well off the beat, two basslines at once (only where both tracks have one), level bumps or holes, and how steadily a beat tracker can follow the mix through the handover, and rated good, fair or poor.

A mix lands in `~/.crate/mixes/<date>-<name>/`:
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

The first mix downloads the Beat This! and Demucs models into `~/.crate/models`. Analysis is cached, so later mixes only analyse new tracks.

## rekordbox

1. Preferences → Advanced → Database → rekordbox xml → Imported Library: choose `~/.crate/rekordbox.xml`.
2. Preferences → View → Layout: tick "rekordbox xml".
3. In the sidebar, open rekordbox xml → Playlists → Crate, right-click a folder → Import Playlist.

Comments, Grouping and Colour come in with the tracks. To see them on the decks, pick them as browse columns in rekordbox's device settings before exporting to USB.

## USB stick (Pioneer XDJ-700)

`crate usb` writes the Crate playlists straight onto a USB stick as a device library the XDJ-700 can browse, without rekordbox.

```sh
uv run crate usb /Volumes/TOMDJ --dry-run   # what would be copied, transcoded, kept and removed, and the space needed
uv run crate usb /Volumes/TOMDJ             # export: AIFF for anything the deck can't play
uv run crate usb /Volumes/TOMDJ --format mp3 --no-analysis
uv run crate usb --stage ~/stick-test       # the same layout in a plain folder, to inspect
```

The app's USB tab does the same for the sticks plugged in.

- Files the deck plays as they are (CBR MP3, and 16- or 24-bit WAV and AIFF at 44.1 or 48 kHz) are copied. Everything else (FLAC, ALAC, AAC, VBR MP3, other sample rates) is transcoded to AIFF, or 320 kbps MP3 with `--format mp3`, straight onto the stick. Paths on the stick are plain ASCII.
- Waveforms are built for every track (`--no-analysis` leaves them out, along with beat grids). Beat grids come only from the mix analysis, so a track gets one once `crate prepare` or a mix has analysed it and found a steady beat.
- `export.pdb` is written last, only after the new library passes its checks; the previous one is kept in `~/.crate/device/<stick>/backups`.
- Run it again after changes: only new or changed tracks are copied, and audio Crate put there that's no longer in a playlist is removed. A track whose source is missing or can't be read, or whose new copy or analysis fails, keeps what's already on the stick. An export that would take every track off the stick, or more than a tenth of them (and more than five), is refused unless you pass `--prune` (the app's Write asks first instead). Nothing Crate didn't write is touched (`PIONEER/CDJ`, `RBFLTR.DAT`, your own files), and macOS `._` files in its folders are cleaned up.
- It refuses while rekordbox is running, on anything but the root of a FAT32, FAT16 or HFS+ stick, when there isn't room, and on a stick that already holds a rekordbox library (move its `PIONEER` folder aside first). It warns when the partition isn't the first one or isn't MBR type 0x0C, but never formats or repairs anything.
- Ctrl-C stops after the files in progress, before export.pdb is touched; run the same command again to carry on.

Before trusting it with TOMDJ, test on a **spare stick** first:

1. Note the deck's firmware version. Check the stick with `diskutil list`: partition 1 should be FAT32 with MBR type 0C. If it says 0B: `sudo fdisk -e /dev/diskN` (double-check N), then `setpid 1`, `0C`, `write`, `quit`.
2. Export 20–50 tracks: point `CRATE_HOME` at an APFS copy of `~/.crate` (`cp -cR`) whose `playlists.json` holds just a crate or two.
3. Every round: quit rekordbox, export, eject properly, power-cycle the deck, then plug in.
4. Round A, `--no-analysis`: browse the playlist tree and menus, check the song count, load and play each format (MP3, AIFF, WAV, and transcoded FLAC, ALAC and AAC).
5. Round B, with analysis: waveforms, beat grid and quantize, MP3 cue alignment, a track with no grid, setting and recalling cues, and whether play history is written back.
6. Then the full library on TOMDJ. Write down what you see at every step.

## Where things live

- `~/.crate`: your library: the database, playlists, settings, mixes, models and audio clips (override with `CRATE_HOME`). Crate moves an older `~/.crate-sort` here the first time it runs.
- `~/.crate/app.log`: what the app did and everything the engine printed. Past 5 MB it moves to `app.log.1`.
- `~/Library/Application Support/Crate`: the engine the app installed (Python, the analysis libraries and the `crate` package). Delete it to make the app set itself up again.
- Music folders other than the defaults (`~/Music/Tunes` and `~/Music/Soulseek`) are saved as `roots` in `~/.crate/settings.json`, and every command uses them.

## Command line

Everything the app does is also a `crate` command, run from a checkout with [uv](https://docs.astral.sh/uv/):

```sh
uv sync
npm --prefix ui ci && npm --prefix ui run build   # build the review page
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

Every step is incremental. After new downloads land, `uv run crate all` reruns everything (or press F5 on the app's Library tab), then `crate review` to check the new tracks. Playlists saved from the review page are kept, and new tracks join the closest one.

## Development

The repo has three parts:

- `src/crate`: the engine and the `crate` command (Python 3.12, managed with uv). `crate review` serves the review page and the API the app talks to.
- `ui`: the review page (Svelte 5 and TypeScript), built into `src/crate/web`.
- `desktop`: the Mac app (Tauri 2). `desktop/boot` is the screen shown while the engine starts, and `desktop/engine/start.sh` installs the engine on first launch and starts `crate review`.

You need uv, Node 24 and ffmpeg (`brew install uv node ffmpeg`), and Rust from [rustup](https://rustup.rs). To run the checks CI runs:

```sh
uv sync && uv run pytest                                      # engine tests
uvx ruff check --select F,I --line-length 140 src tests       # engine lint
npm --prefix ui ci && npm --prefix ui run lint && npm --prefix ui test
(cd desktop/src-tauri && cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test)
```

To build the app:

```sh
sh desktop/scripts/bundle.sh 1.2.3   # Crate.app and Crate_1.2.3_aarch64.dmg in desktop/src-tauri/target/release/bundle
sh desktop/scripts/install.sh        # build, then replace /Applications/Crate.app
```

The app carries the `crate` wheel, its pinned requirements (exported from `uv.lock`) and uv. It finds ffmpeg in Homebrew. An app built without the engine, such as `npm --prefix desktop run dev`, runs `crate review` from the checkout it was built from instead.

The icon and logo are drawn in code: `uv run --with pillow desktop/scripts/icon.py` redraws `desktop/app-icon.png` (then `npm --prefix desktop run icon`), and `cd desktop/scripts && uv run --with pillow logo.py` redraws `docs/logo.svg`.

### Releases

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `perf:`, `refactor:`, `docs:`, `test:`, `build:`, `ci:` and `chore:`, with `!` after the type for a breaking change.

- Every pull request runs CI: the engine tests and lint on Ubuntu, the UI's lint, tests and build, the app shell's format, lint and tests, and a DMG build on macOS (kept as a workflow artefact for a week).
- Every push to `main` runs the same checks, then [semantic-release](https://semantic-release.gitbook.io/) works out the next version from the commits since the last release: `fix:` and `perf:` bump the patch, `feat:` the minor and `!` the major. It builds the DMG with that version and publishes a GitHub release with notes and the DMG attached. Pushes with only other types don't release.

### Review server API

`crate review` also runs the steps and writes sticks for the desktop app. Each step runs in the background as `python -m crate <step>`, one after another, in pipeline order whatever order they're asked for:

- `POST /api/pipeline` with `{"steps": ["scan", "discogs", "analyse", "cluster", "export"]}` starts a run, or answers 409 while one is running, or with an `error` while a stick is being written or checked.
- `GET /api/pipeline` shows the run: each step's state, progress and last line of output, plus the last 400 lines of output. A step that fails skips the rest.
- `POST /api/pipeline/stop` with `{}` ends the running step and skips the rest. Stopping `crate review` with Ctrl+C or `kill` does the same.
- `GET /api/status` shows what `crate status` shows, whether there are playlists yet, and where `rekordbox.xml` is and when it was last written.

With `CRATE_PROGRESS=1` set, the steps print `@progress <share> <message>` lines as they go. With `CRATE_STOP_WITH_STDIN=1` set, they stop, with everything they started, once their standard input closes: the review server holds it open, so a step never outlives a server that crashes or is killed.

Writing to a stick runs in the review server itself, one stick at a time:

- `GET /api/usb` lists the sticks in `/Volumes`: each one's `id` (its volume's UUID where it has one, so two sticks with the same name are told apart), file system, size and free space, whether it can be written to and why not, its warnings, and roughly how many bytes of music a write needs to copy in each format, given what Crate last wrote there. It also says whether there are any crates to write yet in `playlists`, and gives the whole library's estimates, the last write and the current job.
- `POST /api/usb` with `{"target": "/Volumes/TOMDJ", "format": "aiff", "check": true}` checks what a write would do, and `"check": false` writes. Add the stick's `id` as `"stick"` to make sure it's still the one you picked: if another stick has taken its place under the same name, a write fails without touching it, and a check lists it in its plan's `problems`. The job keeps that `stick`. A check's plan names the stick it was made for in `stick` (that stick's `id`). A write that would take every track off the stick, or more than a tenth of them, is refused, and the check's plan and the refused job say how many in `dropping`; send that count as `"prune"` to write anyway, taking off at most that many tracks (if the write would now take off more, it's refused again with the new count). Both the plan and that count are dropped once the library starts updating, since they no longer hold. A finished write's job lists what went wrong with its tracks in `warnings` and counts the tracks it left off the stick in `left_off`. It answers 202 with the job, 409 while another is running, 409 with an `error` while the library is being updated, 404 for a stick that isn't plugged in and 400 for anything else wrong with the request.
- `POST /api/usb/stop` with `{}` stops a check straight away and a write after the files in progress. Stopping `crate review` stops a write the same way.
- `POST /api/usb/eject` with `{"target": "/Volumes/TOMDJ"}` ejects the stick, or answers 409 while it's being written.
