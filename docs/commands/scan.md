---
title: crate scan
summary: Find the tracks in your music folders.
command: scan
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

It scans the **Music folders** chosen in the app's Library tab. See [Music folders](../library/music-folders.md).

## What it does

- It finds `.flac`, `.mp3`, `.aiff`, `.aif`, `.wav` and `.m4a` files in each folder and below, skipping names that start with `._`.
- It reads the tags, and takes a missing artist or title from the file name.
- It groups tracks into releases for [crate discogs](discogs.md).
- It removes tracks whose files have gone, and tracks in folders you removed.
- It keeps tracks in folders that are missing, unreadable, or empty now.

It never changes, moves or renames your files.

## Examples

```console
$ crate scan
```

## What it prints

One line:

```text
Found 4,565 tracks, 3 removed
Found 587 tracks; 3,978 more in folders that aren't there
Found 587 tracks; 312 more in folders Crate couldn't read, so check System Settings › Privacy & Security
Found 587 tracks; 312 more in folders that are empty now
Found 12 tracks; 1 release linked to Discogs by their tags
```

- `removed`: files that have gone.
- `more in folders …`: tracks kept because their folder can't be reached, can't be read, or is empty now. See [Music folders](../library/music-folders.md#when-a-folder-is-unreadable-or-empty).
- `linked to Discogs by their tags`: releases whose tags carry a Discogs release, fetched directly.

`Found 0 tracks` means no music folders are chosen, or they hold no audio.

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once and keeps nothing. Run it again.

## See also

- [Music folders](../library/music-folders.md)
- [Formats](../library/formats.md)
- [crate discogs](discogs.md)
- [crate all](all.md)
