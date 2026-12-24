---
title: rekordbox
summary: Crate writes your playlists to a rekordbox XML file. Point rekordbox at it once, then import what you want.
---

## The file

Crate rewrites `~/.crate/rekordbox.xml` on each library update with the **Export** step, and on [crate export](../commands/export.md) or [crate all](../commands/all.md). The **Library** tab shows when, beside **rekordbox library**.

It points at your music where it is. Nothing is copied or converted.

> [!NOTE]
> You don't need rekordbox to [write a stick](writing-a-stick.md).

## Import your playlists

1. In rekordbox, open Preferences › Advanced › Database and choose `~/.crate/rekordbox.xml` under rekordbox xml. The folder is hidden: press <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> and paste the path.
2. Under Preferences › View › Layout, tick rekordbox xml.
3. In the sidebar, open rekordbox xml › Playlists › Crate.
4. Right-click a folder and choose Import Playlist.

Steps 1 and 2 are once only.

## What rekordbox gets

```text
Crate
├── Crates
│   ├── Deep House
│   │   ├── Deep House · 118-122
│   │   └── Deep House · Tech House · 122-126
│   ├── Tools
│   │   ├── Acapellas & Vocals
│   │   ├── Loops & Locked Grooves
│   │   └── Intros, Skits & Sketches
│   └── Unsorted
├── Tempo
│   └── 120-123 BPM
├── Roles
│   └── House
│       ├── Warm-up
│       ├── Peak time
│       └── Closing
└── Runs
    └── Friday opener
```

- `Crates`: your crates in their folders. DJ tools are in [Tools](../crates/how-crates-are-made.md#tools), and tracks that fit no crate are in `Unsorted`.
- `Tempo`: one playlist per tempo band, in key order.
- `Roles` and `Runs`: left out when you have none.

Names use plain hyphens and straight quotes. See [Tempo and Roles](../crates/tempo-and-roles.md) and [Runs](../playing/runs.md).

## What each track carries

| In rekordbox | What Crate writes |
| --- | --- |
| Title, artist, album, genre | The file's tags, or its file name for a missing title |
| BPM | The measured tempo, or the beat grid's |
| Key | The Camelot code, such as `8A` |
| Time | The track's length |
| Colour | Energy, from blue for the calmest to red for the most driving |
| Comments | Energy, `vocal` and up to two styles, such as `E8 · vocal · Deep House, Tech House` |
| Grouping | The crate's name |
| Beat grid | See [Beat grids](beat-grids.md) |

Tracks not yet analysed have no BPM, key or time.

## After you change things

1. Save in Crate with <kbd>F9</kbd>.
2. Update the library with **Export** ticked, or run `crate export`.
3. In rekordbox, import the folder again.

## From the command line

```console
$ crate export
/Users/you/.crate/rekordbox.xml
Wrote 842 tracks in 61 playlists for rekordbox
```

## See also

- [Writing a stick](writing-a-stick.md)
- [Beat grids](beat-grids.md)
- [Tempo and Roles](../crates/tempo-and-roles.md)
- [crate export](../commands/export.md)
