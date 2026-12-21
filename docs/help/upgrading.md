---
title: Upgrading
summary: What a new version does to your library, what Crate backs up by itself, how to move to another Mac, and why you can't go back a version once the database has changed.
---

## Getting a new version

New versions usually come out on Mondays. A copy of Crate that can install new versions looks for one once a day unless you turn that off. Any other copy never looks, so [What's new](whats-new.md) is where to find the releases.

To see which version you have, press <kbd>F1</kbd> or <kbd>?</kbd>. **Help** opens with a line such as `This is Crate 1.11.1.`, with your own version number. If Crate won't start, look in [the log](troubleshooting.md#the-log) for the newest line that reads `Crate 1.11.1 is starting`.

### From inside Crate

If the **Crate** menu has **Check for New Version…**, your copy of Crate can install a new version itself. A copy without that menu item can't: get the new version [by hand](#by-hand).

- **Crate › Check for New Version…** asks straight away. The menu bar then says `Crate is up to date`, or why it couldn't check, such as when the Mac is offline. **Help** has the same check as **Check for a new version**.
- Crate also asks by itself, at most once a day. It waits while it sets up its engine, while the Welcome screen is open and while anything listed below would stop a restart. To stop it, untick **Check for a new version once a day** in Setup (<kbd>F2</kbd>) and press **OK**. Ticking it again asks straight away. With it off, the menu item and **Help** still check when you ask.
- When there's a newer version, the menu bar says `Crate 1.19.0 is available`, with **Restart to update** beside it, and **Help** says the same. Crate offers only the newest version, never an older one, and nothing pops up.

**Restart to update** downloads the new version, about 30 MB, and checks it was signed with Crate's release key. Then it stops Crate's engine, puts the new version in place of the app and opens it. Crate won't restart while you have unsaved changes, a stick is being written, a mix is being made or the library is being updated. The button is dimmed while any of those is going on, and says why, such as `Crate can't restart yet, because of unsaved changes.` Save, or let it finish, and try again.

Crate can't put a new version in place of itself while it runs straight from the DMG or another disk, or from a copy macOS moved aside. Then the menu bar has no **Restart to update**, and **Help** asks you to move Crate to Applications, open it from there and try again. If macOS asks for an administrator's password to replace the app, cancelling leaves the version you have.

macOS shouldn't ask you to click **Open Anyway** for a version Crate installed itself. Until Crate is signed by Apple, though, macOS treats each new version as a new app, so it may ask again for access to your music folders and USB sticks. Allow it as you did before.

[Licence and privacy](licence.md#what-leaves-your-mac) says what checking sends and where.

### By hand

Download the DMG and replace the app in Applications. [Install](../start/install.md#getting-a-new-version) has the steps. This always works, and it's how to go back to an older version, which Crate never installs itself.

## What a new version changes

Replacing the app leaves your library alone. Your music folders, crates, runs, mixes and settings live in `~/.crate`, not in the app.

Two things happen the first time you open a new version.

- **The engine is set up again.** The window says `Setting up the new version of Crate`. Crate reuses what it already downloaded, then removes the old engine.
- **The database may be upgraded.** Crate keeps what it knows about your tracks in `~/.crate/state.db`. When a new version needs to change how that file is laid out, it changes it the first time it opens it.

### The copy made before a database upgrade

Before Crate changes the database, it saves a complete copy beside it. The copy is named for the database version it came from, so the first one is `~/.crate/state.db.bak-v1`.

The upgrade either finishes or changes nothing. If it fails part way, Crate undoes it and your database is as it was.

So far no version of Crate has changed the database, so you won't find a `.bak` file yet.

### If you used Crate Sort

Crate used to be called Crate Sort and kept its library in `~/.crate-sort`. The first time Crate starts and finds that folder but no `~/.crate`, it renames it to `~/.crate`. The log notes `Moved the library from ~/.crate-sort to …`, and the `crate` command prints `Moved your library from ~/.crate-sort to …`.

If both folders exist, Crate uses `~/.crate` and leaves the old one where it is.

### If you already had a Discogs token

Crate used to look up every release on Discogs whenever a token was saved. Now the lookup is off until you tick **Look up styles on Discogs** on the **Library** tab, even if a token is already saved. Until you do, updates start with the **Discogs** step unticked and `crate all` skips it. [Turn the lookup on and off](../library/discogs.md#turn-the-lookup-on-and-off) has the details.

### If you imported the Mix folder into rekordbox

The Tempo playlists used to go to rekordbox and USB sticks in a folder called `Mix`. Now they're in `Crate › Tempo`. A stick picks up the new name at its next write. In rekordbox, import the playlists again as [rekordbox](../decks/rekordbox.md#after-you-change-things) describes, then delete the `Mix` folder you imported before.

## What Crate backs up by itself

| What | Where the copies go | How many are kept |
| --- | --- | --- |
| Your crate edits, `curated.json` | `~/.crate/backups/curated` | The last 10 saves |
| Your runs, `runs.json` | `~/.crate/backups/runs` | The last 10 saves |
| The database, before an upgrade | `~/.crate/state.db.bak-v1` and so on | One each time it's upgraded |
| The library on a USB stick, before each write | `~/.crate/device` | See [Backups](../decks/backups.md) |

Crate adds a copy each time you save something different from the last copy. The files are numbered in order and carry the date and time of the save, in UTC, such as `12-20261219-140233-512345.json`.

Nothing else is backed up. Crate keeps no copies of your mixes, your settings, the database between upgrades, or your music. Include `~/.crate` in whatever backs up your Mac.

### When a file is damaged

If Crate can't read `curated.json` or `runs.json`, it moves the damaged file aside as `curated.json.broken-` or `runs.json.broken-` followed by the date and time, and puts the newest good backup in its place. If there's no good backup, it starts with none and leaves the damaged file beside it. Either way the log says so, in a line that starts `Couldn't read`.

### Putting an older save back

1. Quit Crate.
2. Open `~/.crate/backups/runs` or `~/.crate/backups/curated` and find the save you want. The highest number is the newest.
3. Copy it over `~/.crate/runs.json` or `~/.crate/curated.json`.
4. Open Crate.

Runs come back straight away. Crate edits come back the next time the Cluster step runs, so update the library from the **Library** tab.

> [!NOTE]
> What you replace isn't lost. It's the highest-numbered save in the same folder, until 10 newer saves push it out.

## Moving to another Mac

Crate records every track by its full path, such as `/Volumes/Music/House/track.flac`. Everything it knows, and everything you've made, points at those paths. A move goes cleanly when the music ends up at the same paths on the new Mac: the same drive names, and the same home folder name if the music is in your home folder.

1. On the old Mac, quit Crate.
2. Copy the whole `~/.crate` folder to the same place on the new Mac. The folder is hidden: in Finder, press <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> and paste the path.
3. Copy `~/.config/discogs/token` too, if you use Discogs. Or paste the token again on the new Mac.
4. Put your music at the same paths.
5. [Install](../start/install.md) Crate on the new Mac and open it.

You don't need to copy `~/Library/Application Support/Crate`. The new Mac downloads its own engine.

| In `~/.crate` | Worth copying? |
| --- | --- |
| `state.db`, `curated.json`, `runs.json`, `playlists.json`, `settings.json`, `deck.json`, `rekordbox.xml`, `backups`, `mixes` | Yes. This is your library and your work |
| `device` | Yes, if you want the stick backups and want Crate to remember what's already on each stick. Without it, the first write to each stick stops at `files Crate didn't put there`, and once you let it go ahead it converts the lossless tracks again |
| `models` | Optional. Without them, choose **Download the models** on the **Library** tab. Until then your crates open without the styles Crate heard or the dance families, and each step that needs a model downloads it as it goes |
| `snippets` | No. Crate remakes clips as you play |
| `app.log`, `app.log.1` | No |

If the paths change, open the **Library** tab, add the new folders under **Music folders**, then remove the old ones, which show `missing`, and update. Crate treats the tracks as new, analyses them again and sorts crates from scratch. Your crate edits, runs and mixes name the old paths, so they don't carry over.

## Going back a version

Once a newer Crate has upgraded the database, older versions refuse to open it. In the app the start screen shows `Crate stopped before it was ready (exit code 1).` with this among the last lines of the log, and the `crate` command prints the same line:

```text
This library was made by a newer Crate. Update Crate to open it.
```

An older version doesn't know the new layout. It stops instead of reading or writing a database it can't understand. The fix is to install the [latest release](https://github.com/m7kvqbe1/crate/releases/latest).

Between versions that share a database layout you can go back freely. Nothing is upgraded, so nothing blocks you.

### If you must go back

The copy made before the upgrade is your database as the older version left it. Putting it back loses everything Crate has scanned, looked up and analysed since.

> [!WARNING]
> This throws away the newer database. Keep the files you move aside until you're sure.

1. Quit Crate.
2. In `~/.crate`, move `state.db` somewhere safe, along with `state.db-wal` and `state.db-shm` if they're there.
3. Copy `state.db.bak-v1`, or whichever copy matches the version you're going back to, and name the copy `state.db`.
4. Install the older version and open it.

Your crate edits, runs and mixes are in other files and stay as they are.

## See also

- [Install](../start/install.md)
- [What's new](whats-new.md)
- [Files](../reference/files.md)
- [Backups](../decks/backups.md)
- [Uninstalling](uninstalling.md)
