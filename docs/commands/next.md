---
title: crate next
summary: Suggest tracks to mix into after a given track.
command: next
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

A track matches when every word you give appears in its artist, title or file path. Capitals don't matter, and the words can be in any order. When more than one track matches, the first by file path is used, and the output says how many others matched.

## What it does

It finds the track you mean, then lists the tracks in your library that would mix well after it, best first. It is the command-line form of **What goes next** in the app, and [What goes next](../playing/what-goes-next.md) explains how the score is worked out.

A track is only suggested when both of these hold:

- Its tempo is within 6% of the track you gave, or within 6% at half or double time.
- Its key is the same, one step up or down the Camelot wheel, the relative key, or two steps up. Tracks whose key is unknown are allowed too.

Other versions of the same tune are left out. Only analysed tracks can be found or suggested.

## Examples

Twelve tracks to play after one you name:

```console
$ crate next rick wade 2 am detroit
```

Only the best five:

```console
$ crate next rick wade 2 am detroit --count 5
```

## What it prints

The track it found, then one line for each suggestion:

```text
After Rick Wade — 2 A.M Detroit (Original Mix)  (126.0 BPM, 3A)
  0.86  Times Are Ruff — Cut3  (124.0 BPM, 4A)  ·  +1 key, -1.6%, energy holds
  0.77  The System — You're in My System (Atmospheric Spanish Vocal)  (122.0 BPM, 2A)  ·  −1 key, -3.2%, energy drops
```

Each suggestion gives, in order:

| Part | What it shows |
| --- | --- |
| `0.86` | The score. The best possible is 1, and higher mixes better |
| `Times Are Ruff — Cut3  (124.0 BPM, 4A)` | Artist, title, tempo and Camelot key. A `?` stands for an artist or key Crate doesn't know |
| `+1 key` | The key move: `same key`, `+1 key`, `−1 key`, `relative key`, `+2 key lift` or `key unknown` |
| `-1.6%` | How far the tempo has to shift to match. `half-time` or `double-time` follows when the match is at half or double the tempo |
| `energy holds` | Whether the energy `lifts`, `drops` or `holds` going into the suggestion |

When your words match more than one track, the first line says so:

```text
After Rick Wade — 2 A.M Detroit (Original Mix)  (126.0 BPM, 3A)  [2 other matches, search more precisely to pick one]
```

When they match none, the command prints `No track matches that search` and ends normally. A track with nothing suitable to follow it gets the `After` line and no suggestions.

## See also

- [What goes next](../playing/what-goes-next.md)
- [Runs](../playing/runs.md)
- [crate mix](mix.md)
