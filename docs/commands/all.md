---
title: crate all
summary: Scan, look up, analyse, cluster and export in one go.
command: all
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

Each step runs with its own defaults. To retry Discogs misses or failed tracks, or to set the number of workers, run that step by itself: [crate discogs](discogs.md) `--retry-missing`, [crate analyse](analyse.md) `--retry-errors`.

## What it does

It runs five commands in this order, the same steps the app runs when it builds or updates your library:

1. [crate scan](scan.md) finds the tracks in your music folders.
2. [crate discogs](discogs.md) looks up each new release, when the Discogs lookup is on.
3. [crate analyse](analyse.md) listens to each new or changed track.
4. [crate cluster](cluster.md) builds the crates and playlists, keeping your edits.
5. [crate export](export.md) writes `rekordbox.xml`.

Only new or changed music is looked up and analysed, so running it again after adding a few tracks is much quicker than the first build.

The Discogs lookup is off until you turn it on in the app: see [Turn the lookup on and off](../library/discogs.md#turn-the-lookup-on-and-off). While it's off, `crate all` skips that step and says `Discogs lookup is off: turn it on in the Library tab, or run crate discogs`.

A missing Discogs token doesn't stop it. The Discogs step says no releases were looked up, and the other steps carry on. If a step fails with an error, the steps after it don't run.

It doesn't find beat grids for the decks or write a stick. Those are [crate grids](grids.md) and [crate usb](usb.md).

## Examples

Build the library for the first time, or bring it up to date after adding music:

```console
$ crate all
```

## What it prints

A line with `==` and the step's name before each step, then everything that step prints: its progress, and a last line that sums it up. A shortened example, with the Discogs lookup on:

```text
== scan
Found 4,565 tracks, 3 removed
== discogs
[1/48] Example Artist - Example EP: Deep House, Tech House
[2/48] Another Artist - Another Record: no match
…
Looked up 48 releases: 40 found on Discogs
== analyse
[10/54] 0.8 min elapsed, ~4 min left
…
[54/54] 4.6 min elapsed, ~0 min left
Analysed 54 tracks
== cluster
Sorted 4,551 tracks into 62 crates, 14 mix playlists and 9 role playlists
== export
/Users/you/.crate/rekordbox.xml
Wrote 4,551 tracks in 86 playlists for rekordbox
```

Each command's page explains its lines and the other forms they take.

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once, and Python prints an error trace. Releases already looked up and tracks already analysed are saved, so the next `crate all` carries on from there. A scan that was stopped part way saves nothing and starts again.

## See also

- [Updating your library](../library/updating.md)
- [Recipes](recipes.md)
- [crate status](status.md)
