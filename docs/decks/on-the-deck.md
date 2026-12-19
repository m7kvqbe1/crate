---
title: On the deck
summary: What a Crate stick holds when you plug it into a player. One Crate folder with your crates, Tempo playlists, Roles and runs, and the details, waveforms and beat grids that go with each track.
---

> [!NOTE]
> Only the XDJ-700 has been tried so far. This page says what Crate puts on the stick. How a player lays it out on its screen is up to the player.

## Your playlists

The stick's library has one folder at the top, `Crate`. Inside it are the same folders and playlists that [rekordbox gets](rekordbox.md#what-rekordbox-gets):

```text
Crate
├── Crates    your crates, in the folders they're filed under
├── Mix       the playlists from the Tempo tab
├── Roles     a folder for each dance family: Warm-up, Peak time, Closing
└── Runs      your saved runs, each in the order you built it
```

`Roles` and `Runs` are only there when you have some.

Names are written with plain punctuation, because decks can't show the typographic kind. A crate the app calls `Deep House · 118–122` is `Deep House · 118-122` on the stick, and curly quotes in titles become straight ones.

## What goes with each track

Crate hands the stick the same details it writes for rekordbox:

- Title, artist, album and genre, from the file's tags.
- BPM and key. The key is a Camelot code, such as `8A`.
- The track's length.
- A colour for its energy, a comment such as `E8 · vocal · Deep House, Tech House`, and the name of its crate as the grouping.

[rekordbox](rekordbox.md#what-each-track-carries) explains each one. Which of them a player shows depends on the player.

## Waveforms

Every track on the stick has waveforms, worked out as the stick is written. Which waveforms you see depends on the player: blue on the older ones, RGB and 3-band on the newer. [Players](players.md) has the table.

## BPM, sync and quantise

A track with a beat grid shows its BPM as soon as it loads, and sync and quantise work with it. A track without one shows its BPM only after the player has detected it while playing, and quantise and beat sync can't use it.

Crate writes a grid for each track with a steady beat that it has analysed. After a write, the **USB** tab says how many tracks went without. [Beat grids](beat-grids.md) says how to give the rest theirs.

## The music itself

With **Lossless**, MP3, WAV, AIFF and AAC files are on the stick as they are on your Mac, and FLAC and ALAC are there as AIFF. With **Smaller**, every track is a 320 kbps MP3. See [AIFF or MP3](aiff-or-mp3.md).

## If something's missing

| On the deck | What to check |
| --- | --- |
| The player finds no library on the stick | Whether your player reads OneLibrary only: see [Players](players.md). Then the stick's format: the **USB** tab shows a note marked `!` when a stick is laid out in a way some players may not read. See [Writing a stick](writing-a-stick.md#format-the-stick) |
| A crate, run or change you made isn't there | Whether you saved before writing, and whether the write finished. Write the stick again |
| Some tracks aren't there | The **USB** tab after the write. It says `2 tracks were left off MYSTICK.` and lists why, such as a file Crate couldn't read |
| A track is listed but won't play | Whether a write was stopped or failed part way, which can leave a track half written. Write the stick again. After a [restore](backups.md), it can also be a track that has since been taken off the stick |
| A track shows no BPM until it plays, or won't sync | The track has no beat grid. See [Beat grids](beat-grids.md) |
| A playlist's name looks different from the app | Crate writes plain hyphens and quotes on the stick. Nothing is wrong |

The **USB** tab's own advice holds for any new stick or player: `First time? Try a spare stick in the deck before your main one.`

## Before you unplug

Eject the stick in Crate with <kbd>F7</kbd> on the **USB** tab, or in Finder, before you pull it out.

Taking a track off the stick in a later write also loses any cues you set for it on the deck. Crate stops and says so before it removes more than a tenth of the stick's tracks. See [Writing a stick](writing-a-stick.md#when-a-write-would-take-a-lot-off).

## See also

- [Players](players.md)
- [Writing a stick](writing-a-stick.md)
- [Beat grids](beat-grids.md)
- [Backups of a stick](backups.md)
- [Troubleshooting](../help/troubleshooting.md)
