---
title: Uninstalling
summary: Every place Crate keeps things on your Mac, which of them hold your own work, and how to remove each one.
---

## What's where

Crate keeps things in five places. Only two of them hold anything you made or typed.

| Place | What's in it | Yours? |
| --- | --- | --- |
| `/Applications/Crate.app` | The app, with its own ffmpeg, baken and uv | No |
| `~/Library/Application Support/Crate` | The engine the app downloaded: Python, the audio libraries and the download cache | No. Crate downloads it again |
| `~/.crate` | Your library: the database, crate edits, runs, mixes, settings, models, stick backups and the log | **Yes** |
| `~/.config/discogs/token` | Your Discogs token | **Yes** |
| `~/Library/Caches/uk.co.crate.desktop` and `~/Library/WebKit/uk.co.crate.desktop` | What macOS stores for the app's window | No |

Crate never changes your music files, so there's nothing to undo in your music folders.

[Files](../reference/files.md) describes every file in these folders.

## Remove the app and keep your library

Do this if you might come back, or want to install Crate afresh.

1. Quit Crate.
2. Drag Crate from Applications to the Bin.
3. Delete `~/Library/Application Support/Crate`. In Finder, press <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> and paste the path to get there.

Your library in `~/.crate` and your Discogs token stay. Install Crate again and it opens with everything as you left it.

If you installed Crate with Homebrew, `brew uninstall --zap --cask crate` does steps 2 and 3, and also removes what macOS stores for the app's window. It leaves `~/.crate` and your Discogs token too.

## Remove your library

`~/.crate` holds everything Crate knows about your music and everything you've made with it.

| In `~/.crate` | What you lose by deleting it |
| --- | --- |
| `curated.json`, `runs.json`, `backups` | Your crate edits and your runs, with their last 10 saves. These can't be rebuilt |
| `mixes` | Every mix you've made: the MP3, the cue sheet and the tracklist |
| `device` | The backups of each USB stick's library, and Crate's record of what's on each stick |
| `state.db`, and any `state.db.bak-v1` beside it | What Crate found by scanning, looking up and analysing your tracks. It can be rebuilt, but the analysis takes time |
| `playlists.json`, `rekordbox.xml` | The crates and playlists as last built, and the file rekordbox reads. An update makes them again |
| `settings.json`, `deck.json` | Your music folders and settings, and what was on the deck |
| `models` | The analysis and mixing models. Crate downloads them again |
| `snippets` | Clips made for playing. Crate remakes them |
| `app.log`, `app.log.1` | The log |

> [!WARNING]
> Deleting `~/.crate` deletes your crate edits, your runs and your mixes. Copy out anything you want first. Your mixes are in `~/.crate/mixes`.

To remove it, quit Crate, then run this in Terminal:

```console
$ rm -rf ~/.crate
```

If you set `CRATE_HOME`, your library is in that folder instead. Delete that folder, and take the variable out of your shell's start-up file.

### Free some space without losing your work

You can delete these while keeping the rest. Quit Crate first.

- `~/.crate/models`: choose **Download the models** on the **Library** tab to get them back. Until then your crates still open, without the styles Crate heard or the dance families, and each step that needs a model downloads it as it goes, so you need to be online.
- `~/.crate/snippets`: Crate remakes a clip the next time you play that track.
- `~/Library/Application Support/Crate`: the app sets its engine up again the next time it opens, which downloads about 1 GB.

## Remove the Discogs token

Crate saves your token as plain text in `~/.config/discogs/token`. Delete the file:

```console
$ rm ~/.config/discogs/token
```

The `~/.config/discogs` folder is left behind if Crate made it. Delete it too if it's empty and nothing else uses it.

## Remove what macOS stored for the window

macOS keeps a cache and web storage for the app's window under the app's identifier, `uk.co.crate.desktop`. Neither holds any of your work.

```console
$ rm -rf ~/Library/Caches/uk.co.crate.desktop ~/Library/WebKit/uk.co.crate.desktop
```

## Remove everything

> [!WARNING]
> This deletes your crate edits, runs and mixes along with the app. It can't be undone.

Quit Crate, then run these in Terminal:

```console
$ rm -rf "/Applications/Crate.app"
$ rm -rf "$HOME/Library/Application Support/Crate"
$ rm -rf ~/Library/Caches/uk.co.crate.desktop ~/Library/WebKit/uk.co.crate.desktop
$ rm -rf ~/.crate
$ rm ~/.config/discogs/token
```

## What stays outside your Mac

- **USB sticks.** A stick Crate wrote keeps its `PIONEER` and `Contents` folders and plays as before. To clear one, erase it in Disk Utility.
- **rekordbox.** What you imported into rekordbox is rekordbox's own and stays. The file it imports from, `~/.crate/rekordbox.xml`, goes when you delete `~/.crate`.
- **Discogs.** Deleting the token file doesn't cancel the token. It stays valid on your Discogs account.

## If you used the command line

The `crate` command runs from a checkout of the source code. Delete the checkout folder to remove it, including the `.venv` folder inside it that holds the Python libraries. It shares `~/.crate` and the Discogs token with the app, so the steps above cover the rest.

Tools you installed yourself for the command line, such as uv, ffmpeg and baken from Homebrew, aren't Crate's to remove.

## If you used Crate Sort

Crate used to be called Crate Sort. If you still have `/Applications/Crate Sort.app` or a `~/.crate-sort` folder, they're from that version. Crate moves `~/.crate-sort` to `~/.crate` by itself when `~/.crate` doesn't exist, so a `~/.crate-sort` that's still there is an older library Crate isn't using.

## See also

- [Files](../reference/files.md)
- [Upgrading](upgrading.md)
- [Licence and privacy](licence.md)
