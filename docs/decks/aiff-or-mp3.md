---
title: AIFF or MP3
summary: Many players can't play FLAC or ALAC, so Crate converts them on the way to the stick. Choose Lossless to get AIFF, or Smaller to make every track a 320 kbps MP3.
---

## The two choices

On the **USB** tab, under **Sound**:

| Sound | `crate usb` | What goes on the stick |
| --- | --- | --- |
| **Lossless** | `--format aiff`, the default | FLAC and ALAC become AIFF. Everything else is copied as it is |
| **Smaller** | `--format mp3` | Every track becomes a 320 kbps MP3 |

The tab describes **Lossless** as `Best sound, biggest stick` and **Smaller** as `About a third of the space`. Beside each it shows about how much new music that choice would put on the stick you've picked.

Your own files are never changed. Crate reads them and writes new files to the stick.

## Lossless: FLAC and ALAC become AIFF

Crate looks inside each `.flac`, `.m4a` and `.mp4` file. FLAC and ALAC are converted. An `.m4a` that holds AAC is copied as it is, like MP3, WAV and AIFF.

The AIFF is 16-bit, with at most two channels:

- A 16-bit FLAC or ALAC at 44.1 or 48 kHz comes out sample for sample.
- Anything else is brought to 16-bit, at 48 kHz when the source's rate is a multiple of 48 kHz and at 44.1 kHz otherwise.

The AIFF has no tags of its own. The stick's library holds the title, the artist and the rest.

### Batches and disk space

An AIFF is bigger than the FLAC it came from, so Crate doesn't convert everything at once.

1. It converts a batch on your Mac, up to four files at a time, into `~/.crate/device/<stick>/aiff`.
2. It writes that batch to the stick.
3. It deletes the batch from your Mac and starts the next.

The stick ends up with the only AIFF copy. Each batch is sized to fit your Mac's free space, less the room the [backup](backups.md) needs and 10 GB that Crate keeps spare. A batch always holds at least one file, so the least your Mac needs is room for the biggest converted file and the backup. Without that, Crate refuses with:

```text
Converting a FLAC or ALAC file to AIFF needs up to 1.1 GB on your Mac, but it has 600.0 MB free
```

While it works, the tab names the batch, such as `Converting FLAC and ALAC to AIFF (batch 2 of 5)`. A dry run with `crate usb` says how much will be converted and in how many batches:

```text
  converts 41.8 GB in 3 batches, each cleared from your Mac once on the stick
```

`crate usb --workers` changes how many files are converted at once.

## Smaller: every track becomes MP3

With **Smaller**, Crate converts nothing itself. It hands every track to baken, which makes each one a 320 kbps MP3 as it writes the stick, so there are no batches. The check counts every new or changed track under **Convert**.

## Changing your mind

A stick is written as one or the other. If you write a stick with the other **Sound**, every track counts as new and is sent again.

## File names on the stick

Music goes into the stick's `Contents` folder, in a folder for each artist and album.

A converted AIFF is named with a short code, a space, then the source's file name:

```text
Contents/Some Artist/Some Album/1c9e4b7a First Light.aiff
```

The code is eight characters worked out from where the source file is on your Mac. It means two tracks never end up as the same file, and a source that changes replaces its old copy under the same name.

File names are cut to 48 characters, extension included, and any character from this set becomes `_`:

```text
< > : " / \ | ? *
```

If an older version of Crate put converted tracks on the stick under other names, the next write renames them to this pattern.

## What later writes reuse

A second write is much quicker than the first, because Crate keeps what's already right.

- Tracks that haven't changed stay where they are. The check counts them as **Already on the stick**.
- A converted AIFF is kept until its source changes, or the copy on the stick goes missing or changes size. Crate tells a change by the source's size and the time it was last modified.
- A changed source that can't be read keeps its old copy on the stick, with a warning that ends `so the copy already on the stick stays`.
- A track whose music can't be found, say on a drive that isn't plugged in, stays on the stick as the last write left it.
- Waveforms take baken about half a second a track to work out. On a **Lossless** stick, Crate hands back the waveforms already there for every track whose music and beat grid haven't changed, so only new and changed tracks are analysed again. The same happens between the batches of one write.

After a write, **Output** counts each kind: `copied`, `transcoded`, `kept`, `removed` and `analysed`.

> [!NOTE]
> Waveforms are only reused from the same version of baken. After a new version of Crate brings a newer baken, the next write analyses every track again, once.

## See also

- [Writing a stick](writing-a-stick.md)
- [Beat grids](beat-grids.md)
- [File formats](../library/formats.md)
- [crate usb](../commands/usb.md)
