---
title: crate grids
summary: Find the beat grid of every track in your playlists, for the decks. It takes hours, and carries on where it stopped.
command: grids
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

The default for `--workers` is a third of your Mac's processor cores, and never fewer than one.

## What it does

A deck needs a track's beat grid to show its BPM as soon as it loads, and for sync and quantise to work. `crate grids` finds the grid of every track in your crates, tempo and role playlists and saved runs that doesn't have one yet. It needs the playlists [crate cluster](cluster.md) makes.

- The grids are kept in your library. [crate export](export.md) writes them into `rekordbox.xml`, and [crate usb](usb.md) puts them on the stick, for every track whose beat is steady.
- Tracks already analysed for a mix, or by [crate prepare](prepare.md), have theirs and are skipped. The work it does is the same, so a track it has been through is ready for mixing too.
- A track that takes longer than 10 minutes, or crashes the analysis, is tried again the next time you run it. A track that can't be analysed is not tried again until its file changes.
- The first run downloads the beat and voice models into `~/.crate/models`, unless **Download the models** in the app already has.

[Beat grids](../decks/beat-grids.md) explains what a grid does on the deck.

## Examples

Find every missing grid. Leave it running:

```console
$ crate grids
```

Use two workers, to leave more of your Mac for other things:

```console
$ crate grids --workers 2
```

## What it prints

A progress line after every tenth track, and after the last, counting only the tracks this run has to do:

```text
1,230/4,551 tracks, 0.14 a second, about 6 h 35 min left
```

Then one line that sums it up. The first part is one of:

| Line | When |
| --- | --- |
| `Analysed 6 tracks, 5 with a steady beat grid` | It analysed some tracks |
| `No new tracks to analyse` | Every track it can reach has been done |
| `Analysed no tracks` | It was stopped before any track finished |

More is added after a semicolon for each of these that happened:

```text
Analysed 1 track, 1 with a steady beat grid; 2 couldn't be analysed; 1 track crashed the analysis and will be tried again; 2 tracks couldn't be found; stopped with 3 to go: run crate grids again to carry on
Analysed 1 track, 1 with a steady beat grid; 2 tracks took longer than 10 minutes and will be tried again
```

`couldn't be found` counts tracks whose files can't be reached right now, such as ones on a drive that isn't plugged in.

## Stopping it

Press <kbd>Ctrl</kbd>+<kbd>C</kbd> once and it finishes the tracks it is part way through, then stops and prints its summary:

```text
Stopping after the tracks in progress; press Ctrl-C again to stop at once
```

Everything analysed so far is saved. Run `crate grids` again and it carries on with the rest. A second <kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once.

## Errors

| Message | What to do |
| --- | --- |
| `There are no playlists yet: run crate cluster first` | Run [crate cluster](cluster.md) or [crate all](all.md) |
| `Couldn't load the beat and voice models: see the error above` | Read the error printed before it, which says what went wrong |

## See also

- [Beat grids](../decks/beat-grids.md)
- [Writing a stick](../decks/writing-a-stick.md)
- [crate prepare](prepare.md)
- [crate usb](usb.md)
