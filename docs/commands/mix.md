---
title: crate mix
summary: Make a DJ mix from one dance family or a saved run.
command: mix
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

- `--start` and `--run` can't be used together.
- Quote names with a space or `&`: `--family "Drum & Bass"`.
- The command takes any length and loudness; the app limits them to 20 minutes to 6 hours and −24 to −6 LUFS.

## Examples

```console
$ crate mix --family House --minutes 90 --arc journey
$ crate mix --start rick wade 2 am detroit --arc peak
$ crate mix --family "Drum & Bass" --plan-only --seed 1
$ crate mix --run "Friday opener" --preview
```

## What it prints

Progress, then the tracklist, the checks on each transition and the mix's folder:

```text
House journey: 60 min, 18 tracks

00:00  The System – You're in My System (Atmospheric Spanish Vocal)  (2A, 122.0 → 122.4 BPM)
       ↳ bass swap, 16 bars
03:42  Rick Wade – 2 A.M Detroit (Original Mix)  (3A, 126.0 → 124.2 BPM)
       …

QA fair: -14.1 LUFS, peak -0.9 dBTP
  1. bass swap, 16 bars: good
  …
Saved in /Users/you/.crate/mixes/20261219-1402-house-journey
```

On failure it prints `Couldn't make the mix:` and the reason.

## See also

- [Make a mix](../mixes/make-a-mix.md)
- [crate mixes](mixes.md)
- [crate prepare](prepare.md)
