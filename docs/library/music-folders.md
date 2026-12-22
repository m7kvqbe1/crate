---
title: Music folders
summary: Tell Crate where your music is. It reads every folder inside each one, and nothing else.
---

## Where the list is

On the **Library** tab (<kbd>Alt</kbd>+<kbd>L</kbd>), under **Music folders**. Hold the pointer over a cut-short path to see all of it.

| Beside the folder | Meaning |
| --- | --- |
| A number | Tracks in your library from this folder |
| `not scanned yet` | Your library is still empty |
| `missing` | Crate can't find it, usually because its drive isn't plugged in |

![The left of the Library tab: counts of tracks and releases, then the Music folders list with two folders and their track counts, and a third marked missing](../img/library-music-folders.png "One folder missing")

## Add a folder

1. Press <kbd>A</kbd>, or choose **Add a folder…**.
2. Pick the folder. Cancelling changes nothing. The chooser closes itself after five minutes.
3. [Update the library](updating.md) to scan it.

- You can have 1 to 20 folders.
- A folder must exist when you add it, and can't be added twice.
- A folder inside one already on the list adds nothing. To swap a folder for the one that holds it, add the bigger one, then remove the smaller.

Folders are set only here and on the Welcome screen. The `crate` command uses the same list.

## Remove a folder

Choose the **✕** beside it. You can't remove the last folder: add another first.

Your files aren't touched. The next update takes the folder's tracks out of your library.

> [!WARNING]
> After that update, its tracks leave your crates and their analysis is lost. Adding the folder back means analysing it all again.

## When a drive isn't plugged in

A `missing` folder's tracks stay in your library and your crates, with their analysis. The scan says `3,978 more in folders that aren't there`, and playing one says `Couldn't play that`. Plug the drive in and update again.

Crate can't tell an unplugged drive from a deleted or renamed folder. To clear the tracks, remove the folder and update.

## When a folder is unreadable or empty

The scan also keeps tracks, with their analysis, in these cases:

| The scan says | What to do |
| --- | --- |
| `312 more in folders Crate couldn't read, so check System Settings › Privacy & Security` | In System Settings › Privacy & Security › Files and Folders, allow Crate (or Terminal, for the `crate` command), then update again |
| `312 more in folders that are empty now` | The drive probably came back under another name, such as `MUSIC 1`. Check in Finder, then update again. If you emptied it on purpose, remove the folder and update |

## Files that change, move or go

Crate knows a track by its path, and notices changes by the file's modified time. At the next update:

| You | The update |
| --- | --- |
| Add a file | Looks it up, analyses it and puts it in a crate |
| Delete a file | Takes it out of your library and crates |
| Replace a file under the same name | Analyses it again. It keeps its place in your saved crates |
| Change its tags | Reads them. Analyses it again if the modified time changed |
| Move or rename a file or folder | Treats it as a new track: analysed again and placed afresh |

Emptying a whole music folder counts as [an empty folder](#when-a-folder-is-unreadable-or-empty), not deletion.

## Where the list is kept

In `roots` in `~/.crate/settings.json`. See [Settings](../reference/settings.md).

## See also

- [Update your library](updating.md)
- [File formats](formats.md)
- [First launch](../start/first-launch.md)
