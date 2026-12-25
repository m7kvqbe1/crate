---
title: crate cluster
summary: Build the crates, tempo playlists and role playlists from your analysed tracks.
command: cluster
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

## What it does

It replaces last run's playlists with:

- **Crates**: tracks that sound alike, named from their styles. Tracks that fit none go into Unsorted, and DJ tools, such as acapellas and loops, into [Tools](../crates/how-crates-are-made.md#tools). See [How crates are made](../crates/how-crates-are-made.md).
- **Tempo playlists**: tracks by tempo band, in key order, for the Tempo tab.
- **Role playlists**: warm-up, peak time and closing for each family with at least 40 tracks, for the Roles tab. See [Tempo and roles](../crates/tempo-and-roles.md).

Saved crates keep their tracks and the names you typed. New tracks join the closest crate, or make new ones. See [What a rebuild keeps](../crates/how-crates-are-made.md#what-a-rebuild-keeps).

Duplicate recordings are sorted once, and failed tracks are left out, so the count can be below `crate scan`'s. The first run downloads the mood models into `~/.crate/models`.

## Examples

```console
$ crate cluster
```

## What it prints

One line when it's done:

```text
Sorted 4,551 tracks into 62 crates, 14 tempo playlists and 9 role playlists; 5 tracks left unsorted
```

`No crates yet, as too few tracks sound alike` means too few tracks are alike to make a crate. `No tracks to sort yet` means nothing has been analysed.

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once and keeps last run's playlists.

## See also

- [How crates are made](../crates/how-crates-are-made.md)
- [Editing crates](../crates/editing.md)
- [Tempo and roles](../crates/tempo-and-roles.md)
- [crate export](export.md)
- [crate usb](usb.md)
