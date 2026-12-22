---
title: crate analyse
summary: Analyse BPM, key, energy, style predictions and embeddings.
command: analyse
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

- `--workers` is never fewer than one.
- `--limit` takes the first waiting tracks by file path. Use it to try a few first.
- Without `--retry-errors`, a failed track waits until its file changes.

## What it does

It analyses every new or changed track: tempo, key, loudness, danceability, styles and how it sounds. See [Listening to your music](../library/listening.md). Tracks it can't reach are skipped for now.

- It reads up to the first 20 minutes.
- A track fails if it is under 10 seconds, takes over 600 seconds, or can't be decoded. [crate status](status.md) counts these as `analysis errors`.
- A track that crashes the decoder is tried once more with ffmpeg.
- The first run downloads the model into `~/.crate/models`.

Each track is saved as it finishes.

## Examples

```console
$ crate analyse
$ crate analyse --limit 20
$ crate analyse --retry-errors --workers 4
```

## What it prints

Progress every tenth track, then a summary:

```text
[10/54] 0.8 min elapsed, ~4 min left
[20/54] 1.7 min elapsed, ~3 min left
…
Analysed 54 tracks, 2 couldn't be read
```

Tracks that crashed the decoder are retried after `Retrying 2 tracks that crashed the decoder, using ffmpeg`. With nothing to do, it prints `No new tracks to analyse`.

If the model can't be downloaded, it stops with an error trace ending `didn't arrive` and `Try again later.`

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once. Run it again to carry on.

## See also

- [Listening to your music](../library/listening.md)
- [Formats](../library/formats.md)
- [crate status](status.md)
- [crate cluster](cluster.md)
