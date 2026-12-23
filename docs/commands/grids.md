---
title: crate grids
summary: Find the beat grid of every track in your playlists, for the decks. It takes hours and carries on where it stopped.
command: grids
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

`--workers` is never fewer than one.

## What it does

Decks need a beat grid to show BPM on load and for sync and quantise. This finds one for every track in your playlists and runs that doesn't have one. It needs the playlists from [crate cluster](cluster.md).

- [crate export](export.md) and [crate usb](usb.md) use the grids it finds, including ones that follow a drifting tempo.
- Tracks done by a mix or [crate prepare](prepare.md) are skipped. Tracks done here are ready for mixing too.
- A track that takes over 10 minutes or crashes is tried again next run. One that can't be analysed waits until its file changes.
- The first run downloads the beat and voice models, unless **Download the models** in the app already has.

See [Beat grids](../decks/beat-grids.md).

## Examples

```console
$ crate grids
$ crate grids --workers 2
```

## What it prints

Progress every tenth track, then a summary:

```text
1,230/4,551 tracks, 0.50 a second, about 1 h 51 min left
…
Analysed 6 tracks, 5 with a beat grid
```

With nothing to do it prints `No new tracks to analyse`. Anything else that happened follows after a semicolon:

```text
Analysed 1 track, 1 with a beat grid; 2 couldn't be analysed; 1 track crashed the analysis and will be tried again; 2 tracks couldn't be found; stopped with 3 to go: run crate grids again to carry on
```

`couldn't be found` means the file can't be reached, such as on an unplugged drive.

## Stopping it

The first <kbd>Ctrl</kbd>+<kbd>C</kbd> finishes the tracks in progress, then stops. The second stops it at once. Run it again to carry on.

## Errors

| Message | What to do |
| --- | --- |
| `There are no playlists yet: run crate cluster first` | Run [crate cluster](cluster.md) or [crate all](all.md) |
| `Couldn't load the beat and voice models: see the error above` | Read the error above it |

## See also

- [Beat grids](../decks/beat-grids.md)
- [Writing a stick](../decks/writing-a-stick.md)
- [crate prepare](prepare.md)
- [crate usb](usb.md)
