---
title: rekordbox
summary: Crate writes your crates, Tempo playlists, Roles and runs to a rekordbox XML file. Point rekordbox at the file once, then import the playlists you want.
---

## The file

Crate writes `~/.crate/rekordbox.xml`. It rewrites the whole file each time the **Export** step of a library update runs, and when you run [crate export](../commands/export.md) or [crate all](../commands/all.md). The **Library** tab shows when it was last written, beside **rekordbox library**, or `Not written yet`.

The file lists every track that's in at least one playlist and says where its music is on your Mac. Nothing is copied or converted: rekordbox plays the files where they are.

> [!NOTE]
> You don't need rekordbox to play from a USB stick. [Writing a stick](writing-a-stick.md) goes straight from Crate to the stick, and rekordbox has to be closed while it does.

## Import your playlists

1. In rekordbox, open Preferences › Advanced › Database and choose `~/.crate/rekordbox.xml` under rekordbox xml. The `.crate` folder is hidden, so in the file chooser press <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> and paste the path.
2. Under Preferences › View › Layout, tick rekordbox xml, so the sidebar shows it.
3. In the sidebar, open rekordbox xml › Playlists › Crate.
4. Right-click a folder and choose Import Playlist.

You do steps 1 and 2 once. The **Library** tab reminds you of the path under your music folders.

## What rekordbox gets

Everything sits in one folder called `Crate`:

```text
Crate
├── Crates
│   ├── Deep House
│   │   ├── Deep House · 118-122
│   │   └── Deep House · Tech House · 122-126
│   ├── Techno
│   │   └── Techno · Minimal · 128-134
│   └── Unsorted
│       └── Unsorted
├── Tempo
│   ├── 120-123 BPM
│   └── 124-127 BPM
├── Roles
│   └── House
│       ├── Warm-up
│       ├── Peak time
│       └── Closing
└── Runs
    └── Friday opener
```

| Folder | What's in it |
| --- | --- |
| `Crates` | Your crates, in the folders they're filed under on the **Crates** tab, with the folders in alphabetical order. Tracks that fitted no crate are in `Unsorted` |
| `Tempo` | The playlists from the **Tempo** tab: one for each tempo band, in key order |
| `Roles` | The playlists from the **Roles** tab, in a folder for each dance family. It's left out when you have none |
| `Runs` | Your saved runs, each in the order you built it. It's left out when you have none |

Playlist and track names are written with plain punctuation, because decks can't show the typographic kind. A crate the app calls `Deep House · 118–122` is `Deep House · 118-122` in rekordbox, and curly quotes become straight ones. Artist and album names stay as they're tagged.

[Tempo and Roles](../crates/tempo-and-roles.md) explains how those playlists are made, and [Runs](../playing/runs.md) how to save a run.

## What each track carries

| In rekordbox | What Crate writes |
| --- | --- |
| Title, artist, album, genre | From the file's tags. A track with no title takes its file name |
| BPM | The tempo Crate measured, to two decimal places |
| Key | The Camelot code, such as `8A` |
| Time | The track's length in seconds |
| Colour | The track's energy: blue for the calmest, then turquoise, green, yellow and orange, and red for the most driving |
| Comments | The energy from `E1` to `E10`, `vocal` if Crate hears a voice, and up to two styles, such as `E8 · vocal · Deep House, Tech House` |
| Grouping | The name of the crate the track is in |
| Beat grid | Tempo markers for every track with a steady beat that Crate has analysed for mixing. See [Beat grids](beat-grids.md) |

A track Crate hasn't analysed yet has no BPM, key or time in the file. A track with a beat grid takes its BPM from the grid.

## After you change things

rekordbox reads the file only when you import, so changes in Crate reach it in three steps:

1. Save your changes in Crate with <kbd>F9</kbd>.
2. Write the file again. On the **Library** tab, update the library with the **Export** step ticked, or run `crate export`.
3. In rekordbox, right-click the folder under rekordbox xml › Playlists › Crate and choose Import Playlist again.

[Update your library](../library/updating.md) covers the steps of an update.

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
