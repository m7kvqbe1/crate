---
title: crate next
summary: Suggest tracks to mix into after a given track.
command: next
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

A track matches when every word appears in its artist, title or file path, in any order and any case. With several matches, the first by file path wins.

## What it does

It lists the tracks that mix well after yours, best first, like **What goes next** in the app. See [What goes next](../playing/what-goes-next.md) for the score.

A suggestion must be:

- Within 6% in tempo, or at half or double time.
- In the same key, one step either way on the Camelot wheel, the relative key, or two steps up. Unknown keys are allowed.

Other versions of the same tune are left out. Only analysed tracks count.

## Examples

```console
$ crate next rick wade 2 am detroit
$ crate next rick wade 2 am detroit --count 5
```

## What it prints

```text
After Rick Wade — 2 A.M Detroit (Original Mix)  (126.0 BPM, 3A)
  0.86  Times Are Ruff — Cut3  (124.0 BPM, 4A)  ·  +1 key, -1.6%, energy holds
  0.77  The System — You're in My System (Atmospheric Spanish Vocal)  (122.0 BPM, 2A)  ·  −1 key, -3.2%, energy drops
```

Each line gives the score (1 is best), the track, the key move, the tempo shift and whether the energy `lifts`, `drops` or `holds`. A `?` is an unknown artist or key.

With several matches, the first line ends `[2 other matches, search more precisely to pick one]`. With none, it prints `No track matches that search`.

## See also

- [What goes next](../playing/what-goes-next.md)
- [Runs](../playing/runs.md)
- [crate mix](mix.md)
