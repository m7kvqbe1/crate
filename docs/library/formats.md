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

Crate sorts one copy of each recording. Two tracks are one recording when they:

- share an artist and title, are within 5 seconds in length and sound the same
- have the same audio: they sound identical and are within a second in length, whatever their tags say
- are the same song and version by the same artist, sound the same and are within 8 seconds in length
- are the same song and version by the same artist, sound alike and are within 1.5 seconds and 1 BPM, such as two masters of one mix

In the last two, names are compared loosely. Case, accents and punctuation don't count, nor do a track number such as `A1`, a year, the artist's name at the start of a title, a small spelling difference, or words such as Original Mix and Remastered. A version word on one side only, such as Dub, Instrumental or Remix, keeps both tracks, as do different numbers, such as Part 2 and Part 3. Untitled tracks, such as `Untitled` or `Track 2`, never match this way.

Crate keeps the lossless copy (`.flac`, `.wav`, `.aiff`, `.aif`), or else the bigger file. The other copies stay in your music folders, but leave your crates, saved ones too, and the Tempo and Role playlists. A radio edit and an extended mix are both kept.

## What ffmpeg does

Crate uses ffmpeg to decode awkward files, cut audition clips, read tracks for mixes and [convert tracks for a stick](../decks/aiff-or-mp3.md).

The Mac app has its own. If it goes missing, the **Library** tab says so: reinstall Crate from the latest release and press **Try again**. The `crate` command uses the ffmpeg on your `PATH`: install it with `brew install ffmpeg`.

## See also

- [Music folders](music-folders.md)
- [How Crate listens](listening.md)
- [Update your library](updating.md)
- [Troubleshooting](../help/troubleshooting.md)
