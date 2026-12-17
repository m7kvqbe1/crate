# USB sticks (Pioneer CDJ and XDJ players)

The USB tab, or `crate usb`, writes your playlists onto a stick as a rekordbox Device Library with blue waveforms, and beat grids for the tracks analysed for a mix. Format the stick as MS-DOS (FAT32), which every player reads, with the Master Boot Record scheme.

| Players | Library they read | Waveforms they can show |
| --- | --- | --- |
| CDJ-3000, XDJ-RX3 | Device Library | Blue, RGB and 3-band |
| CDJ-2000NXS2, CDJ-TOUR1, XDJ-1000MK2, XDJ-XZ, XDJ-RX2, XDJ-RR | Device Library | Blue and RGB |
| CDJ-2000NXS, CDJ-900NXS, XDJ-1000, XDJ-700, XDJ-RX and older | Device Library | Blue |
| CDJ-3000X, CDJ-1500X, XDJ-AZ, XDJ-AN, OPUS-QUAD, OMNIS-DUO | OneLibrary only | Blue, RGB and 3-band |

Every Device Library player should read a Crate Dig stick, though only the XDJ-700 has been tried so far. OneLibrary players need one more step: connect the stick to rekordbox 7.3 or later once after writing, and rekordbox should add OneLibrary from Crate Dig's library, though that hasn't been tried yet. Crate Dig clears that copy whenever it writes a new library, so a OneLibrary player never sees an old one.

Before Crate Dig replaces the library on a stick, it keeps a copy of the old one on your Mac, in `~/.crate/device/<stick>/backups`: export.pdb, rekordbox's copy of the library and Crate Dig's record of the stick. It keeps the newest 10, plus the newest that holds rekordbox's copy. `crate usb /Volumes/TOMDJ --backups` lists them, and `crate usb /Volumes/TOMDJ --restore` puts the newest back, or `--restore <time>` the one taken then. A restore backs up the library it replaces first, so you can undo it the same way. It puts back export.pdb and exportExt.pdb but leaves rekordbox's OneLibrary copy on your Mac, so a OneLibrary player never reads an out-of-date library. It keeps Crate Dig's current record of what's on the stick, so the next write doesn't copy tracks again, and it tells you how many tracks in the restored library aren't on the stick any more.

Crate Dig keeps its record of which files on a stick are its own on the stick too, in `PIONEER/.crate/manifest.json`, so a new Mac, or one that has lost `~/.crate`, can still update it. That needs your music in the same folders on the new Mac: if it's somewhere else, Crate Dig can't tell the tracks on the stick are the same ones, and stops rather than remove them all. It only trusts the record while the stick's library is the one Crate Dig last wrote there, and prefers it to an older record on your Mac, so you can update one stick from two Macs. If the library has changed since, Crate Dig leaves the stick alone, as it does with a stick it didn't write.
