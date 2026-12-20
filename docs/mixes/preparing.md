---
title: Preparing ahead
summary: Before Crate can mix a track it has to find its beats, bars and sections. It does that once for each track and keeps the result. You can let it happen as you make mixes, or do a whole family in advance.
---

## What happens without preparing

You don't have to prepare anything. When you make a mix, Crate analyses the tracks it picked that it hasn't analysed before, as the **Analysing** step. A track that turns out not to be mixable is replaced, and the replacement is analysed too.

So the first mixes from a family take longest, and each one leaves more of the family ready for the next. The **Mixes** tab says the same: `New tracks are analysed once and cached, so the first mix from a family takes longest.`

## Prepare a family in the app

1. Open the **Mixes** tab and press <kbd>F5</kbd> or <kbd>M</kbd>.
2. Choose the **Family**.
3. Choose **Prepare** followed by the family's name, such as **Prepare House**.

The dialog closes and the **+ Make a mix** row shows how far along it is, as it does for a mix. The pane beside it reads `Preparing House` and the step it's on, such as `Analysing 12/540`. When it's done, a message counts what it found, such as `Prepared House · 540 tracks: 498 ready, 30 unsteady, 12 too short`. The words are explained [below](#what-the-count-means).

The app prepares the whole family. To do part of a big one, use `--limit` on the command line.

Crate prepares one family at a time, and not while a mix is being made. <kbd>F6</kbd> stops it, and so does quitting Crate, which doesn't ask first. Either way, the tracks it has already done stay done.

## Prepare a family from the command line

```console
$ crate prepare --family House
```

This analyses every House track Crate could put in a mix, the most driving first, and skips the ones already done. Leave out `--family` and it prepares House, or your biggest family if you don't have enough House.

To do only part of a big family, give a limit. This prepares the 200 most driving tracks:

```console
$ crate prepare --family Techno --limit 200
```

It prints a line for each track as it goes, then a count of what it found:

```text
   0%  loading the library
   0%  preparing 200 of 540 Techno tracks
   0%  analysing 1/193
   1%  analysing 2/193
   …
  99%  analysing 193/193
200 tracks: 181 ready, 12 unsteady, 5 too short, 2 unanalysable
```

The `analysing` count is the tracks that still needed doing: here, seven of the 200 had been analysed before. The last line counts all 200.

## What the count means

| Word | Meaning |
| --- | --- |
| `ready` | The track can be mixed |
| `unsteady` | Its tempo isn't steady enough to beatmatch |
| `too short` | It's shorter than 64 bars |
| `unanalysable` | The analysis failed, for instance because no beat could be found or the file couldn't be read |

Only `ready` tracks go into mixes. Crate remembers the others as well, so it doesn't try them again.

Each track is saved as soon as it's done. If you stop the command with <kbd>Ctrl</kbd>+<kbd>C</kbd>, run it again and it carries on from where it stopped.

If the family isn't one you can mix yet, the command stops with a line such as:

```text
Couldn't prepare the tracks: Only 12 of your tracks are Trance: a family needs 40 to mix, choose from House, Techno
```

## Which tracks it prepares

The same ones a mix can choose from: tracks in the family that have a tempo, are between 4 and 15 minutes long and sound danceable. [How mixing works](how-mixing-works.md#which-tracks-are-in-the-running) has more.

## What is kept

For each track, Crate keeps:

- the beat grid: the exact tempo, where bar one falls, whether the beat is steady and how the kick drum sits against the grid
- the shape of the track bar by bar: where the intro ends and the outro begins, the breakdowns, the phrases, and where the bass plays
- which bars have a vocal, and which notes sound in each bar
- how loud the track is, bar by bar and overall, and its highest peak

It's stored in Crate's library database, `~/.crate/state.db`, alongside everything else Crate knows about the track. Your music files aren't changed.

A track is analysed again only when a library update finds that its file has changed, or when a new version of Crate changes the analysis.

## Models

The analysis uses a model that finds beats and one that hears vocals. **Download the models** on the **Library** tab fetches both. If one is missing, Crate downloads it the first time it needs it, into `~/.crate/models`. Lines that begin `downloading the beat model` show that one arriving.

Taking a vocal out of a transition uses a further model. **Download the models** fetches that one too. If it's missing, the first mix that needs it downloads it, not the prepare.

## Beat grids for your decks

The beat grid found here is the same one Crate writes to rekordbox and to a USB stick, so preparing a family also gives its steady tracks a grid on the decks.

To do this for every track in your crates, not one family, use [crate grids](../commands/grids.md). It works on several tracks at once, and the tracks it has done are ready for mixing as well. See [Beat grids](../decks/beat-grids.md).

## See also

- [crate prepare](../commands/prepare.md)
- [Make a mix](make-a-mix.md)
- [How mixing works](how-mixing-works.md)
- [Where Crate keeps things](../reference/files.md)
