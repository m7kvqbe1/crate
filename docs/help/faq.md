---
title: Common questions
summary: Short answers, each with a link to the page that covers it.
---

## Beta

### Is Crate finished?

No, it's in beta. Things can change between versions, and you may find bugs. See [Beta](../start/what-crate-is.md#beta).

## Privacy

### Does my music leave my Mac?

No. Everything runs on your Mac. With the Discogs lookup on, Crate sends Discogs each release's artist, title, label and catalogue number. See [What leaves your Mac](licence.md#what-leaves-your-mac).

### Does Crate need the internet?

Only for downloads, Discogs lookups and the new-version check. Everything else works offline.

### Does Crate report how I use it, or check for a new version?

No usage reports. If the **Crate** menu has **Check for New Version…**, Crate asks GitHub once a day, sending nothing about your library. Untick **Check for a new version once a day** in Setup (<kbd>F2</kbd>) to stop it.

### Where is my Discogs token kept?

In a plain text file, `~/.config/discogs/token`. Crate sends it only to Discogs. See [Discogs](../library/discogs.md).

## What it runs on

### Is there a version for Windows or an Intel Mac?

No. Crate needs an Apple silicon Mac on macOS 15 or later.

### Can I use Crate without the app?

Yes. The `crate` command runs each step in Terminal, and `crate review` opens the same interface in a browser. It needs a checkout of the source code and uv. See [Getting the command](../commands/getting-the-command.md).

## Cost and licence

### What does Crate cost?

Nothing. Crate is free software under the AGPL, and a Discogs token is free.

### Can I use Crate commercially?

Crate's licence allows it, but the Essentia models it needs to sort your library are for non-commercial use only. See [The models](licence.md#the-models).

## Your files

### Does Crate change my music files?

No. Crate never writes to, renames, moves or deletes your music. A stick gets copies. See [AIFF or MP3](../decks/aiff-or-mp3.md).

### Where does Crate keep its own files?

Your library is in `~/.crate` and the engine in `~/Library/Application Support/Crate`. See [Files](../reference/files.md) and [Uninstalling](uninstalling.md).

### Are my crate edits backed up?

Crate keeps the last 10 saves of your crate edits and runs, and restores the newest good one if a file is damaged. Nothing else is backed up. See [Upgrading](upgrading.md#what-crate-backs-up-by-itself).

### What happens if I move or rename my music?

Crate knows each track by its full path, so a moved file looks like one track gone and a new one added. See [Music folders](../library/music-folders.md).

### Can I move my library to another Mac?

Yes. Copy `~/.crate` and keep your music at the same paths. See [Moving to another Mac](upgrading.md#moving-to-another-mac).

## rekordbox and the decks

### Do I need rekordbox?

Not for most players. The newest need the stick connected to rekordbox 7.3 or later once after writing. See [Players](../decks/players.md) and [rekordbox](../decks/rekordbox.md).

### Does Crate change my rekordbox collection?

No. rekordbox changes only when you import Crate's `~/.crate/rekordbox.xml`.

### Does a stick need to be empty?

No, but it must be MS-DOS (FAT32). Crate asks before it removes music it didn't put there. See [Writing a stick](../decks/writing-a-stick.md).

## How long things take

### How long does the first launch take?

A few minutes, to download about 1 GB.

### How long does the first build take?

It depends on your library. Analyse shows an estimate, such as `~12 min left`. You can stop and carry on later. See [Updating](../library/updating.md).

### Why is my first mix slow?

Crate finds each track's beats and bars the first time it mixes it, and keeps them. [Preparing](../mixes/preparing.md) does that ahead of time.

### How long does crate grids take?

Hours for a whole library. It carries on where it stopped, so you can run it in parts. See [Beat grids](../decks/beat-grids.md).

## See also

- [Troubleshooting](troubleshooting.md)
- [Licence and privacy](licence.md)
- [What Crate is](../start/what-crate-is.md)
