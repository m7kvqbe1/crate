---
title: crate usb
summary: Export the playlists and their audio to a USB stick for Pioneer CDJ and XDJ players.
command: usb
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

- Give the stick or `--stage DIR`, not both. The stick must be the root of the volume, such as `/Volumes/MYSTICK`.
- `--dry-run`, `--backups` and `--restore` can't be combined.
- `--restore` goes after the stick. `TIME` can be the start of a backup's time, such as `20261217`, if only one backup matches.
- `--stage` skips the checks on a stick's format, and there is nothing to eject.

> [!WARNING]
> `--prune` lets a write remove as many tracks as your playlists dropped, plus any file in the stick's `Contents` folder that Crate didn't put there. Their deck cues go too. Read the dry run's `Remove:` list first. Crate never writes to a stick that holds one of your music folders.

## What it does

It writes your crates, tempo and role playlists and saved runs to the stick as a library the players read, with the audio. It needs the playlists from [crate cluster](cluster.md), and baken.

- Only what changed is written. A stopped write carries on when you run the same command again.
- FLAC and ALAC go on as AIFF unless you choose `--format mp3`. See [AIFF or MP3](../decks/aiff-or-mp3.md).
- It backs up the stick's old library to your Mac first. See [Backups](../decks/backups.md).
- It won't write while rekordbox is running.

[Writing a stick](../decks/writing-a-stick.md) is the full guide.

## Examples

```console
$ crate usb /Volumes/MYSTICK --dry-run
$ crate usb /Volumes/MYSTICK
$ crate usb /Volumes/MYSTICK --format mp3
$ crate usb --stage ~/crate-stick
```

List the backups, then put one back:

```console
$ crate usb /Volumes/MYSTICK --backups
$ crate usb /Volumes/MYSTICK --restore 20261217-104300
```

## What a dry run prints

It prints the plan and writes nothing. It exits with status 1 when it lists reasons under `Would refuse:`, and 0 otherwise.

```text
Export to /Volumes/MYSTICK (MYSTICK)
  1204 tracks: keep 1180, copy 14, convert 10, remove 2
  needs 1.6 GB, 20.3 GB free
  converts 512.0 MB in 2 batches, each cleared from your Mac once on the stick
  backs up 3.4 MB of the library to your Mac first
Remove:
  /Users/you/Music/Example Artist - Old Track.mp3
  /Users/you/Music/Another Artist - Another Old Track.flac
```

- `remove` counts tracks your playlists no longer hold, plus files in `Contents` that Crate didn't put there.
- With `--format mp3`, `convert` counts every track not yet on the stick.
- `Remove:`, `Warnings:` and `Would refuse:` appear only when they have something in them. Warnings don't stop the write. `Would refuse:` gives the reasons under [Errors](#errors).

## What a write prints

Progress goes to standard error: `planning`, `converting`, `reading the stick's waveforms` and `writing`, with a batch number when the conversions are split. Then the result:

```text
Exported 1204 tracks to /Volumes/MYSTICK: 14 copied, 10 transcoded, 1180 kept, 2 removed, 24 analysed
Kept a copy of the old library on your Mac in /Users/you/.crate/device/<stick>/backups/20261219-140212-482911
Cleared rekordbox's copy of the library: 3 files
Eject MYSTICK before unplugging it.
```

`transcoded` counts converted tracks. `analysed` counts tracks whose waveforms were worked out this time.

## What --backups and --restore print

`--backups` lists the backups newest first, with the `TIME` to give `--restore`.

`--restore` backs up the library it replaces and prints the command that undoes it. It also says when restored tracks are no longer on the stick: the deck lists them but can't play them.

## Stopping it

The first <kbd>Ctrl</kbd>+<kbd>C</kbd> finishes the conversions under way, then stops with exit status 1 and says where it stopped. The second stops it at once.

> [!WARNING]
> A stopped write can leave a track half written. Run the same command again and let it finish before you play from the stick.

## Errors

A write that can't go ahead prints `Couldn't export:` and each reason. `--backups` and `--restore` use `Couldn't list the backups:` and `Couldn't restore:`.

| Reason starts | What to do |
| --- | --- |
| `rekordbox is running` | Quit rekordbox |
| `… is not the root of a mounted volume` | Check the stick is plugged in and the path is right |
| `… is not the root of a volume: export to … instead` | Use the path it gives |
| `MYSTICK is …, and only FAT16 or FAT32 sticks work`, or `MYSTICK is HFS+` | Format the stick as MS-DOS (FAT32) |
| `MYSTICK is read-only` | Use a stick your Mac can write to |
| `MYSTICK holds your music folder …` | Copy the music off and use that folder instead, or use another stick. `--prune` doesn't override it |
| `… is inside your music folder …` | Give `--stage` a folder outside your music folders |
| `MYSTICK needs 31.2 GB but has 20.3 GB free` | Make room, or use a bigger stick. Nothing on the stick has changed |
| `there are no playlists yet` | Run [crate cluster](cluster.md) or [crate all](all.md) |
| `another export to this stick is already running` | Wait for the other write to finish |
| `converting a FLAC or ALAC file to AIFF needs up to …` | Free space on your Mac, or use `--format mp3` |
| `backing up the library on MYSTICK needs …` | Free space on your Mac |
| `this would remove 240 of the 1204 tracks on MYSTICK` | Plug in your music drive, or check the playlists. If you mean it, add `--prune` |
| `MYSTICK holds 12 files Crate didn't put there` | Move the files off, use another stick, or add `--prune` |
| `Crate needs ffmpeg` | `brew install ffmpeg`. `--backups` and `--restore` don't need it |
| `Crate needs baken to write USB sticks` | `brew install M-Igashi/tap/baken` |
| `… is the root of MYSTICK` | You gave `--stage` a stick. Leave `--stage` out |

The `--prune` guard trips when a write would remove every track on the stick, or more than a tenth and more than five.

`--restore` has its own reasons:

| Reason starts | What to do |
| --- | --- |
| `there are no backups of the library on MYSTICK yet` | Nothing to restore: Crate hasn't replaced this stick's library |
| `there's no backup of the library on MYSTICK taken at …` | Check the time with `--backups` |
| `20261217 matches 2 backups` | Give more of the time |
| `the backup taken … can't be put back` | The backup is damaged. Choose another |
| `give the stick first, then the time of a backup` | Put `--restore` after the stick |

## See also

- [Writing a stick](../decks/writing-a-stick.md)
- [Backups](../decks/backups.md)
- [AIFF or MP3](../decks/aiff-or-mp3.md)
- [Players](../decks/players.md)
- [crate grids](grids.md)
- [Recipes](recipes.md)
