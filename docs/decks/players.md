---
title: Players
summary: Most Pioneer CDJ and XDJ players read a Crate stick directly. The newest read OneLibrary instead, and need one more step in rekordbox.
---

## Which players read a Crate stick

| Players | Library they read | Waveforms they show |
| --- | --- | --- |
| CDJ-3000, XDJ-RX3 | Device Library | Blue, RGB and 3-band |
| CDJ-2000NXS2, CDJ-TOUR1, XDJ-1000MK2, XDJ-XZ, XDJ-RX2, XDJ-RR | Device Library | Blue and RGB |
| CDJ-2000NXS, CDJ-900NXS, XDJ-1000, XDJ-700, XDJ-RX and older | Device Library | Blue |
| CDJ-3000X, CDJ-1500X, XDJ-AZ, XDJ-AN, OPUS-QUAD, OMNIS-DUO | OneLibrary only | Blue, RGB and 3-band |

The table comes from Pioneer's published specs, not from tests. See [What has been tried](#what-has-been-tried).

## Device Library and OneLibrary

Crate writes a Device Library (`PIONEER/rekordbox/export.pdb`). It doesn't write OneLibrary: rekordbox adds that.

## OneLibrary players

1. Write the stick in Crate, with rekordbox closed.
2. Connect the stick to rekordbox 7.3 or later once. It should add OneLibrary.

Repeat step 2 after every write. Each write clears the old OneLibrary copy, and keeps it in the [backup](backups.md).

> [!NOTE]
> This hasn't been tried on a real OneLibrary player yet.

## What has been tried

- Only the XDJ-700, with a FAT32 (type 0x0C) partition on a Master Boot Record stick.
- [baken](https://github.com/M-Igashi/baken), which writes the stick, reports its own sticks playing on CDJ-3000, CDJ-2000NXS2, CDJ-2000NXS and XDJ-AZ players.

Try a spare stick in the deck before your main one.

## What the stick has to be

MS-DOS (FAT32). See [Format the stick](writing-a-stick.md#format-the-stick).

## See also

- [Writing a stick](writing-a-stick.md)
- [On the deck](on-the-deck.md)
- [Backups of a stick](backups.md)
