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

It lists every finished mix in `~/.crate/mixes`, newest first, whether it was made in the app or with [crate mix](mix.md). A mix that is still being made isn't listed until it is done, and a mix you moved to the Bin in the app is no longer there to list.

## Examples

See what you have made:

```console
$ crate mixes
```

Open one mix's folder in the Finder, using the id from the end of its line:

```console
$ open ~/.crate/mixes/20261213-2100-house-journey
```

## What it prints

One line for each mix:

```text
2026-12-15 09:00  Techno rise  ·  10 min, 2 tracks, plan only  [20261215-0900-techno-rise]
2026-12-13 21:00  House journey  ·  10 min, 2 tracks, fair  [20261213-2100-house-journey]
```

| Part | What it shows |
| --- | --- |
| `2026-12-13 21:00` | When the mix was made |
| `House journey` | Its name |
| `10 min, 2 tracks` | Its length, to the nearest minute, and the number of tracks |
| `fair` | The verdict from the checks: `good`, `fair` or `poor`. `plan only` means it was made with `--plan-only` and has no audio. `unchecked` means it has audio but no verdict |
| `[20261213-2100-house-journey]` | Its id, which is also the name of its folder in `~/.crate/mixes` |

[Reading a mix](../mixes/reading-a-mix.md) explains what the verdicts mean.

When there are none:

```text
No mixes yet: make one with crate mix
```

## See also

- [crate mix](mix.md)
- [Reading a mix](../mixes/reading-a-mix.md)
- [Make a mix](../mixes/make-a-mix.md)
