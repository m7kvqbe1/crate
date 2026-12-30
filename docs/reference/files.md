---
title: Where things live
summary: Crate keeps your library in ~/.crate. Only the Discogs token, the engine and the app live elsewhere.
---

## At a glance

| What | Where |
| --- | --- |
| Your library, settings, mixes, models and log | `~/.crate` |
| Your Discogs token | `~/.config/discogs/token` |
| The Mac app's engine | `~/Library/Application Support/Crate` |
| The Mac app | `/Applications/Crate.app` |

Crate never writes to your music folders.

## The library folder

`~/.crate` is hidden in Finder: press <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> and type `~/.crate`. To move it, set [`CRATE_HOME`](environment.md).

```text
~/.crate/
├── state.db          the database
├── settings.json     your music folders and settings
├── playlists.json    your crates and the Tempo and Roles playlists
├── curated.json      your crate edits
├── runs.json         your runs
├── backups/          earlier saves of curated.json and runs.json
├── rekordbox.xml     the library rekordbox imports
├── mixes/            a folder for each mix
├── device/           a folder for each USB stick
├── models/           the analysis and mixing models
├── snippets/         audition clips
├── deck.json         what was on the Deck
├── remote.json       the phones paired with the phone remote
├── app.log           the Mac app's log
└── app.log.1         the log before that
```

Each appears the first time Crate needs it.

### The database

`state.db` holds your scanned tracks, Discogs styles, analysis and beat grids. Leave `state.db-wal` and `state.db-shm` alone.

Before a new Crate changes the database layout, it saves `state.db.bak-v1`, numbered by the old layout. An older Crate then won't open it: `This library was made by a newer Crate. Update Crate to open it.` See [Upgrading](../help/upgrading.md).

### Settings

`settings.json`. See [Settings](settings.md).

### Crates, edits and runs

| File | Holds | Written when |
| --- | --- | --- |
| `playlists.json` | Your crates, and the Tempo and Roles playlists | The Cluster step runs, or you save crate changes |
| `curated.json` | Your saved crates. Updates start from these, so your edits survive | You press <kbd>F9</kbd> |
| `runs.json` | Your runs | You change a run, or run `crate mix --save-run` |

`curated.json` marks the names and folders Crate gave with `auto_name` and `auto_folder`, so a rebuild knows which it may change. Older versions of Crate ignore them, and their next save drops them.

### Backups of your edits

Crate keeps the last 10 versions of `curated.json` and `runs.json` in `backups/curated` and `backups/runs`.

`backups/resort.json` holds the crates you had before your last [re-sort](../crates/how-crates-are-made.md#re-sort-from-scratch), so you can undo it. Crate deletes it when you undo. If you'd never saved before re-sorting, Undo deletes `curated.json` too, so you're back to having no saved crates.

If one can't be read, Crate renames it `curated.json.broken-` or `runs.json.broken-` plus the date and time, and restores the newest good backup.

### The rekordbox library

`rekordbox.xml` comes from the Export step or `crate export`. See [rekordbox](../decks/rekordbox.md).

### Mixes

Each mix has a folder named for its date, time and name, such as `20261219-1402-house-journey`. A clash in the same minute adds `-2`.

```text
~/.crate/mixes/20261219-1402-house-journey/
├── mix.mp3         the mix
├── mix.cue         cue sheet
├── tracklist.txt   the tracklist
└── mix.json        the plan and the checks, as data
```

A plan-only mix has only `tracklist.txt` and `mix.json`. A mix being made also has `.owner`. Deleting a mix in the app moves its folder to the Bin.

### USB sticks

Each stick Crate has checked or written gets a folder in `device`, named by its volume ID. Sticks without one, and `crate usb --stage` folders, get `folder-` and a short code.

| File | What it is |
| --- | --- |
| `sent.json` | What's on the stick, so the next write sends only changes |
| `backups/` | The stick's library before each write or restore: the newest 10, plus the newest with rekordbox's own copy |
| `collection.xml` | What baken got for the last write |
| `preview.xml` | The same, for the last check |
| `aiff/` and `analysis/` | Working space during a write, emptied as it goes |
| `lock` | Stops two writes to one stick |
| `manifest.json` | From a Crate older than baken. Read, never written |

`device/last.json` is the last write, shown on the USB tab as "Last written to". See [Backups](../decks/backups.md).

### Models

**Download the models** fetches all 18: 16 analysis files, `beat_this-final0.ckpt` for beats and bars, and `htdemucs_ft-vocals-04573f0d.safetensors` for vocals. A missing file downloads when a step needs it. See [Listening](../library/listening.md).

Partial downloads start with a dot and end in `.part`. Downloads that fail their checksum are thrown away.

### Audition clips

`snippets` holds MP3 audition clips, made on first play at each clip length. With **Full track**, files that aren't MP3, FLAC or WAV get a whole-track MP3. Past 1 GB, the oldest-played clips go. It's a cache: empty it whenever you like.

### The Deck

`deck.json` remembers what was on the Deck and how far in.

### Paired phones

`remote.json` lists the phones paired with the [phone remote](../playing/phone-remote.md), as fingerprints of their keys rather than the keys themselves. **Forget phones** empties it.

### The log

`app.log` holds the Mac app's and engine's output. Past 5 MB it becomes `app.log.1`. **Open log** on the start-up screen opens it. The `crate` command prints to the terminal instead.

## The Discogs token

One line of plain text in `~/.config/discogs/token`. The app writes it when you save a token, or you can write it yourself. See [Discogs](../library/discogs.md).

## The Mac app's engine

Set up on first launch in `~/Library/Application Support/Crate`. Not used by the `crate` command from a checkout.

| Folder | Holds |
| --- | --- |
| `engine/` | The engine, in a folder named for its version |
| `python/` | The engine's Python |
| `cache/` | Downloads used to build them |

A new version builds a new engine on launch and removes the old one. Deleting the folder is safe but means downloading about 1 GB again.

## The app

`Crate.app` holds the interface, ffmpeg, baken and the engine installer. Nothing of yours is in it, so replacing it keeps your library.

## An older library

If `~/.crate-sort` exists and `~/.crate` doesn't, Crate renames it on start and prints `Moved your library from ~/.crate-sort to` and the new path. Not when `CRATE_HOME` is set.

## See also

- [Settings](settings.md)
- [Environment variables](environment.md)
- [Upgrading](../help/upgrading.md)
- [Uninstalling](../help/uninstalling.md)
