---
title: crate export
summary: Write the playlists to rekordbox.xml.
command: export
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

## What it does

It writes `~/.crate/rekordbox.xml`, replacing the one from last time. The new file is written beside the old one and only takes its place once it is whole, so an export that stops part way leaves last time's file as it was. The file holds everything [crate cluster](cluster.md) made, plus the runs you have saved, in one folder called `Crate`:

```text
Crate
├── Crates   your crates, grouped in folders by style
├── Tempo    the tempo playlists, by tempo band
├── Roles    warm-up, peak time and closing, in a folder for each family
└── Runs     your saved runs
```

`Roles` and `Runs` are left out when there are none. Every track in any of those playlists is written once, with its BPM and key, and with a beat grid when [crate grids](grids.md) or a mix has found a steady one for it.

The first run downloads the model Crate uses to mark vocal tracks, into `~/.crate/models`, and the list of styles too if it's missing.

Run it again whenever the crates or runs change, then import again in rekordbox. [rekordbox](../decks/rekordbox.md) has the steps.

## Examples

Write the file after rebuilding the crates:

```console
$ crate cluster
$ crate export
```

## What it prints

The path of the file, then one line that sums it up:

```text
/Users/you/.crate/rekordbox.xml
Wrote 4,551 tracks in 86 playlists for rekordbox
```

The playlist count is the crates, tempo playlists, role playlists and runs added together.

## Errors

It needs the playlists `crate cluster` makes. If that hasn't run yet, it writes nothing and ends with `There are no playlists yet: run crate cluster first`. Run `crate cluster`, or [crate all](all.md), first.

## See also

- [rekordbox](../decks/rekordbox.md)
- [crate cluster](cluster.md)
- [crate grids](grids.md)
- [crate usb](usb.md)
