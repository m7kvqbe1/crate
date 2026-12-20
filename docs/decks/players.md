---
title: Players
summary: A Crate stick holds a rekordbox Device Library, which most Pioneer CDJ and XDJ players read directly. The newest players read OneLibrary instead, and need one more step in rekordbox.
---

## Which players read a Crate stick

| Players | Library they read | Waveforms they can show |
| --- | --- | --- |
| CDJ-3000, XDJ-RX3 | Device Library | Blue, RGB and 3-band |
| CDJ-2000NXS2, CDJ-TOUR1, XDJ-1000MK2, XDJ-XZ, XDJ-RX2, XDJ-RR | Device Library | Blue and RGB |
| CDJ-2000NXS, CDJ-900NXS, XDJ-1000, XDJ-700, XDJ-RX and older | Device Library | Blue |
| CDJ-3000X, CDJ-1500X, XDJ-AZ, XDJ-AN, OPUS-QUAD, OMNIS-DUO | OneLibrary only | Blue, RGB and 3-band |

Every Device Library player should read a Crate stick. The players in the last row need the extra step under [OneLibrary players](#onelibrary-players).

The table is drawn from what Pioneer and rekordbox publish about each player, not from tests of a Crate stick. Crate has the stick written with blue, RGB and 3-band waveforms, and each player shows the ones it can. [What has been tried](#what-has-been-tried) says which players have read a stick written this way.

## Device Library and OneLibrary

These are the two kinds of library a Pioneer player looks for on a stick.

- Device Library is the kind Crate writes. It's a file called `export.pdb` in the stick's `PIONEER/rekordbox` folder, with each track's waveforms and beat grid in `PIONEER/USBANLZ`.
- OneLibrary is the kind the newest players read. Crate doesn't write it. rekordbox adds it to a stick, in the same folder.

The **USB** tab says the same in short: `Works with CDJ-3000, XDJ-XZ, XDJ-RX3 and older`, and the newer players `need OneLibrary`.

## OneLibrary players

For a CDJ-3000X, CDJ-1500X, XDJ-AZ, XDJ-AN, OPUS-QUAD or OMNIS-DUO:

1. Write the stick in Crate with rekordbox closed. Crate won't write while rekordbox is running.
2. Open rekordbox 7.3 or later and connect the stick to it once. rekordbox should add OneLibrary from Crate's library.

Do step 2 again after every write. Whenever Crate writes a new library it clears rekordbox's OneLibrary copy from the stick, so a OneLibrary player never reads an old one. Crate keeps the cleared copy in its [backups](backups.md).

> [!NOTE]
> This step hasn't been tried on a real OneLibrary player yet.

## What has been tried

- Only the XDJ-700 has been tried with a Crate stick so far.
- The one stick layout confirmed on it is a FAT32 partition of type 0x0C on a stick with the Master Boot Record scheme. `crate usb` says so when a stick is set up another way: `only an MBR partition of type 0x0C (FAT32 LBA) is confirmed on real XDJ-700s`.
- The OneLibrary step hasn't been tried.
- [baken](https://github.com/M-Igashi/baken), the program that writes the stick for Crate, says on its own page that its sticks have played on a CDJ-3000, CDJ-2000NXS2 players, a CDJ-2000NXS and an XDJ-AZ. Those sticks weren't written by Crate, and the XDJ-AZ read the OneLibrary baken writes, which Crate doesn't ask it for.

The **USB** tab's own advice is `First time? Try a spare stick in the deck before your main one.`

## What the stick has to be

Format the stick as MS-DOS (FAT32), which every Pioneer player reads. Older players like the XDJ-700 can't read exFAT, and none read Mac (APFS) sticks. On a Mac OS Extended stick, players like the CDJ-3000 can't find Crate's library, so Crate won't write one. [Writing a stick](writing-a-stick.md#format-the-stick) has the steps.

Many players can't play FLAC or ALAC, so Crate converts those on the way to the stick. See [AIFF or MP3](aiff-or-mp3.md).

## See also

- [Writing a stick](writing-a-stick.md)
- [On the deck](on-the-deck.md)
- [Backups of a stick](backups.md)
