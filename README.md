<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
    <img src="docs/logo-light.svg" alt="Crate Dig" width="712">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/m7kvqbe1/cratedig/actions/workflows/release.yml"><img src="https://github.com/m7kvqbe1/cratedig/actions/workflows/release.yml/badge.svg?branch=main" alt="Release"></a>
  <img src="https://github.com/m7kvqbe1/cratedig/raw/badges/coverage-engine.svg" alt="Engine coverage">
  <img src="https://github.com/m7kvqbe1/cratedig/raw/badges/coverage-ui.svg" alt="UI coverage">
</p>

Crate Dig listens to your music and sorts it into crates you can browse, audition and mix from, then takes them to rekordbox or straight onto a USB stick for Pioneer CDJ and XDJ players. It's a Mac app with a blue, text-mode interface you can drive from the keyboard (F1 or ? lists the keys), and also a `crate` command line.

Crate Dig used to be called Crate: the command is still `crate`, and existing libraries in `~/.crate` carry on working.

- **Crates**: playlists of tracks that sound alike, which you can rename, merge and move tracks between.
- **Tempo and roles**: playlists by tempo band in key order, and warm-up, peak time and closing playlists for House, Techno, and Electro & Breaks.
- **What goes next**: the tracks that mix well after any track, so you can build a run and save it.
- **Mixes**: real DJ mixes from your library, beatmatched, key-matched and mastered, with a tracklist and chapter markers. Move one to the Bin when you're done with it.
- **rekordbox**: every playlist in a library rekordbox can import, with energy, vocal and crate notes on each track.
- **USB sticks**: your playlists written straight onto a stick Pioneer CDJ and XDJ players can read, no rekordbox needed.
- **Updates**: only new or changed tracks are analysed, and new tracks join the closest crate without undoing your edits.

## Install

Download the Crate Dig DMG from the [latest release](https://github.com/m7kvqbe1/cratedig/releases/latest), open it and drag Crate Dig into Applications. You need a Mac with Apple silicon and macOS 15 or later, and ffmpeg, which Crate Dig looks for in [Homebrew](https://brew.sh): `brew install ffmpeg`.

Crate Dig isn't notarised by Apple, so macOS won't open it the first time: click **Open Anyway** in System Settings › Privacy & Security, then open Crate Dig again. If macOS still refuses, or blocks part of Crate Dig while it sets up, run `xattr -dr com.apple.quarantine "/Applications/Crate Dig.app"` in Terminal and try again.

The first launch downloads Crate Dig's engine (Python and the audio analysis libraries, about 1 GB) into `~/Library/Application Support/Crate`, which takes a few minutes. Crate Dig then asks for your music folders, a Discogs token (optional, but the crates come out sharper with it) and the analysis models, and builds your crates. Later launches start straight away, and a new version only downloads what changed.

Your library (the database, playlists, settings, mixes, models and the app's log) lives in `~/.crate`. Crate Dig keeps your last 10 saves of crate edits and runs in `~/.crate/backups`, and puts the newest good one back if either file is ever damaged. Before a new version of Crate Dig changes the database, it saves a copy next to it as `state.db.bak-v1` (numbered by the version it came from). Once a newer Crate Dig has upgraded the database, older versions won't open it, so update Crate Dig rather than going back.

To use the crates in rekordbox, choose `~/.crate/rekordbox.xml` under Preferences › Advanced › Database › rekordbox xml (the folder is hidden, so press ⌘⇧G and paste the path), tick rekordbox xml under Preferences › View › Layout, then right-click a folder under rekordbox xml › Playlists › Crate in the sidebar and choose Import Playlist. After editing crates or runs, update the library (its Export step rewrites the file), then import again.

## USB stick (Pioneer CDJ and XDJ players)

The USB tab, or `crate usb`, writes your playlists onto a stick as a rekordbox Device Library with blue waveforms, and beat grids for the tracks analysed for a mix. Format the stick as MS-DOS (FAT32), which every player reads, with the Master Boot Record scheme.

| Players | Library they read | Waveforms they can show |
| --- | --- | --- |
| CDJ-3000, XDJ-RX3 | Device Library | Blue, RGB and 3-band |
| CDJ-2000NXS2, CDJ-TOUR1, XDJ-1000MK2, XDJ-XZ, XDJ-RX2, XDJ-RR | Device Library | Blue and RGB |
| CDJ-2000NXS, CDJ-900NXS, XDJ-1000, XDJ-700, XDJ-RX and older | Device Library | Blue |
| CDJ-3000X, CDJ-1500X, XDJ-AZ, XDJ-AN, OPUS-QUAD, OMNIS-DUO | OneLibrary only | Blue, RGB and 3-band |

Every Device Library player should read a Crate Dig stick, though only the XDJ-700 has been tried so far. OneLibrary players need one more step: connect the stick to rekordbox 7.3 or later once after writing, and rekordbox should add OneLibrary from Crate Dig's library, though that hasn't been tried yet. Crate Dig clears that copy whenever it writes a new library, so a OneLibrary player never sees an old one.

Before Crate Dig replaces the library on a stick, it keeps a copy of the old one on your Mac, in `~/.crate/device/<stick>/backups`: export.pdb, rekordbox's copy of the library and Crate Dig's record of the stick. It keeps the newest 10, plus the newest that holds rekordbox's copy. `crate usb /Volumes/TOMDJ --backups` lists them, and `crate usb /Volumes/TOMDJ --restore` puts the newest back, or `--restore <time>` the one taken then. A restore backs up the library it replaces first, so you can undo it the same way. It puts back export.pdb and exportExt.pdb but leaves rekordbox's OneLibrary copy on your Mac, so a OneLibrary player never reads an out-of-date library. It keeps Crate's current record of what's on the stick, so the next write doesn't copy tracks again, and it tells you how many tracks in the restored library aren't on the stick any more.

Crate Dig keeps its record of which files on a stick are its own on the stick too, in `PIONEER/.crate/manifest.json`, so a new Mac, or one that has lost `~/.crate`, can still update it. That needs your music in the same folders on the new Mac: if it's somewhere else, Crate can't tell the tracks on the stick are the same ones, and stops rather than remove them all. It only trusts the record while the stick's library is the one Crate last wrote there, and prefers it to an older record on your Mac, so you can update one stick from two Macs. If the library has changed since, Crate leaves the stick alone, as it does with a stick it didn't write.

## Command line

The `crate` command runs from a checkout with [uv](https://docs.astral.sh/uv/). `uv run crate --help` lists the commands with a line on each, and `uv run crate <command> --help` shows its options. Set `CRATE_HOME` to use a library other than `~/.crate`.

`.claude/skills/crate-dig/SKILL.md` is the playbook for an agent using the `crate` command: where the library lives, what each command does, building and updating crates, exporting to rekordbox or a USB stick, making mixes and keeping the user's music and sticks safe.

## Development

`src/crate` holds the engine and the `crate` command (Python 3.12), `ui` the interface (Svelte 5 and TypeScript) and `desktop` the Mac app shell (Tauri 2). You need uv, Node 24.15 or later and ffmpeg (`brew install uv node ffmpeg`), and Rust from [rustup](https://rustup.rs).

```sh
npm --prefix ui ci && npm --prefix ui run build           # build the interface into src/crate/web
uv run crate review                                       # serve it at http://127.0.0.1:8765
npm --prefix ui run dev                                   # alongside it, a hot-reloading interface at http://localhost:5173
npm --prefix desktop ci && npm --prefix desktop run dev   # the app shell, running crate review from this checkout
sh desktop/scripts/install.sh                             # build the app and replace /Applications/Crate Dig.app
```

Tests and lint:

```sh
uv run pytest && uvx ruff check --select F,I --line-length 140 src tests
npm --prefix ui run lint && npm --prefix ui test
(cd desktop/src-tauri && cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test)
```

## Releases

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/). Every merge to `main` runs CI, then [semantic-release](https://semantic-release.gitbook.io/) works out the next version from the commits (`fix:` and `perf:` bump the patch, `feat:` the minor, `!` the major) and, when there is one, builds the DMG and publishes a GitHub release with it attached.

## Licence

Crate Dig is free software under the [GNU Affero General Public License v3.0 or later](LICENSE). It builds on [Essentia](https://essentia.upf.edu/), which is AGPL-3.0, so the AGPL covers the whole app.

The IBM VGA font comes from VileR's [Ultimate Oldschool PC Font Pack](https://int10h.org/oldschool-pc-fonts/) under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), and the waveforms Crate Dig writes to USB sticks follow [baken](https://github.com/M-Igashi/baken) (MIT).

The models Crate Dig downloads stay under their owners' licences: [Essentia's](https://essentia.upf.edu/models.html), from the Music Technology Group at Universitat Pompeu Fabra, are for non-commercial use only. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) lists every model, library and font Crate Dig uses, with its licence.
