---
title: Backups of a stick
summary: Before Crate replaces the library on a stick, it keeps a copy of the old one on your Mac. crate usb lists those copies and puts one back.
---

## What Crate keeps

Each time Crate is about to replace the library on a stick, it first copies the old one to your Mac. That happens on every write to a stick that already has a library, whoever wrote it, and on every restore.

A backup holds the library files from the stick's `PIONEER/rekordbox` folder:

- `export.pdb`, the Device Library that players read.
- rekordbox's copy of the library, if rekordbox has ever added one: `exportExt.pdb`, `exportLibrary.db` and `exportSyncCore.db`.

It doesn't hold the music or the waveforms.

> [!WARNING]
> A backup can bring back a stick's playlists, but not tracks a later write took off. Those have to be written to the stick again.

## Where they are

```text
~/.crate/device/<stick>/backups/
├── 20261217-104300-118204/
│   ├── export.pdb
│   └── exportLibrary.db
└── 20261219-140212-482913/
    └── export.pdb
```

`<stick>` is the ID macOS gives the stick's volume, so each stick has its own backups, even when two sticks share a name. Each backup is a folder named for the moment it was taken: the date, the time, then a fraction of a second.

Crate keeps the newest 10 backups of each stick, plus the newest one that holds rekordbox's copy.

A backup needs room on your Mac. If there isn't enough, Crate won't write, and says `Backing up the library on MYSTICK needs 4.2 MB on your Mac, but it has 1.0 MB free`. If the copy fails for another reason, the write stops before it changes the stick: `Couldn't back up the library on MYSTICK to your Mac (…), so it was left as it was`.

## In the app

The **USB** tab takes the backups but doesn't list or restore them.

- **Check first** shows **Back up the old library** with the size that will be copied.
- The confirmation before a write says `It keeps a copy of the old library, rekordbox's copy included, on your Mac.`
- After a write, **Output** says where it went: `Kept a copy of the old library on your Mac in …`

To see the backups or put one back, use `crate usb`. [Getting the command](../commands/getting-the-command.md) says how to run it.

## List the backups

Plug the stick in, then:

```console
$ crate usb /Volumes/MYSTICK --backups
Backups of the library on MYSTICK, newest first, kept in /Users/you/.crate/device/6E5F-1A2B/backups:
  20261219-140212-482913  19 Dec 2026 14:02:12     1.9 MB  export.pdb
  20261217-104300-118204  17 Dec 2026 10:43:00     2.4 MB  export.pdb, rekordbox's OneLibrary copy
Put one back with crate usb /Volumes/MYSTICK --restore TIME, or leave out TIME for the newest.
```

Each line gives the backup's time as you'd type it, the same time written out, its size and what it holds. Listing works while rekordbox is open.

Before the first backup it says `There are no backups of the library on MYSTICK yet: Crate takes one each time it replaces the library.`

## Put one back

Quit rekordbox first. To put the newest backup back:

```console
$ crate usb /Volumes/MYSTICK --restore
```

To put back an older one, give its time as the list shows it. The stick comes first, then `--restore`:

```console
$ crate usb /Volumes/MYSTICK --restore 20261217-104300-118204
```

The start of the time is enough when only one backup matches it, such as `--restore 20261217`.

```text
Restored the library on MYSTICK from the backup taken 17 Dec 2026 10:43:00
Kept the library it replaced on your Mac in /Users/you/.crate/device/6E5F-1A2B/backups/20261219-151530-907115: crate usb /Volumes/MYSTICK --restore 20261219-151530-907115 puts it back
rekordbox's OneLibrary copy stays on your Mac in /Users/you/.crate/device/6E5F-1A2B/backups/20261217-104300-118204, so a OneLibrary player can't read an out-of-date library
3 of the 842 tracks in the restored library aren't on MYSTICK any more, so the deck will list them but can't play them
Eject MYSTICK before unplugging it.
```

## What a restore does

1. It backs up the library that's on the stick now, so you can undo the restore the same way. The second line of the output gives the command.
2. It takes rekordbox's copy of the library off the stick.
3. It puts back `export.pdb`, and `exportExt.pdb` if the backup has one.
4. It counts the tracks in the restored library whose music is no longer on the stick, and tells you.

## What a restore doesn't do

- It doesn't put music back. Tracks that were taken off since the backup stay off. The deck lists them but can't play them.
- It doesn't put rekordbox's OneLibrary copy back. That stays in the backup on your Mac, so a OneLibrary player can't read an out-of-date library. For those players, see [Players](players.md#onelibrary-players).
- It doesn't change your crates. The next write from Crate builds the stick's library from your playlists as they are now, and backs up the restored one first.

## If it won't restore

`crate usb` prints `Couldn't restore:` and the reason. Nothing on the stick is changed.

| Message | What to do |
| --- | --- |
| `rekordbox is running: quit it first, because it rewrites any device library it can see` | Quit rekordbox |
| `there are no backups of the library on MYSTICK yet` | Nothing has been replaced on this stick, so there's nothing to put back |
| `there's no backup of the library on MYSTICK taken at 2025: --backups lists them` | Check the time against the list |
| `2026 matches 2 backups of the library on MYSTICK: give more of the time, as --backups lists it` | Type more of the time |
| `the backup taken 17 Dec 2026 10:43:00 can't be put back: …` | That backup is damaged or has no `export.pdb`. Choose another |
| `backing up the library on MYSTICK needs 4.2 MB on your Mac, but it has 1.0 MB free` | Free some space on your Mac |
| `another export to this stick is already running` | Wait for the write to finish |
| `give the stick first, then the time of a backup as --backups lists it, for example 20261217-104300` | Put the stick's path before `--restore` |

A stick that Crate can't write to can't be restored either. [Writing a stick](writing-a-stick.md#when-crate-won-t-write) lists those reasons.

## See also

- [Writing a stick](writing-a-stick.md)
- [Players](players.md)
- [crate usb](../commands/usb.md)
- [Where things live](../reference/files.md)
