---
title: Upgrading
summary: Getting a new version, what it changes, what Crate backs up, moving to another Mac and going back a version.
---

## Getting a new version

New versions usually come out on Mondays. To see yours, press <kbd>F1</kbd>: **Help** opens with a line such as `This is Crate 0.30.1-beta.` If Crate won't start, look in [the log](troubleshooting.md#the-log) for the newest `Crate 0.30.1-beta is starting`.

### From inside Crate

Only a copy whose **Crate** menu has **Check for New Version…** can install new versions. Otherwise, update [by hand](#by-hand).

- **Crate › Check for New Version…**, or **Check for a new version** in **Help**, checks now.
- Crate also checks once a day, but not during setup, on the Welcome screen, or while a restart would lose something. To stop it, untick **Check for a new version once a day** in Setup (<kbd>F2</kbd>).
- When there's a newer version, the menu bar and **Help** say `Crate 0.31.0-beta is available`, with **Restart to update**. Nothing pops up.

**Restart to update** downloads the new version, about 30 MB, checks it was signed with Crate's release key, then replaces the app and reopens it. It's dimmed, and says why, while you have unsaved changes, a stick is being written, a mix is being made or the library is updating.

It can't update a copy running from the DMG, another disk, or a copy macOS moved aside. **Help** then asks you to move Crate to Applications and open it from there.

macOS may ask again for access to your music folders and USB sticks. Allow it as before. [Licence and privacy](licence.md#what-leaves-your-mac) says what checking sends.

### By hand

Download the DMG and replace the app in Applications: see [Install](../start/install.md#getting-a-new-version). This always works, and it's the only way to go back to an older version.

## What a new version changes

Your library is in `~/.crate`, not in the app, so replacing the app leaves it alone. The first time a new version opens:

- **The engine is set up again**, reusing what was already downloaded.
- **The database may be upgraded.** Crate first saves a full copy beside it, named for the old version, such as `~/.crate/state.db.bak-v1`. The upgrade either finishes or changes nothing. No version has upgraded the database yet.

### If you used Crate Sort

Crate used to be Crate Sort, with its library in `~/.crate-sort`. If Crate finds that folder and no `~/.crate`, it renames it to `~/.crate`. If both exist, it uses `~/.crate` and leaves the old one.

### If you already had a Discogs token

The Discogs lookup is now off until you tick **Look up styles on Discogs** on the **Library** tab, even with a token saved. See [Turn the lookup on and off](../library/discogs.md#turn-the-lookup-on-and-off).

### If you imported the Mix folder into rekordbox

The Tempo playlists moved from `Mix` to `Crate › Tempo`. A stick picks up the change at its next write. In rekordbox, [import the playlists again](../decks/rekordbox.md#after-you-change-things) and delete the old `Mix` folder.

## What Crate backs up by itself

| What | Where | How many |
| --- | --- | --- |
| Crate edits, `curated.json` | `~/.crate/backups/curated` | The last 10 saves |
| Runs, `runs.json` | `~/.crate/backups/runs` | The last 10 saves |
| The database, before an upgrade | `~/.crate/state.db.bak-v1` and so on | One per upgrade |
| A USB stick's library, before each write | `~/.crate/device` | See [Backups](../decks/backups.md) |

Nothing else is backed up, including your mixes and settings, so include `~/.crate` in your Mac's backups.

### When a file is damaged

If Crate can't read `curated.json` or `runs.json`, it renames it with `.broken-` and the date and time, and puts the newest good backup in its place. The log says so in a line starting `Couldn't read`.

### Putting an older save back

1. Quit Crate.
2. In `~/.crate/backups/curated` or `~/.crate/backups/runs`, find the save you want. The highest number is the newest.
3. Copy it over `~/.crate/curated.json` or `~/.crate/runs.json`.
4. Open Crate.

Runs come back straight away. Crate edits come back at the next update from the **Library** tab.

> [!NOTE]
> The file you replace becomes the newest save in the same folder, until 10 newer saves push it out.

## Moving to another Mac

Crate knows every track by its full path, so keep your music at the same paths on the new Mac: the same drive names, and the same home folder name if the music is in it.

1. Quit Crate on the old Mac.
2. Copy `~/.crate` to the same place on the new Mac. It's hidden: in Finder, press <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> and paste the path.
3. Copy `~/.config/discogs/token` too, or paste your token again later.
4. Put your music at the same paths.
5. [Install](../start/install.md) Crate and open it.

You can leave out `snippets`, `app.log` and `models`, which Crate remakes or downloads again. Without `device`, you lose the stick backups, and the first write to each stick stops at `files Crate didn't put there`.

If the paths do change, add the new folders on the **Library** tab, remove the old ones marked `missing`, and update. Crate analyses the tracks again as new ones, and your crate edits, runs and mixes don't carry over.

## Going back a version

Once a newer Crate has upgraded the database, older versions won't open it. The app stops with `Crate stopped before it was ready (exit code 1).`, and the log, like the `crate` command, says:

```text
This library was made by a newer Crate. Update Crate to open it.
```

Install the [latest release](https://github.com/m7kvqbe1/crate/releases/latest). Versions that share a database layout can go back and forth freely.

### If you must go back

Putting the pre-upgrade copy back loses everything Crate has scanned, looked up and analysed since.

> [!WARNING]
> This throws away the newer database. Keep the files you move aside until you're sure.

1. Quit Crate.
2. In `~/.crate`, move `state.db` somewhere safe, with `state.db-wal` and `state.db-shm` if they're there.
3. Copy the `state.db.bak-v…` that matches the older version and name the copy `state.db`.
4. Install the older version and open it.

Your crate edits, runs and mixes are in other files and stay as they are.

## See also

- [Install](../start/install.md)
- [What's new](whats-new.md)
- [Files](../reference/files.md)
- [Backups](../decks/backups.md)
- [Uninstalling](uninstalling.md)
