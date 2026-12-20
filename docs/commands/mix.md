---
title: crate mix
summary: Make a DJ mix from one dance family or a saved run.
command: mix
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

`--start` and `--run` can't be used together. Family names with a space or an ampersand need quotes, as in `--family "Drum & Bass"`. The app offers lengths from 20 to 120 minutes and loudness from −24 to −6 LUFS; the command takes any.

## Examples

A 90-minute House mix that warms up, peaks and comes back down:

```console
$ crate mix --family House --minutes 90 --arc journey
```

Open on a track you name, and stay high:

```console
$ crate mix --start rick wade 2 am detroit --arc peak
```

See the tracklist for a family without rendering it, then try another seed:

```console
$ crate mix --family "Drum & Bass" --plan-only --seed 1
```

Mix a run you saved in the app, in its own order:

```console
$ crate mix --run "Friday opener" --preview
```

## What it prints

Progress while it works, then the tracklist with each handover, the checks on every transition and the folder the mix was saved in. A shortened example:

```text
House journey: 60 min, 18 tracks

00:00  The System – You're in My System (Atmospheric Spanish Vocal)  (2A, 122.0 → 122.4 BPM)
       ↳ bass swap, 16 bars
03:42  Rick Wade – 2 A.M Detroit (Original Mix)  (3A, 126.0 → 124.2 BPM)
       ↳ bass swap, 16 bars
07:05  Times Are Ruff – Cut3  (4A, 124.0 BPM)
       …

QA fair: -14.1 LUFS, peak -0.9 dBTP
  1. bass swap, 16 bars: good
  2. bass swap, 16 bars: good
  …
Saved in /Users/you/.crate/mixes/20261219-1402-house-journey
```

If the mix can't be made, the command prints `Couldn't make the mix:` with the reason, and exits with an error.

## See also

- [Make a mix](../mixes/make-a-mix.md)
- [crate mixes](mixes.md)
- [crate prepare](prepare.md)
