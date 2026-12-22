---
title: crate prepare
summary: Analyse a dance family's beat grids and structure ahead of mixing.
command: prepare
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

- A family needs at least 40 tracks.
- Quote names with a space or `&`: `--family "Drum & Bass"`.

## What it does

A mix has to analyse each track's beats, bars, layout, vocals and loudness, which makes the first mix from a family slow. This does it ahead for every track in the family a mix could use.

Tracks already done by a mix or [crate grids](grids.md) are skipped. [crate export](export.md) and [crate usb](usb.md) use the beat grids too. The first run downloads the beat and voice models, unless **Download the models** in the app already has.

## Examples

```console
$ crate prepare
$ crate prepare --family Techno --limit 100
```

## What it prints

Progress, then how the tracks came out:

```text
   0%  preparing 120 of 412 House tracks
   1%  analysing 2/118
…
120 tracks: 104 ready, 9 unsteady, 5 too short, 2 unanalysable
```

| Word | Means |
| --- | --- |
| `ready` | Can go in a mix |
| `unsteady` | Tempo too unsteady to beatmatch |
| `too short` | Under 64 bars |
| `unanalysable` | Couldn't be analysed |

## Errors

```text
Couldn't prepare the tracks: Only 3 of your tracks are Trance: a family needs 40 to mix, choose from House, Techno
```

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once. Run it again to carry on.

## See also

- [Preparing ahead](../mixes/preparing.md)
- [crate mix](mix.md)
- [crate grids](grids.md)
- [How mixing works](../mixes/how-mixing-works.md)
