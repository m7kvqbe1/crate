---
title: crate prepare
summary: Analyse a dance family's beat grids and structure ahead of mixing.
command: prepare
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

- Without `--family`, it prepares House if you have enough House to mix, and your biggest family if not.
- A family needs at least 40 tracks. Names with a space or an ampersand need quotes, as in `--family "Drum & Bass"`.
- `--limit` takes the most driving tracks of the family first.

## What it does

Before Crate can mix a track it has to find its beats and bars, how the track is laid out, where the vocals are and how loud it is. [crate mix](mix.md) does that for each track it picks, which is what makes the first mix from a family slow. `crate prepare` does it ahead of time for every track of the family that a mix could use.

The results are kept in your library. Tracks that were analysed before, by this command, by a mix or by [crate grids](grids.md), are skipped. The beat grids it finds are also used by [crate export](export.md) and [crate usb](usb.md).

The first run downloads the beat and voice models into `~/.crate/models`, unless **Download the models** in the app already has.

## Examples

Prepare your House tracks, or your biggest family:

```console
$ crate prepare
```

Prepare the 100 most driving Techno tracks:

```console
$ crate prepare --family Techno --limit 100
```

## What it prints

A line for each step, with how far through it is:

```text
   0%  loading the library
   0%  preparing 120 of 412 House tracks
   0%  analysing 1/118
   1%  analysing 2/118
   2%  analysing 3/118
```

`preparing 120 of 412` is the number of tracks chosen, out of the tracks of that family a mix could use. `analysing` counts only the ones that still need doing. While a model downloads, the line reads `downloading the beat model` with the amount so far.

Then one line that sorts the tracks by how they came out:

```text
120 tracks: 104 ready, 9 unsteady, 5 too short, 2 unanalysable
```

| Word | What it means |
| --- | --- |
| `ready` | The track can go in a mix |
| `unsteady` | Its tempo isn't steady enough to beatmatch |
| `too short` | It is shorter than 64 bars |
| `unanalysable` | It couldn't be analysed |

Only the groups that have tracks in them are shown, biggest first.

## Errors

When the family can't be prepared, the command prints `Couldn't prepare the tracks:` with the reason, and exits with an error:

```text
Couldn't prepare the tracks: Only 3 of your tracks are Trance: a family needs 40 to mix, choose from House, Techno
```

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once. Each track is saved as it is analysed, so running it again carries on with the rest.

## See also

- [Preparing ahead](../mixes/preparing.md)
- [crate mix](mix.md)
- [crate grids](grids.md)
- [How mixing works](../mixes/how-mixing-works.md)
