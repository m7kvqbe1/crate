---
title: Beat grids
summary: A beat grid tells the deck where every beat of a track falls. Crate writes one for each track with a steady beat that it has analysed, and crate grids analyses every track in your playlists.
---

## Why a grid matters

With a beat grid in the stick's library, the deck shows a track's BPM as soon as it loads, and sync and quantise work. Without one, in the words of the warning Crate shows after a write:

```text
212 of them have no beat grid in the XML (no TEMPO): the player shows their BPM only after detecting it while playing, and quantize and beat sync cannot use them
```

The same grids go into [rekordbox.xml](rekordbox.md) as tempo markers.

## Which tracks get one

A track gets a grid when both of these are true:

- Crate has analysed it for mixing. That's a deeper pass than the one that builds your crates. It finds every beat and bar of the track.
- Its beat is steady. The beats Crate found have to sit close to an even pulse. A track whose tempo wanders too far gets no grid.

Some tracks can't be analysed at all, and get no grid either: ones shorter than 32 bars, ones in which Crate finds no beat, and files it can't read. An MP3 whose frames Crate can't read also goes without, because Crate can't tell where the deck will start its audio.

A track with a grid takes its BPM from the grid. The others keep the BPM from the analysis that built your crates.

## Three ways tracks get analysed

| What you do | What it analyses |
| --- | --- |
| [Make a mix](../mixes/make-a-mix.md) | The tracks Crate picks for that mix |
| Choose **Prepare** in [Make a mix](../mixes/preparing.md#prepare-a-family-in-the-app), or run [crate prepare](../commands/prepare.md) | One dance family, or the most driving tracks in it |
| Run [crate grids](../commands/grids.md) | Every track in your playlists that hasn't been analysed yet |

The analysis is kept in your library, so each track is done once. It's the same analysis whichever way it was made: a track analysed for a mix already has its grid, and tracks analysed by `crate grids` are ready to mix. If a file changes, it's analysed again.

The app has no button for the third. The **USB** tab says so itself: `crate grids in Terminal analyses them all`.

## Analyse everything with crate grids

`crate grids` runs in Terminal. [Getting the command](../commands/getting-the-command.md) says how to set that up. Build your crates first, or it stops with `There are no playlists yet: run crate cluster first`.

```console
$ crate grids
10/2,400 tracks, 0.50 a second, about 1 h 20 min left
20/2,400 tracks, 0.50 a second, about 1 h 19 min left
```

It covers every track in your crates, Tempo playlists, Roles and runs, skips the ones already analysed, and prints its pace every ten tracks. The first time, it downloads any of the models it needs that you don't have yet.

### How long it takes

The first run takes hours for a big library. It analyses several tracks at once, a third of your Mac's processor cores by default, and `--workers` sets another number. On an M1 Pro with the default 3 workers, a library of 5,500 tracks went at about half a track a second, an estimate of 3 hours. That run started on ambient crates, where many tracks have no beat grid to find and finish quickly, so a library of mostly house or techno may go slower. The pace line shows how yours is going.

### Stopping and carrying on

Press <kbd>Ctrl</kbd>+<kbd>C</kbd> once. It prints `Stopping after the tracks in progress; press Ctrl-C again to stop at once`, finishes those tracks and stops. Everything analysed so far is kept. Run `crate grids` again and it carries on from there.

### What it says at the end

One line sums up the run:

```text
Analysed 2,393 tracks, 2,204 with a steady beat grid; 6 couldn't be analysed; 1 track took longer than 10 minutes and will be tried again; 12 tracks couldn't be found
```

| Part | What it means |
| --- | --- |
| `with a steady beat grid` | How many of the analysed tracks will get a grid |
| `couldn't be analysed` | Too short, no beat found, or the file couldn't be read. They aren't tried again unless the file changes |
| `crashed the analysis and will be tried again` | The next run tries them again |
| `took longer than 10 minutes and will be tried again` | Given up on for now. The next run tries them again |
| `couldn't be found` | The file wasn't there, say on a drive that isn't plugged in. The next run tries them again |
| `stopped with 1,950 to go: run crate grids again to carry on` | You stopped it |

When there's nothing left to do it says `No new tracks to analyse`.

## Get the grids onto the stick

Grids reach the stick the next time you write it, and rekordbox the next time you export and import.

1. Run `crate grids`, or make the mixes you want.
2. [Write the stick](writing-a-stick.md) again. On a **Lossless** stick, only the tracks that gained a grid have their waveforms worked out again.
3. Read the warnings after the write. The count of tracks with no beat grid should have gone down.

## See also

- [Writing a stick](writing-a-stick.md)
- [On the deck](on-the-deck.md)
- [Preparing ahead](../mixes/preparing.md)
- [How mixing works](../mixes/how-mixing-works.md)
- [crate grids](../commands/grids.md)
