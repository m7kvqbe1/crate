---
title: File formats
summary: Which music files Crate picks up, what it reads from each one, what happens to a track it can't analyse and how to have it try again.
---

## Files Crate picks up

The scan takes a file by the ending of its name. Capitals don't matter, so `.FLAC` counts the same as `.flac`.

| Ending | Kind of file |
| --- | --- |
| `.flac` | FLAC |
| `.mp3` | MP3 |
| `.aiff`, `.aif` | AIFF |
| `.wav` | WAV |
| `.m4a` | AAC or Apple Lossless (ALAC) |

Crate looks in every folder inside each of your [music folders](music-folders.md), however deep.

## Files it skips

- Anything with another ending. Other kinds of audio, artwork, playlists and text files are all passed over without a word.
- Files whose names start with `._`. macOS writes these beside real files on some drives, and they aren't music.

A track shorter than 10 seconds is scanned but can't be analysed, so it never reaches a crate.

## What Crate reads from a file

From the tags, Crate reads the artist, title, album, genre, label, catalogue number and year, and a Discogs release number if a tagger wrote one. With no artist tag it uses the album artist.

When a tag is missing, the file name fills in:

- `Artist - Title.flac` gives the artist and the title.
- A track number at the front is dropped, so `01. Artist - Title.flac` and `A1 Artist - Title.flac` read the same way.
- A catalogue number in square brackets at the front is kept, as in `[ABC001] Artist - Title.flac`.
- A name with no ` - ` in it becomes the title, with no artist.

The tags always win over the file name. Scanning and analysis only read your files.

[Discogs](discogs.md) explains how tracks are grouped into releases and how the catalogue number is used.

## Tracks Crate couldn't analyse

When some tracks fail, the Analyse step ends with a line such as `Analysed 54 tracks, 1 couldn't be read`, and the **Library** tab shows a **Couldn't analyse** count and lists the tracks.

A track fails when:

- it's shorter than 10 seconds
- the file is damaged or isn't really audio, so nothing can decode it
- analysing it takes longer than 10 minutes

Crate reads audio with its own decoder first. If that can't open a file it uses ffmpeg, and if a file crashes the decoder it goes round again at the end of the step with a line in **Output**:

```text
Retrying 3 tracks that crashed the decoder, using ffmpeg
```

A file that neither can read is marked as failed.

A failed track still counts under **Tracks**, but it has no tempo, key or styles, so it isn't sorted into any crate or playlist. The **Library** tab names the first 100 under **Couldn't analyse**, each by its file name with the reason it failed. Hold the pointer over a name or a reason to see all of it. The `crate` command only counts them.

## Try failed tracks again

Crate doesn't retry a failed track on later updates. There are three ways to have it try again.

**Change the file.** Replace it with a good copy in the same place under the same name. The next update sees that the file has changed and analyses it afresh.

**Ask from the app.** On the **Library** tab, press <kbd>R</kbd> or <kbd>F6</kbd>, or choose **Retry them** under the list of failed tracks. Crate updates the library with the steps you've ticked, and analyses every failed track again even if **Analyse** isn't ticked. If you have unsaved crate changes and **Cluster** is ticked, Crate asks you to save them first, as it does for any update.

**Ask from the command line.** This retries every failed track along with anything new:

```console
$ crate analyse --retry-errors
```

Then run `crate cluster` and `crate export`, or update from the app, to put the recovered tracks into crates. See [crate analyse](../commands/analyse.md).

## Two copies of one recording

If you have the same recording twice, such as a FLAC and an MP3 of it, Crate sorts only one into your crates. It treats two tracks as one recording when they share an artist and title, run to within five seconds of each other and sound all but identical. It keeps the lossless one (`.flac`, `.wav`, `.aiff` or `.aif`) over the other, and between two of a kind, the bigger file. Different versions of a track, such as a radio edit and an extended mix, are both kept.

## What ffmpeg does

Crate hands several jobs to ffmpeg:

- decoding the tracks its own decoder can't read, during analysis
- cutting the clips you hear when you audition a track. Full-length MP3, FLAC and WAV files play straight from the file, and AIFF and M4A are converted first
- reading tracks for mixes
- converting tracks for a USB stick. See [AIFF or MP3](../decks/aiff-or-mp3.md)

The Mac app comes with its own ffmpeg. If it goes missing, the **Library** tab says `Crate can't find the ffmpeg it comes with. Reinstall Crate from the latest release, then press Try again.` with a **Try again** button.

The `crate` command uses the ffmpeg on your `PATH`. Without one, `crate status` ends with `Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg`.

## See also

- [Music folders](music-folders.md)
- [How Crate listens](listening.md)
- [Update your library](updating.md)
- [Troubleshooting](../help/troubleshooting.md)
