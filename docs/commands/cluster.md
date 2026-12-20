---
title: crate cluster
summary: Build the crates from your analysed tracks, along with the tempo and role playlists that the Tempo and Roles tabs show.
command: cluster
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

## What it does

It takes every track that [crate analyse](analyse.md) got through and makes three kinds of playlist, replacing the ones from the last run:

- **Crates**: tracks that sound alike, named from their styles. Tracks that fit no crate go into one called Unsorted. [How crates are made](../crates/how-crates-are-made.md) explains the sorting.
- **Tempo playlists**: your tracks by tempo band, each in key order. The app shows them in the Tempo tab.
- **Role playlists**: warm-up, peak time and closing, for each dance family you have at least 40 tracks of. The app shows them in the Roles tab. [Tempo and roles](../crates/tempo-and-roles.md) covers both.

Crates you have edited in the app are kept as you left them. New tracks join the closest crate they fit, and the rest are sorted into new crates.

When your library holds the same recording more than once, only one copy is sorted, so the count can be lower than the number of tracks [crate scan](scan.md) found. Tracks that failed analysis are left out too.

The first run downloads the mood models it needs into `~/.crate/models`, and the list of styles too if it's missing.

## Examples

Rebuild the crates and playlists after analysing new music:

```console
$ crate cluster
```

## What it prints

Nothing while it works, then one line:

| Line | When |
| --- | --- |
| `Sorted 4,551 tracks into 62 crates, 14 tempo playlists and 9 role playlists` | Every track found a crate |
| `Sorted 4,551 tracks into 62 crates, 14 tempo playlists and 9 role playlists; 5 tracks left unsorted` | Five tracks went into Unsorted |
| `No crates yet, as too few tracks sound alike; made 3 tempo playlists and 1 role playlist` | There are tracks, but not enough alike to make a crate |
| `No tracks to sort yet` | No track has been analysed |

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once. The playlists from the last run stay as they were.

## See also

- [How crates are made](../crates/how-crates-are-made.md)
- [Editing crates](../crates/editing.md)
- [Tempo and roles](../crates/tempo-and-roles.md)
- [crate export](export.md)
- [crate usb](usb.md)
