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

It replaces `~/.crate/rekordbox.xml`. A stopped export leaves the old file as it was. Everything goes in one `Crate` folder:

```text
Crate
├── Crates   your crates, grouped in folders by style
├── Tempo    the tempo playlists, by tempo band
├── Roles    warm-up, peak time and closing, in a folder for each family
└── Runs     your saved runs
```

`Roles` and `Runs` appear only when they have something in them. Each track has its BPM and key, and a beat grid when [crate grids](grids.md) or a mix found a steady one.

The first run downloads the vocal model into `~/.crate/models`.

Run it again whenever the crates or runs change, then import again. See [rekordbox](../decks/rekordbox.md).

## Examples

```console
$ crate cluster
$ crate export
```

## What it prints

```text
/Users/you/.crate/rekordbox.xml
Wrote 4,551 tracks in 86 playlists for rekordbox
```

## Errors

`There are no playlists yet: run crate cluster first` means you need [crate cluster](cluster.md) or [crate all](all.md) first.

## See also

- [rekordbox](../decks/rekordbox.md)
- [crate cluster](cluster.md)
- [crate grids](grids.md)
- [crate usb](usb.md)
