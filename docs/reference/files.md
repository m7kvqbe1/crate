---
title: Where things live
summary: Crate keeps your library in one folder, ~/.crate. The Discogs token, the Mac app's engine and the app itself are the only things it keeps anywhere else.
---

## At a glance

| What | Where |
| --- | --- |
| Your library: database, crates, runs, settings, mixes, models and the log | `~/.crate` |
| Your Discogs token | `~/.config/discogs/token` |
| The Mac app's engine | `~/Library/Application Support/Crate` |
| The Mac app | `/Applications/Crate.app`, if that's where you dragged it |

Crate never writes to your music folders. It reads your tracks where they are.

## The library folder

The library folder is `~/.crate`, in your home folder. Its name starts with a dot, so Finder hides it: press <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> in Finder and type `~/.crate` to open it. To keep the library somewhere else, set [`CRATE_HOME`](environment.md).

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
├── deck.json         what was on the Deck when you last used the app
├── app.log           the Mac app's log
└── app.log.1         the log before that
```

Not all of these exist from the start. Each appears the first time Crate has something to put in it.

### The database

`state.db` holds what Crate knows about your music: every track it has scanned, the releases and styles it looked up on Discogs, what the analysis measured, and the beats and bars found for mixing. While Crate is open you may also see `state.db-wal` and `state.db-shm` beside it. They belong to the database, so leave them alone.

Before a new version of Crate changes the database's layout, it saves a copy beside it called `state.db.bak-v1`, numbered by the layout it came from. Once a newer Crate has upgraded the database, an older Crate won't open it and says `This library was made by a newer Crate. Update Crate to open it.` [Upgrading](../help/upgrading.md) has more.

### Settings

`settings.json` holds your music folders and the app's settings. [Settings](settings.md) lists everything in it.

### Crates, edits and runs

| File | What it holds | Written when |
| --- | --- | --- |
| `playlists.json` | Your crates, and the Tempo and Roles playlists | The Cluster step of a library update runs, and when you save crate changes |
| `curated.json` | Your crates as you last saved them. The next update starts from these, so your edits survive it | You save crate changes with <kbd>F9</kbd> |
| `runs.json` | Your saved runs | You save, rename, change or delete a run, or make a mix with `crate mix --save-run` |

### Backups of your edits

Each time `curated.json` or `runs.json` is saved with something new in it, Crate keeps a numbered copy in `backups/curated` or `backups/runs`. It keeps the last 10 of each.

If Crate can't read one of the two files, it moves the damaged file aside as `curated.json.broken-` or `runs.json.broken-` followed by the date and time, and puts the newest good backup in its place.

### The rekordbox library

`rekordbox.xml` is written by the Export step of a library update, or by `crate export`. [rekordbox](../decks/rekordbox.md) shows how to import it.

### Mixes

Each mix has a folder in `mixes`, named for the date and time it was made and its name, such as `20261219-1402-house-journey`. A second mix with the same name in the same minute gets `-2` on the end.

```text
~/.crate/mixes/20261219-1402-house-journey/
├── mix.mp3         the mix
├── mix.cue         cue sheet
├── tracklist.txt   the tracklist
└── mix.json        the plan and the checks, as data
```

A mix that was planned but not rendered has only `tracklist.txt` and `mix.json`. While a mix is being made its folder also holds a small file called `.owner`. Deleting a mix in the app moves its folder to the Bin.

### USB sticks

Crate keeps a folder in `device` for every stick it has checked or written, named with the stick's volume ID, so it knows each stick again whatever it's called. A stick without a volume ID, and a staging folder written with `crate usb --stage`, get a folder named `folder-` and a short code.

| In a stick's folder | What it is |
| --- | --- |
| `sent.json` | What Crate put on the stick, so the next write only sends what changed |
| `backups/` | Copies of the library the stick held before each write or restore: the newest 10, plus the newest that includes rekordbox's own copy |
| `collection.xml` | The library handed to baken for the last write |
| `preview.xml` | The same, for the last check, or for the room check a write makes before it starts |
| `aiff/` and `analysis/` | Working space during a write: converted tracks on their way to the stick, and waveforms being reused. Both are emptied as the write goes |
| `lock` | Stops two writes to the same stick at once |
| `manifest.json` | Only for a stick an older Crate wrote before it used baken: that version's record of the stick. Crate reads it so the files that version put there still count as its own, and never writes it now |

`device/last.json` records the last write: which stick, when, how many tracks and which sound format. The USB tab shows it as "Last written to".

[Backups](../decks/backups.md) explains how to list a stick's backups and put one back.

### Models

`models` holds the files Crate analyses and mixes music with. **Download the models**, on the Welcome screen and the Library tab, fetches all 18: the 16 analysis model files, `beat_this-final0.ckpt`, which finds beats and bars, and `htdemucs_ft-vocals-04573f0d.safetensors`, which finds vocals for mixes. A step that needs a file that's missing downloads it then. [Listening](../library/listening.md) says what each is for.

While a file downloads it has a name that starts with a dot and ends in `.part`. Crate checks every finished download against a known checksum and throws away one that doesn't match.

### Audition clips

`snippets` holds the clips Crate cuts for auditioning, as MP3s. A track gets a clip the first time you play it at a given clip length, and Crate reuses it after that. With the clip length set to **Full track**, tracks that aren't MP3, FLAC or WAV get a whole-track MP3 here too, because the app can't play them as they are. When the folder passes 1 GB, Crate deletes the clips you played longest ago to bring it back under. It's a cache, so you can empty it whenever you like and Crate makes the clips again as you play.

### The Deck

`deck.json` records what was on the Deck, and how far in, so the app can put it back the next time it opens.

### The log

The Mac app writes what it does, and everything its engine prints, to `app.log`. When the file passes 5 MB, it becomes `app.log.1`, replacing the one before, and a new `app.log` starts. If the app can't start, the **Open log** button on the start-up screen opens it.

The `crate` command doesn't write a log. It prints to the terminal.

## The Discogs token

Your token is saved as one line of plain text in `~/.config/discogs/token`, outside the library folder. The app writes it when you save a token on the Welcome screen or the Library tab. You can also put it there yourself. [Discogs](../library/discogs.md) covers getting one.

## The Mac app's engine

The first time you open the Mac app it sets up its engine in `~/Library/Application Support/Crate`. The `crate` command run from a checkout doesn't use this folder.

| Folder | What it holds |
| --- | --- |
| `engine/` | The engine itself, in a folder named with a code for its version |
| `python/` | The Python the engine runs on |
| `cache/` | What was downloaded to build them |

When a new version of Crate needs a new engine, the app builds it on the next launch and then removes the old one. Deleting the whole folder is safe: the app sets it up again the next time it opens, which means downloading about 1 GB again. Your library isn't in it.

## The app

`Crate.app` holds the interface, its own ffmpeg and baken, and the installer for the engine. Nothing of yours is kept inside it, so replacing it with a newer copy leaves your library as it was.

## An older library

Crate used to keep its library in `~/.crate-sort`. If that folder exists and `~/.crate` doesn't, Crate renames it to `~/.crate` the next time it starts, and the command prints `Moved your library from ~/.crate-sort to` followed by the new path. It doesn't do this when `CRATE_HOME` is set.

## See also

- [Settings](settings.md)
- [Environment variables](environment.md)
- [Upgrading](../help/upgrading.md)
- [Uninstalling](../help/uninstalling.md)
