---
title: Uninstalling
summary: Where Crate keeps things, which of them are your work, and how to remove each.
---

## What's where

| Place | What's in it | Yours? |
| --- | --- | --- |
| `/Applications/Crate.app` | The app | No |
| `~/Library/Application Support/Crate` | The engine, which Crate downloads again | No |
| `~/.crate` | Your library: crate edits, runs, mixes, settings, models, stick backups and the log | **Yes** |
| `~/.config/discogs/token` | Your Discogs token | **Yes** |
| `~/Library/Caches/uk.co.crate.desktop` and `~/Library/WebKit/uk.co.crate.desktop` | What macOS stores for the app's window | No |

Crate never changes your music files. [Files](../reference/files.md) describes everything in these folders.

## Remove the app and keep your library

1. Quit Crate.
2. Drag Crate from Applications to the Bin.
3. Delete `~/Library/Application Support/Crate`. In Finder, press <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> and paste the path.

Reinstall Crate and it opens with everything as you left it.

With Homebrew, `brew uninstall --zap --cask crate` does steps 2 and 3 and removes the window's cache too. It keeps `~/.crate` and your token.

## Remove your library

> [!WARNING]
> Deleting `~/.crate` deletes your crate edits, runs and mixes for good. Copy out anything you want first. Your mixes are in `~/.crate/mixes`.

Deleting it also loses your stick backups (`device`), your music folders and settings, and the analysis in `state.db`, which takes a while to rebuild. Crate downloads or remakes the models, clips and playlists.

Quit Crate, then run:

```console
$ rm -rf ~/.crate
```

If you set `CRATE_HOME`, delete that folder instead, and take the variable out of your shell's start-up file.

### Free some space without losing your work

Quit Crate, then delete any of these:

- `~/.crate/models`. Choose **Download the models** on the **Library** tab to get them back. Until then crates open without styles or dance families, and steps that need a model download it, so you need to be online.
- `~/.crate/snippets`. Crate remakes each clip when you next play it.
- `~/Library/Application Support/Crate`. The next launch downloads about 1 GB again.

## Remove the Discogs token

```console
$ rm ~/.config/discogs/token
```

Delete the `~/.config/discogs` folder too if it's empty and nothing else uses it.

## Remove what macOS stored for the window

Neither folder holds any of your work.

```console
$ rm -rf ~/Library/Caches/uk.co.crate.desktop ~/Library/WebKit/uk.co.crate.desktop
```

## Remove everything

> [!WARNING]
> This deletes your crate edits, runs and mixes along with the app. It can't be undone.

Quit Crate, then run:

```console
$ rm -rf "/Applications/Crate.app"
$ rm -rf "$HOME/Library/Application Support/Crate"
$ rm -rf ~/Library/Caches/uk.co.crate.desktop ~/Library/WebKit/uk.co.crate.desktop
$ rm -rf ~/.crate
$ rm ~/.config/discogs/token
```

## What stays outside your Mac

- **USB sticks** keep their `PIONEER` and `Contents` folders and still play. Erase one in Disk Utility to clear it.
- **rekordbox** keeps what you imported.
- **Discogs** keeps your token valid. Deleting the file doesn't cancel it.

## If you used the command line

Delete the checkout folder, which includes its `.venv`. It shares `~/.crate` and the token with the app, so the steps above cover the rest. Tools you installed yourself, such as uv, ffmpeg and baken, aren't Crate's to remove.

## If you used Crate Sort

`/Applications/Crate Sort.app` and `~/.crate-sort` are from when Crate was called Crate Sort. Crate moves `~/.crate-sort` to `~/.crate` when `~/.crate` doesn't exist, so a `~/.crate-sort` that's still there is an old library Crate isn't using.

## See also

- [Files](../reference/files.md)
- [Upgrading](upgrading.md)
- [Licence and privacy](licence.md)
