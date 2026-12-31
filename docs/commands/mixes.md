---
title: crate mixes
summary: List the mixes made so far.
command: mixes
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

## What it does

It lists every finished mix in `~/.crate/mixes`, newest first, from the app or [crate mix](mix.md). Mixes still being made, or moved to the Bin, aren't listed.

## Examples

```console
$ crate mixes
$ open ~/.crate/mixes/20261213-2100-house-journey
```

## What it prints

```text
2026-12-15 09:00  Techno rise  ·  10 min, 2 tracks, plan only  [20261215-0900-techno-rise]
2026-12-14 23:15  House peak  ·  10 min, 2 tracks, may clip  [20261214-2315-house-peak]
2026-12-13 21:00  House journey  ·  10 min, 2 tracks  [20261213-2100-house-journey]
```

- `plan only` has no audio.
- `may clip` means the mix peaks above −0.5 dBTP. See [Reading a mix](../mixes/reading-a-mix.md#what-the-check-listens-for).
- The id in brackets is the mix's folder name.

With none it prints `No mixes yet: make one with crate mix`.

## See also

- [crate mix](mix.md)
- [Reading a mix](../mixes/reading-a-mix.md)
- [Make a mix](../mixes/make-a-mix.md)
