---
title: On the deck
summary: What a Crate stick holds when you plug it into a player.
---

> [!NOTE]
> Only the XDJ-700 has been tried so far. How a player lays the stick out is up to the player.

## Your playlists

The stick's library has one folder, `Crate`, laid out as [rekordbox gets it](rekordbox.md#what-rekordbox-gets):

```text
Crate
├── Crates    your crates, in their folders
├── Tempo     the playlists from the Tempo tab
├── Roles     a folder for each dance family
└── Runs      your saved runs
```

Names use plain hyphens and straight quotes, because decks can't show the typographic kind.

## What goes with each track

Title, artist, album, genre, BPM, Camelot key, length, an energy colour, a comment and the crate's name. See [rekordbox](rekordbox.md#what-each-track-carries). Which a player shows depends on the player.

## Waveforms

Every track gets blue, RGB and 3-band waveforms. Each player shows the ones it can. See [Players](players.md).

## BPM, sync and quantise

Tracks with a beat grid show their BPM at once and work with sync and quantise. See [Beat grids](beat-grids.md) for the rest.

## The music itself

With **Lossless**, FLAC and ALAC are AIFF and everything else is as on your Mac. With **Smaller**, every track is a 320 kbps MP3. See [AIFF or MP3](aiff-or-mp3.md).

## If something's missing

| On the deck | What to check |
| --- | --- |
| No library found | Whether your player needs OneLibrary ([Players](players.md)), then the stick's [format](writing-a-stick.md#format-the-stick) |
| A change you made isn't there | Save, then write the stick again |
| Some tracks aren't there | The **USB** tab lists why after the write |
| A track is listed but won't play | A stopped write, or a [restore](backups.md). Write the stick again |
| No BPM until it plays, or no sync | No beat grid. See [Beat grids](beat-grids.md) |

## Before you unplug

Eject the stick first, with <kbd>F7</kbd> on the **USB** tab or in Finder.

Taking a track off the stick in a later write loses its cues on the deck. See [When a write would take a lot off](writing-a-stick.md#when-a-write-would-take-a-lot-off).

## See also

- [Players](players.md)
- [Writing a stick](writing-a-stick.md)
- [Beat grids](beat-grids.md)
- [Backups of a stick](backups.md)
- [Troubleshooting](../help/troubleshooting.md)
