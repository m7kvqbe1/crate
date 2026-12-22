---
title: Backups of a stick
summary: Before Crate replaces a stick's library, it keeps a copy of the old one on your Mac, and crate usb can put it back.
---

## What Crate keeps

Every write to a stick that already has a library, and every restore, backs up the stick's `PIONEER/rekordbox` library files first: `export.pdb`, plus rekordbox's OneLibrary copy if there is one.

> [!WARNING]
> A backup holds the library, not the music. It can bring back playlists, but not tracks a later write took off.

## Where they are

```text
~/.crate/device/<stick>/backups/
├── 20261217-104300-118204/
└── 20261219-140212-482913/
```

`<stick>` is the volume's ID, so two sticks with the same name keep separate backups. Crate keeps the newest 10 per stick, plus the newest that holds rekordbox's copy.

If your Mac lacks the room, or the copy fails, Crate doesn't write and the stick is unchanged.

## In the app

The **USB** tab takes backups but can't list or restore them. Use `crate usb` for that. See [Getting the command](../commands/getting-the-command.md).

## List the backups

```console
$ crate usb /Volumes/MYSTICK --backups
Backups of the library on MYSTICK, newest first, kept in /Users/you/.crate/device/6E5F-1A2B/backups:
  20261219-140212-482913  19 Dec 2026 14:02:12     1.9 MB  export.pdb
  20261217-104300-118204  17 Dec 2026 10:43:00     2.4 MB  export.pdb, rekordbox's OneLibrary copy
```

## Put one back

Quit rekordbox, then put back the newest backup, or give a time from the list:

```console
$ crate usb /Volumes/MYSTICK --restore
$ crate usb /Volumes/MYSTICK --restore 20261217-104300-118204
```

The start of the time is enough when only one backup matches, such as `--restore 20261217`.

## What a restore does

1. Backs up the current library, so you can undo the restore. The output gives the command.
2. Takes rekordbox's OneLibrary copy off the stick.
3. Puts back `export.pdb`, and `exportExt.pdb` if the backup has one.
4. Tells you how many restored tracks are no longer on the stick.

## What a restore doesn't do

- It doesn't put music back. The deck lists missing tracks but can't play them.
- It doesn't put the OneLibrary copy back. See [Players](players.md#onelibrary-players).
- It doesn't change your crates. The next write rebuilds the library from them.

## If it won't restore

`crate usb` prints `Couldn't restore:` and the reason. The stick is unchanged.

| Message starts | What to do |
| --- | --- |
| `rekordbox is running` | Quit rekordbox |
| `there are no backups` | There's nothing to put back yet |
| `there's no backup of the library on MYSTICK taken at` | Check the time against `--backups` |
| `2026 matches 2 backups` | Type more of the time |
| `the backup taken … can't be put back` | That backup is damaged. Choose another |
| `backing up the library on MYSTICK needs` | Free space on your Mac |
| `another export to this stick is already running` | Wait for the write to finish |
| `give the stick first` | Put the stick's path before `--restore` |

A stick Crate can't write to can't be restored either. See [When Crate won't write](writing-a-stick.md#when-crate-won-t-write).

## See also

- [Writing a stick](writing-a-stick.md)
- [Players](players.md)
- [crate usb](../commands/usb.md)
- [Where things live](../reference/files.md)
