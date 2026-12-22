---
title: crate all
summary: Scan, look up, analyse, cluster and export in one go.
command: all
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

Each step uses its defaults. For options such as `--retry-missing` or `--retry-errors`, run that step on its own.

## What it does

It runs the same steps as an update in the app:

1. [crate scan](scan.md)
2. [crate discogs](discogs.md), when the Discogs lookup is on
3. [crate analyse](analyse.md)
4. [crate cluster](cluster.md), keeping your edits
5. [crate export](export.md)

Only new or changed music is looked up and analysed, so later runs are quick.

- The Discogs lookup is off until you [turn it on](../library/discogs.md#turn-the-lookup-on-and-off) in the app. While it's off, the step is skipped with `Discogs lookup is off`.
- A missing Discogs token doesn't stop the other steps. A step that fails with an error does.
- Beat grids and sticks are separate: [crate grids](grids.md) and [crate usb](usb.md).

## Examples

```console
$ crate all
```

## What it prints

Each step's name after `==`, then that step's own output. A shortened example:

```text
== scan
Found 4,565 tracks, 3 removed
== discogs
[1/48] Example Artist - Example EP: Deep House, Tech House
…
Looked up 48 releases: 40 found on Discogs
== analyse
[10/54] 0.8 min elapsed, ~4 min left
…
Analysed 54 tracks
== cluster
Sorted 4,551 tracks into 62 crates, 14 tempo playlists and 9 role playlists
== export
/Users/you/.crate/rekordbox.xml
Wrote 4,551 tracks in 86 playlists for rekordbox
```

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once. Lookups and analysis done so far are kept. A stopped scan keeps nothing.

## See also

- [Updating your library](../library/updating.md)
- [Recipes](recipes.md)
- [crate status](status.md)
