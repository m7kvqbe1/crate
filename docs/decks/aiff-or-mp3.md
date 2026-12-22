---
title: AIFF or MP3
summary: Many players can't play FLAC or ALAC, so Crate converts them on the way to the stick, to AIFF or to MP3.
---

## The two choices

On the **USB** tab, under **Sound**:

| Sound | `crate usb` | What goes on the stick |
| --- | --- | --- |
| **Lossless** | `--format aiff`, the default | FLAC and ALAC become AIFF. Everything else is copied as it is |
| **Smaller** | `--format mp3` | Every track becomes a 320 kbps MP3, in about a third of the space |

Your own files never change.

## Lossless: FLAC and ALAC become AIFF

The AIFF is 16-bit, with at most two channels. A 16-bit source at 44.1 or 48 kHz comes out sample for sample. Anything else becomes 16-bit at 48 kHz if its rate is a multiple of 48 kHz, or 44.1 kHz otherwise. An `.m4a` that holds AAC is copied as it is.

### Batches and disk space

An AIFF is bigger than its FLAC, so Crate converts in batches on your Mac, writes each to the stick, then deletes it from your Mac. Each batch fits your Mac's free space, less the [backup](backups.md) and 10 GB kept spare.

Your Mac needs at least room for the biggest converted file and the backup. Without it, Crate refuses with:

```text
Converting a FLAC or ALAC file to AIFF needs up to 1.1 GB on your Mac, but it has 600.0 MB free
```

`crate usb --workers` sets how many files convert at once.

## Smaller: every track becomes MP3

baken makes each track an MP3 as it writes the stick, so there are no batches.

## Changing your mind

If you write a stick with the other **Sound**, every track is sent again.

## File names on the stick

A converted AIFF gets an eight-character code before its file name, so two tracks never clash:

```text
Contents/Some Artist/Some Album/1c9e4b7a First Light.aiff
```

Names are cut to 48 characters, and any of `< > : " / \ | ? *` becomes `_`.

## What later writes reuse

A second write is much quicker. Tracks that haven't changed stay on the stick, and on a **Lossless** stick their waveforms are reused, so only new and changed tracks are analysed.

> [!NOTE]
> After an update brings a newer baken, the next write analyses every track again, once.

## See also

- [Writing a stick](writing-a-stick.md)
- [Beat grids](beat-grids.md)
- [File formats](../library/formats.md)
- [crate usb](../commands/usb.md)
