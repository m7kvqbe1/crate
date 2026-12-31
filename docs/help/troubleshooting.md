---
title: Troubleshooting
summary: Find the message or symptom, then what to do. The last section shows how to read the log.
---

## Crate won't open

### macOS won't open Crate

Crate isn't notarised by Apple yet. Click **Open Anyway** in System Settings › Privacy & Security, then open Crate again. If macOS still refuses, or blocks part of Crate during setup, run this and try again:

```console
$ xattr -dr com.apple.quarantine "/Applications/Crate.app"
```

See [Open it the first time](../start/install.md#open-it-the-first-time).

### The window stays on Starting…

The first launch downloads about 1 GB, counting the megabytes as it goes. While the number climbs, leave it running. If it stalls for three minutes, Crate [gives up](#crate-went-quiet-for-3-minutes-before-it-was-ready). Quitting and reopening is safe: what has downloaded is kept.

### Crate went quiet for 3 minutes before it was ready.

The engine sent nothing new for three minutes while starting, so Crate stopped it.

1. Press <kbd>O</kbd>, or choose **Open log**, to see how far it got.
2. Check your internet connection.
3. Press <kbd>T</kbd>, or choose **Try again**. What has downloaded is kept.

![The start screen after a failed start: the problem, some advice, a box with the last lines of the log, and Try again and Open log buttons](../img/boot-failed.png "When Crate can't start")

### Crate stopped before it was ready (exit code 1).

The engine stopped while starting. The exit code may differ. Check **Last lines of the log**:

| In the last lines | What to do |
| --- | --- |
| `This library was made by a newer Crate. Update Crate to open it.` | Install the [latest release](https://github.com/m7kvqbe1/crate/releases/latest). See [Going back a version](upgrading.md#going-back-a-version) |
| `CRATE_SORT_HOME is set to …` | See [CRATE_SORT_HOME is set](#crate-sort-home-is-set-to) |
| Lines about a download or the network, during first setup | Check your connection, then press **Try again** |

Otherwise, [read the log](#the-log).

### Crate stopped unexpectedly (exit code 1).

The engine stopped while you were using Crate. The brackets may name a signal instead, such as `signal 9`. Press **Try again**.

Unsaved crate edits and any mix being made are lost. If a stick was being written, write it again before you play from it.

### Crate couldn't start a background task

Press **Try again**. If it keeps happening, quit Crate and open it again.

### uv isn't installed, or Can't find the checkout

These only appear in an app built from source. If you built it yourself, follow the advice on the screen.

## Crate stops answering

### Crate isn't answering. Is it still running?

The engine didn't reply. You may also see it as `Couldn't save.`, `Couldn't play that.`, `Couldn't look for sticks.`, `Couldn't read the library's numbers.` or `Couldn't stop the update.`, each followed by `Is Crate still running?`.

Try again. If the engine has stopped, the app returns to its start screen, where **Try again** restarts it. Otherwise quit Crate and open it again. With `crate review`, check its Terminal window is still open.

### Crate couldn't read your library

The engine returned an error, given after the colon. Quit Crate and open it again. If it comes back, [read the log](#the-log).

## Music folders

### A folder shows missing

Its drive isn't plugged in, or the folder was moved or renamed. Scan says so too, such as `312 more in folders that aren't there`. Crate keeps those tracks. Plug the drive in and update. See [Music folders](../library/music-folders.md).

### Folders Crate couldn't read, or that are empty now

`… in folders Crate couldn't read` means macOS blocked Crate from a folder. `… in folders that are empty now` means a folder that had tracks has none. Crate keeps those tracks either way. See [When a folder is unreadable or empty](../library/music-folders.md#when-a-folder-is-unreadable-or-empty).

### Can't find the folder …

The folder you're adding has gone, usually because its drive was unplugged. Plug it in and add the folder again.

### Crate can use up to 20 music folders

Remove one before adding another, or add a folder that contains several.

## Discogs

The lookup is optional and off until you turn it on. Without it, Crate still builds crates from what it hears. See [Discogs](../library/discogs.md).

| Message | What to do |
| --- | --- |
| `Discogs lookup is off: turn it on in the Library tab, or run crate discogs` | Tick **Look up styles on Discogs** on the **Library** tab, or run `crate discogs` |
| `No Discogs token yet, so 212 releases weren't looked up` | Save a token under **Discogs** on the **Library** tab, then update |
| `Couldn't reach Discogs, so 212 releases weren't looked up` | Check your connection and update later |
| `Looked up 40 of 212 releases before Discogs stopped answering: 31 found` | Update again. Crate carries on where it stopped |
| `Discogs turned down your token, so 212 releases weren't looked up` | Choose **Change** under **Discogs** and save a new token |
| `That doesn't look like a Discogs token` | Paste the token on its own, with no spaces |
| `Discogs didn't accept that token` | It wasn't saved. Copy it again from `discogs.com/settings/developers` |
| `Couldn't reach Discogs to check the token, so it was saved unchecked.` | Nothing. The next update shows whether it works |

`Discogs isn't answering, so trying again in 5 s` and `Discogs asked Crate to slow down, so waiting 15 s` are normal. Crate waits and carries on.

Releases marked `no match` aren't looked up again. `crate discogs --retry-missing` retries them: see [crate discogs](../commands/discogs.md).

## Downloading the models

### The download failed

Such as `The download failed: discogs-effnet-bsdynamic-1.onnx didn't arrive (…). Try again later.` Crate has already tried each file three times. Check your connection and choose **Download the models** again. Files that arrived are kept.

### It didn't match its checksum, so it was thrown away

The file arrived damaged, or changed on the server. Try again later.

A mix downloads `beat_this-final0.ckpt` or `htdemucs_ft-vocals-04573f0d.safetensors` if they're missing, and can fail with the same messages. Make the mix again once you're online.

## Updating the library

### A step failed with exit code 1

Such as `Scan failed with exit code 1`. Later steps show **Skipped**. The last lines of **Output** say what went wrong. Start the update again: finished tracks aren't redone.

`Analyse couldn't start: …`, or the same for another step, means the step didn't launch. Quit Crate and open it again.

### The library is already being updated

Crate runs one job at a time: one update, or one stick check or write. `A stick is being written: try again once that's done` and, on the **USB** tab, `Your library is being updated: try again once that's done` mean the same. Wait for the first job to finish.

### Library updated, but your unsaved crate changes are still showing

The screen keeps your unsaved edits over the rebuilt crates. See [Editing crates](../crates/editing.md).

### No crates yet

`No crates yet, as too few tracks sound alike` means no group was close enough to make a crate. Tempo and role playlists are still made. `No tracks to sort yet` means nothing has been analysed. See [How crates are made](../crates/how-crates-are-made.md).

## Tracks are missing or won't play

### A track isn't in any crate

Check, in order:

1. It's in a music folder, and you've updated since adding it.
2. It's `.flac`, `.mp3`, `.aiff`, `.aif`, `.wav` or `.m4a`, and its name doesn't start with `._`.
3. It isn't under **Couldn't analyse** on the **Library** tab.
4. It isn't in **Unsorted**.
5. It isn't in one of the [Tools](../crates/how-crates-are-made.md#tools) crates, such as a short intro or an acapella.

### Couldn't analyse

The **Library** tab lists these tracks under **Couldn't analyse**, with the reason. They're left out of crates, playlists and mixes. A track fails if it can't be decoded, is shorter than 10 seconds, takes over 600 seconds to analyse, or crashes the decoder twice.

Updates retry a failed track only if its file changes. To retry them all, press <kbd>R</kbd> or <kbd>F6</kbd> on the **Library** tab, or run `crate analyse --retry-errors`. See [Formats](../library/formats.md).

### Couldn't play that. Is the file still there?

The file was moved, renamed or deleted, or its drive isn't plugged in. Put it back or plug the drive in, then update.

### That file isn't in your library any more.

Crate no longer knows that file. Update the library.

### Crate can't find the ffmpeg it comes with

The app's copy of ffmpeg is missing. Download the DMG again, replace the app, then choose **Try again**. On the command line the message is `Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg`.

## Mixes

### No dance family has enough tracks to mix yet.

A family needs 40 tracks to mix. Add more music to it and update, or mix another family. See [Make a mix](../mixes/make-a-mix.md).

### The last mix failed

The pane says `The last mix failed while …:` and the reason. On the command line it's `Couldn't make the mix:`.

| Reason | What to do |
| --- | --- |
| `Can't start with …:` and `its tempo isn't steady enough to beatmatch`, `it's shorter than 64 bars` or `it couldn't be analysed` | Pick another opener |
| `Can't start with …: its file has gone` | Put the file back, or plug its drive in |
| `No House tracks left that can be mixed` | Mix another family, or add music |
| `Only 9 of 60 minutes could be planned: nothing in House follows …` | Change the opener, the arc or the seed |
| `None of the chosen House tracks can be beatmatched` | If you're mixing a run, change its tracks |
| `No track matches 'words'` | Search for the opener with other words |
| `No saved run called 'name'` | Check the run's name on the **Runs** tab |
| A model file `didn't arrive` | See [Downloading the models](#downloading-the-models) |

### Another mix is still being made. Wait for it to finish first.

Crate makes one mix at a time.

### Couldn't load this mix.

The mix's folder in `~/.crate/mixes` has gone, or its `mix.json` can't be read. If you moved the folder, put it back.

## USB sticks

The **USB** tab says why a stick can't be written. See [Writing a stick](../decks/writing-a-stick.md).

| Message | What to do |
| --- | --- |
| `No sticks plugged in.` | Plug the stick in and press <kbd>R</kbd> |
| `MYSTICK is ExFAT, and only FAT16 or FAT32 work in every player` | Erase it in Disk Utility as MS-DOS (FAT) with Master Boot Record. That deletes everything on it |
| `MYSTICK is read-only` | Use a stick your Mac can write to |
| `MYSTICK holds your music folder …` | Copy the music to another drive and use that folder instead, or use another stick. See [A stick that holds your music](../decks/writing-a-stick.md#a-stick-that-holds-your-music) |
| `Rekordbox is running: quit it first…` | Quit rekordbox, then check again |
| `MYSTICK needs 31.2 GB but has 12.0 GB free` | Make room, use a bigger stick, or pick a smaller **Sound** |
| `Backing up the library on MYSTICK needs … on your Mac…` or `Converting a FLAC or ALAC file to AIFF needs up to … on your Mac…` | Free some space on your Mac |
| `This would remove 240 of the 800 tracks on MYSTICK…` | Plug in your music's drive and check again. To remove them anyway, press <kbd>F5</kbd> |
| `MYSTICK holds 12 files Crate didn't put there…` | Move them out of the stick's `Contents` folder, or use another stick. <kbd>F5</kbd> writes anyway and removes them |
| `The MYSTICK plugged in now isn't the stick you picked…` or `MYSTICK isn't plugged in any more…` | Plug it in, press <kbd>R</kbd> and pick it again |
| `Another export to this stick is already running` | Wait for it to finish |
| `Crate can't find the baken it comes with…` | Download the DMG again and replace the app |
| `Wait until the stick has been written before ejecting it` | Wait, or choose **Stop** first |

### The stick may hold a half-written track

A write that stopped part way may leave a half-written track. Write the stick again before you play from it. Crate copies only what's missing.

### Tracks were left off

`3 tracks were left off MYSTICK.` means some tracks didn't reach the stick. The warnings below it say why. See [Writing a stick](../decks/writing-a-stick.md).

## On the deck

- **The player doesn't see the stick, or shows no Crate playlists.** Erase the stick in Disk Utility as MS-DOS (FAT) with Master Boot Record, then write it again. See [Players](../decks/players.md).
- **A newer player finds no library.** The CDJ-3000X, CDJ-1500X, XDJ-AZ, XDJ-AN, OPUS-QUAD and OMNIS-DUO need OneLibrary. Connect the stick to rekordbox 7.3 or later once after writing.
- **A track shows no BPM until it plays, and sync or quantise ignore it.** It has no beat grid. See [Beat grids](../decks/beat-grids.md).
- **Something else.** See [On the deck](../decks/on-the-deck.md).

## New versions

These only apply to a copy whose **Crate** menu has **Check for New Version…**. See [Getting a new version](upgrading.md#getting-a-new-version). Each leaves your version running, and installing [by hand](upgrading.md#by-hand) always works. The menu bar shortens them, such as `Couldn't update to 0.31.0-beta · F1 says why`: open **Help** for the full message.

| Message | What to do |
| --- | --- |
| `Couldn't check for a new version: …` | Check your connection and try again later |
| `Crate can't restart yet, because of unsaved changes.`, or `Crate won't restart for the new version yet, because of …` | Save, or let the stick write, mix or update finish, then choose **Restart to update** again |
| `Crate couldn't tell whether anything is in progress, so it won't restart yet. …` | Try again in a moment |
| `Crate is running from a disk image or another disk…` or `macOS is running Crate from a temporary copy…` | Move Crate into Applications, quit, and open it from there |
| `Couldn't download Crate 0.31.0-beta: …` or `Crate 0.31.0-beta wasn't signed with Crate's release key…` | Try again later, or install by hand |
| `Couldn't install Crate 0.31.0-beta: …` | macOS didn't let Crate replace the app, perhaps because you cancelled the password prompt. Try again, or install by hand |

If an update fails and the old app can't be put back, Crate leaves it as `Crate (previous version).app`, beside where it was or in your home folder. Drag it into Applications and rename it `Crate`, or install the DMG.

## The command line

### CRATE_SORT_HOME is set to …

Crate used to be Crate Sort. It now reads its library folder from `CRATE_HOME`, and stops while only the old variable is set.

- `…the old default, but Crate now keeps its library in ~/.crate…`: remove `CRATE_SORT_HOME` from your shell's start-up file.
- `…but Crate now reads its library folder from CRATE_HOME…`: rename it to `CRATE_HOME`.

See [Environment](../reference/environment.md).

### This library was made by a newer Crate. Update Crate to open it.

Update the app or your checkout. See [Going back a version](upgrading.md#going-back-a-version).

### Couldn't export

`crate usb` gives the same reasons as the **USB** tab. `Export stopped …. Run the same command again to carry on.` means you pressed Ctrl-C. See [crate usb](../commands/usb.md).

### There are no playlists yet: run crate cluster first

`crate export`, `crate grids` and `crate usb` need the playlists from `crate cluster` or an update in the app.

## The log

The log is `~/.crate/app.log`, or in your `CRATE_HOME` folder if you set one. Choose **Open log** on the start screen, or run:

```console
$ open ~/.crate/app.log
```

Each line has the time, the writer and the message:

```text
2026-12-15 19:30:01.123 shell  Crate 0.30.1-beta is starting
2026-12-15 19:30:01.208 shell  Starting the engine: /bin/sh /Applications/Crate.app/Contents/Resources/engine/start.sh
2026-12-15 19:30:03.512 server Review page: http://127.0.0.1:53211/  (Ctrl+C to stop)
```

`shell` lines come from the app and `server` lines from the engine. Read from the bottom: the last `server` lines before `The engine stopped (exit code 1)` usually name the problem. A Python traceback ends with the line that matters.

Past 5 MB, the log moves to `app.log.1` and a new one starts. An update's and a stick write's output are under **Output** on the **Library** and **USB** tabs instead, until the next job or until Crate quits. The `crate` command prints to Terminal and writes no log.

## See also

- [Install](../start/install.md)
- [Upgrading](upgrading.md)
- [Files](../reference/files.md)
- [Recipes](../commands/recipes.md)
