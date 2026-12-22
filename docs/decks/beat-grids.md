---
title: Beat grids
summary: A beat grid tells the deck where every beat falls, so it shows the BPM at once and sync and quantise work.
---

## Why a grid matters

Without a grid, the deck shows a track's BPM only once it has detected it while playing, and sync and quantise can't use it. After a write, Crate warns how many tracks went without:

```text
212 of them have no beat grid in the XML (no TEMPO): the player shows their BPM only after detecting it while playing, and quantize and beat sync cannot use them
```

The same grids go into [rekordbox.xml](rekordbox.md).

## Which tracks get one

A track gets a grid once Crate has analysed it for mixing and found a steady beat. Tracks shorter than 32 bars, with no beat, or that Crate can't read get none.

## Three ways tracks get analysed

| What you do | What it analyses |
| --- | --- |
| [Make a mix](../mixes/make-a-mix.md) | The tracks in that mix |
| **Prepare** in [Make a mix](../mixes/preparing.md#prepare-a-family-in-the-app), or [crate prepare](../commands/prepare.md) | One dance family |
| [crate grids](../commands/grids.md) | Every track in your playlists |

Each track is analysed once, and again only if its file changes. The app has no button for `crate grids`.

## Analyse everything with crate grids

Build your crates first, then run it in Terminal. See [Getting the command](../commands/getting-the-command.md).

```console
$ crate grids
10/2,400 tracks, 0.50 a second, about 1 h 20 min left
```

It skips tracks already analysed and prints its pace every ten tracks.

### How long it takes

Hours for a big library: about half a track a second on an M1 Pro. `--workers` sets how many tracks it analyses at once. The default is a third of your Mac's cores.

### Stopping and carrying on

Press <kbd>Ctrl</kbd>+<kbd>C</kbd> once. It finishes the tracks in progress and stops. Run `crate grids` again to carry on.

### What it says at the end

```text
Analysed 2,393 tracks, 2,204 with a steady beat grid; 6 couldn't be analysed; 1 track took longer than 10 minutes and will be tried again; 12 tracks couldn't be found
```

Tracks that crashed, timed out or couldn't be found are tried again next run. Ones that couldn't be analysed aren't, unless the file changes.

## Get the grids onto the stick

1. Run `crate grids`, or make the mixes you want.
2. [Write the stick](writing-a-stick.md) again.
3. Check the warning: fewer tracks should have no beat grid.

For rekordbox, export and import again.

## See also

- [Writing a stick](writing-a-stick.md)
- [On the deck](on-the-deck.md)
- [Preparing ahead](../mixes/preparing.md)
- [How mixing works](../mixes/how-mixing-works.md)
- [crate grids](../commands/grids.md)
