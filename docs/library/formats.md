---
title: File formats
summary: Which files Crate reads, what it takes from them, and what to do when a track can't be analysed.
---

## Files Crate picks up

| Ending (any case) | Kind |
| --- | --- |
| `.flac` | FLAC |
| `.mp3` | MP3 |
| `.aiff`, `.aif` | AIFF |
| `.wav` | WAV |
| `.m4a` | AAC or Apple Lossless |

Everything else is skipped, as are `._` files that macOS leaves on some drives.

## What Crate reads from a file

From the tags: artist (or album artist), title, album, genre, label, catalogue number, year and any Discogs release number. Crate never changes your files.

A missing tag is filled from the file name:

- `Artist - Title.flac` gives the artist and title.
- A leading track number is dropped: `01. Artist - Title.flac`, `A1 Artist - Title.flac`.
- A leading catalogue number is kept: `[ABC001] Artist - Title.flac`.
- A name with no ` - ` becomes the title.

[Discogs](discogs.md) explains how tracks are grouped into releases.

## Tracks Crate couldn't analyse

The Analyse step ends with a line such as `Analysed 54 tracks, 1 couldn't be read`, and the **Library** tab lists the first 100 under **Couldn't analyse**, with reasons.

A track fails when it:

- is shorter than 10 seconds
- is damaged or isn't really audio
- takes longer than 10 minutes to analyse

Crate tries ffmpeg on files its own decoder can't open. A failed track has no tempo, key or styles, so it isn't in any crate or playlist.

## Try failed tracks again

Crate doesn't retry failed tracks by itself. Either:

- Replace the file with a good copy under the same name, then update.
- On the **Library** tab, press <kbd>R</kbd> or <kbd>F6</kbd>, or choose **Retry them**. This runs an update that re-analyses every failed track.
- Run `crate analyse --retry-errors`, then `crate cluster` and `crate export`. See [crate analyse](../commands/analyse.md).

## Two copies of one recording

When two tracks share an artist and title, are within five seconds in length and sound the same, Crate sorts only one. It keeps the lossless one (`.flac`, `.wav`, `.aiff`, `.aif`), or else the bigger file. A radio edit and an extended mix are both kept.

## What ffmpeg does

Crate uses ffmpeg to decode awkward files, cut audition clips, read tracks for mixes and [convert tracks for a stick](../decks/aiff-or-mp3.md).

The Mac app has its own. If it goes missing, the **Library** tab says so: reinstall Crate from the latest release and press **Try again**. The `crate` command uses the ffmpeg on your `PATH`: install it with `brew install ffmpeg`.

## See also

- [Music folders](music-folders.md)
- [How Crate listens](listening.md)
- [Update your library](updating.md)
- [Troubleshooting](../help/troubleshooting.md)
