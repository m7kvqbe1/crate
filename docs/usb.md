# USB sticks (Pioneer CDJ and XDJ players)

The USB tab, or `crate usb`, writes your playlists onto a stick as a rekordbox Device Library with waveforms, and beat grids for the tracks analysed for a mix. Crate hands the writing to [baken](https://github.com/M-Igashi/baken) (`brew install M-Igashi/tap/baken`), which copies only the audio that changed and takes off what the playlists no longer hold. FLAC and ALAC, which many players can't play, go onto the stick as AIFF: Crate converts them on your Mac in batches that fit its free space (keeping 10 GB spare), puts each batch on the stick and deletes it from the Mac, so the stick holds the only AIFF copy. Each AIFF's name starts with a short code for its source's path, so two tracks never end up with the same file and a changed source replaces its old copy under the same name. Later writes keep that copy until the source changes or the copy goes missing, and keep it too when a changed source can't be converted. `--format mp3` makes every track a 320 kbps MP3 instead. Format the stick as MS-DOS (FAT32), which every player reads, with the Master Boot Record scheme.

| Players | Library they read | Waveforms they can show |
| --- | --- | --- |
| CDJ-3000, XDJ-RX3 | Device Library | Blue, RGB and 3-band |
| CDJ-2000NXS2, CDJ-TOUR1, XDJ-1000MK2, XDJ-XZ, XDJ-RX2, XDJ-RR | Device Library | Blue and RGB |
| CDJ-2000NXS, CDJ-900NXS, XDJ-1000, XDJ-700, XDJ-RX and older | Device Library | Blue |
| CDJ-3000X, CDJ-1500X, XDJ-AZ, XDJ-AN, OPUS-QUAD, OMNIS-DUO | OneLibrary only | Blue, RGB and 3-band |

Every Device Library player should read a Crate stick, though only the XDJ-700 has been tried so far. OneLibrary players need one more step: connect the stick to rekordbox 7.3 or later once after writing, and rekordbox should add OneLibrary from Crate's library, though that hasn't been tried yet. Crate clears that copy whenever it writes a new library, so a OneLibrary player never sees an old one.

Before Crate replaces the library on a stick, it keeps a copy of the old one on your Mac, in `~/.crate/device/<stick>/backups`: export.pdb and rekordbox's copy of the library. It keeps the newest 10, plus the newest that holds rekordbox's copy. `crate usb /Volumes/TOMDJ --backups` lists them, and `crate usb /Volumes/TOMDJ --restore` puts the newest back, or `--restore <time>` the one taken then. A restore backs up the library it replaces first, so you can undo it the same way. It puts back export.pdb and exportExt.pdb but leaves rekordbox's OneLibrary copy on your Mac, so a OneLibrary player never reads an out-of-date library, and it tells you how many tracks in the restored library aren't on the stick any more.

Tracks whose music can't be found, say on a drive that isn't plugged in, stay on the stick as the last write left them. If a write would take more than a tenth of a stick's tracks off, or all of them, or any file in its `Contents` folder that Crate didn't put there (another rekordbox library, or music copied on by hand), Crate stops and asks first (`--prune` in `crate usb`). Stopping a write part way can leave a track half written, so write the stick again before you play from it.
