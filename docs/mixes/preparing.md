---
title: Preparing ahead
summary: Crate analyses each track once before it can mix it. Do a whole family in advance so later mixes are quicker.
---

## What happens without preparing

Nothing breaks. Each mix analyses the new tracks it picks, so the first mixes from a family take longest and later ones get quicker.

## Prepare a family in the app

1. On the **Mixes** tab, press <kbd>F5</kbd> or <kbd>M</kbd>.
2. Choose the **Family**.
3. Choose **Prepare** and the family's name, such as **Prepare House**.

The **+ Make a mix** row shows progress. When it's done, a message gives the [count](#what-the-count-means), such as `Prepared House · 540 tracks: 498 ready, 30 unsteady, 12 too short`.

It runs one family at a time, and not during a mix. <kbd>F6</kbd> or quitting stops it, and finished tracks stay done.

## Prepare a family from the command line

```console
$ crate prepare --family House
```

Without `--family` it does House, or your biggest family. `--limit 200` does only the 200 most driving tracks. It skips tracks already done, and after <kbd>Ctrl</kbd>+<kbd>C</kbd> it carries on where it stopped. See [crate prepare](../commands/prepare.md).

## What the count means

| Word | Meaning |
| --- | --- |
| `ready` | Can be mixed |
| `unsteady` | Tempo too unsteady to beatmatch |
| `too short` | Under 64 bars |
| `unanalysable` | No beat found, or the file couldn't be read |

Only `ready` tracks go into mixes. Crate doesn't retry the others.

## Which tracks it prepares

Tracks in the family with a tempo, 4 to 15 minutes long, that sound danceable. See [How mixing works](how-mixing-works.md#which-tracks-are-in-the-running).

## What is kept

Each track's beat grid, sections, vocals, notes and loudness, in `~/.crate/state.db`. Your music files aren't changed. A track is analysed again only if its file changes or a new Crate version changes the analysis.

## Models

**Download the models** on the **Library** tab fetches the beat, vocal and vocal-removal models into `~/.crate/models`. Otherwise each downloads the first time it's needed.

## Beat grids for your decks

Preparing also gives steady tracks a beat grid in rekordbox and on a stick. To do every track in your crates, use [crate grids](../commands/grids.md). See [Beat grids](../decks/beat-grids.md).

## See also

- [crate prepare](../commands/prepare.md)
- [Make a mix](make-a-mix.md)
- [How mixing works](how-mixing-works.md)
- [Where Crate keeps things](../reference/files.md)
