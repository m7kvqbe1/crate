---
title: Writing a stick
summary: The USB tab writes your crates, Tempo playlists, Roles and runs, music included, onto a USB stick that Pioneer CDJs and XDJs read directly.
---

## Before you start

- Build your crates first.
- Quit rekordbox. Crate won't write while it's running.
- Format the stick as MS-DOS (FAT32). See below.
- Check your player in [Players](players.md).

The first time, try a spare stick in the deck before your main one.

## Format the stick

Every Pioneer player reads MS-DOS (FAT32). Older players can't read exFAT, and none read Mac (APFS) sticks.

1. Open Disk Utility.
2. Choose View › Show All Devices.
3. Select the stick itself, not the volume under it.
4. Erase it as MS-DOS (FAT) with the Master Boot Record scheme.

> [!WARNING]
> Erasing a stick deletes everything on it.

Crate writes only to FAT32 or FAT16 sticks your Mac can write to. On a FAT stick laid out another way, such as with a GUID partition map, Crate writes anyway and adds a note marked `!` under **Sound**. If the note says to erase the whole stick, do the steps above.

## Write the stick

1. Plug the stick in and open the **USB** tab (<kbd>Alt</kbd>+<kbd>S</kbd>). Press <kbd>R</kbd> if it isn't listed.
2. Pick the stick with <kbd>↑</kbd> and <kbd>↓</kbd>, or click it. A stick Crate can't write to shows why under its name.
3. Under **Sound**, choose **Lossless** or **Smaller**. See [AIFF or MP3](aiff-or-mp3.md).
4. Press <kbd>F6</kbd> or <kbd>K</kbd>, or choose **Check first**. Nothing is written.
5. Press <kbd>F5</kbd> or <kbd>W</kbd>, or choose **Write to stick**, then **Write**.
6. When it's done, press <kbd>F7</kbd> or <kbd>E</kbd>, or choose **Eject**, then unplug the stick.

![The USB tab with one FAT32 stick picked, Lossless chosen under Sound, and What a write does listing the tracks to copy, convert, keep and remove](../img/usb-tab-checked.png "The USB tab after Check first")

If you have unsaved changes, the button reads **Save and write** and saves them first.

## What the check shows

**What a write does** counts the tracks to copy, convert, keep and remove, and how much of the old library Crate backs up first. **Remove from the stick** also counts files in `Contents` that Crate didn't put there. Lines marked `!` are warnings, such as tracks with no beat grid.

If something would stop the write, the reason shows above the list.

## While it writes

The tab shows each step and a progress bar. You can't update your library during a write, or write during an update.

When it finishes, the menu bar says `Written to MYSTICK. Eject it before you unplug it.` If tracks were left off, the tab lists why.

## What a write changes

- Music goes into the stick's `Contents` folder, the library into `PIONEER`.
- Only new or changed music is copied. Tracks that left your playlists are taken off.
- A track whose music can't be found stays as the last write left it.
- The old library is copied to your Mac first. See [Backups of a stick](backups.md).
- Everything else on the stick is left alone.

## When a write would take a lot off

Crate stops and asks first when a write would remove:

- every track it put on the stick, or more than a tenth of them and more than five
- files in `Contents` that Crate didn't put there, such as music copied on by hand

Removing a track also loses any cues you set for it on the deck.

### Going ahead anyway

Press <kbd>F5</kbd> again, then choose **Remove and write**. If more would go by the time Crate writes, it asks again. With `crate usb`, add `--prune`.

> [!WARNING]
> **Remove and write** deletes those tracks and files from the stick. The backup holds the library, not the music.

## A stick that holds your music

Crate won't write to a stick that holds one of your music folders, because a write could remove that music. Nothing overrides this.

To use that music, copy it to your Mac or another drive, swap the folders in [Music folders](../library/music-folders.md), and update your library. Or use another stick.

## When Crate won't write

The reason shows under the buttons or under the stick's name.

| Message starts | What to do |
| --- | --- |
| `Rekordbox is running` | Quit rekordbox |
| `MYSTICK is HFS+` or `MYSTICK is ExFAT` | [Format the stick](#format-the-stick) |
| `MYSTICK is read-only` | Use a stick your Mac can write to |
| `MYSTICK holds your music folder` | See [A stick that holds your music](#a-stick-that-holds-your-music) |
| `MYSTICK needs 31.2 GB but has 28.4 GB free` | Choose **Smaller**, free space on the stick, or use a bigger one |
| `Converting a FLAC or ALAC file to AIFF needs` or `Backing up the library on MYSTICK needs` | Free space on your Mac |
| `Couldn't back up the library` | Fix what the brackets name. The stick is unchanged |
| `The MYSTICK plugged in now isn't the stick you picked` or `That stick isn't plugged in` | Plug it in, press <kbd>R</kbd> and pick it again |
| `A stick is already being written` or `Another export to this stick` | Wait for that write to finish |
| `Your library is being updated` | Wait for the update to finish |
| `Crate can't find the baken` or `the ffmpeg` | [Install](../start/install.md) Crate again |
| `Baken couldn't plan the export` | Read the reason, and **Output** for more |
| `Baken couldn't write MYSTICK` | Write the stick again before you play from it |

`crate usb` prints the same reasons after `Couldn't export:`. [crate usb](../commands/usb.md) has the ones only the command line gives.

## Stop a write

Press <kbd>F8</kbd>, or choose **Stop**. Quitting Crate asks first, then stops the write the same way.

Write the stick again to carry on. Music already on it isn't copied again.

> [!WARNING]
> A stopped or failed write can leave a half-written track. Write the stick again before you play from it.

## Eject

Press <kbd>F7</kbd> or <kbd>E</kbd>, or choose **Eject**. Unplug the stick when the menu bar says `Ejected MYSTICK. You can unplug it now.`

## From the command line

```console
$ crate usb /Volumes/MYSTICK --dry-run
$ crate usb /Volumes/MYSTICK
```

`--dry-run` writes nothing. Eject the stick in Finder. [crate usb](../commands/usb.md) has every option.

## See also

- [Players](players.md)
- [AIFF or MP3](aiff-or-mp3.md)
- [Backups of a stick](backups.md)
- [On the deck](on-the-deck.md)
- [crate usb](../commands/usb.md)
