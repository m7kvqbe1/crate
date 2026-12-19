---
title: crate analyse
summary: Analyse BPM, key, energy, style predictions and embeddings.
command: analyse
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

- `--workers` defaults to the number of processor cores your Mac has, less two, and never fewer than one.
- `--limit` takes the first tracks waiting, in order of their file paths. It is a way to try the analysis on a few tracks before the full run.
- Without `--retry-errors`, a track that failed is left alone until its file changes.

## What it does

It listens to every track that hasn't been analysed, and every track whose file has changed since it was, and saves what it finds: tempo, key, loudness, danceability, the styles it hears, and a fingerprint of how the track sounds. [Listening to your music](../library/listening.md) explains each one. Tracks whose files can't be reached right now are skipped until they can.

- It reads up to the first 20 minutes of a track.
- A track fails if it is shorter than 10 seconds, takes longer than 600 seconds to analyse, or can't be decoded. [crate status](status.md) counts these as `analysis errors`.
- A track that crashes the decoder is tried once more, decoded by ffmpeg.
- The first run downloads the analysis model into `~/.crate/models`.

Each track is saved as it finishes, so a run that stops for any reason loses nothing already done.

## Examples

Analyse everything new or changed:

```console
$ crate analyse
```

Try it on 20 tracks first:

```console
$ crate analyse --limit 20
```

Have another go at the tracks that failed, using four processes:

```console
$ crate analyse --retry-errors --workers 4
```

## What it prints

A progress line after every tenth track, and after the last:

```text
[10/54] 0.8 min elapsed, ~4 min left
[20/54] 1.7 min elapsed, ~3 min left
```

If any tracks crashed the decoder, it says so and counts through them again:

```text
Retrying 2 tracks that crashed the decoder, using ffmpeg
[2/2] 0.1 min elapsed, ~0 min left
```

Then one line that sums it up:

| Line | When |
| --- | --- |
| `Analysed 54 tracks` | Every track went through |
| `Analysed 54 tracks, 2 couldn't be read` | Two of the 54 failed |
| `No new tracks to analyse` | Nothing was waiting |

If the model can't be downloaded, the command stops with a Python error trace that ends `didn't arrive`, with the reason, and `Try again later.`

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once, and Python prints an error trace. Tracks already analysed are saved. Run it again to carry on with the rest.

## See also

- [Listening to your music](../library/listening.md)
- [Formats](../library/formats.md)
- [crate status](status.md)
- [crate cluster](cluster.md)
