---
title: Recipes
summary: Commands in order for the common jobs.
---

These pages write `crate` for short. In a checkout, type `uv run crate`: see [Getting the command](getting-the-command.md).

## First build

1. In the app's Library tab, choose your **Music folders** and, for Discogs styles, save your token. No command sets either. Without the app, use the page [crate review](review.md) serves.
2. Check the library is the one you expect. A new one shows all zeros:

   ```console
   $ crate status
   ```

3. Build it. The first build takes a while:

   ```console
   $ crate all
   ```

4. Check again. `tracks` and `analysed` should be close, and `analysis errors` low:

   ```console
   $ crate status
   ```

If `crate all` stops part way, run it again to carry on.

## After new music

Put the files in a music folder, then:

```console
$ crate all
```

Only new and changed tracks are analysed. Your crate edits stay. Then:

- For rekordbox, import `~/.crate/rekordbox.xml` again. See [rekordbox](../decks/rekordbox.md).
- For a stick, follow [Write a stick safely](#write-a-stick-safely).

## Rebuild the crates only

To sort again without scanning or analysing:

```console
$ crate cluster
$ crate export
```

## Write a stick safely

1. Quit rekordbox.
2. Find the beat grids, so the decks show BPM and sync works. The first run takes hours; you can stop and carry on later:

   ```console
   $ crate grids
   ```

3. Plan the write:

   ```console
   $ crate usb /Volumes/MYSTICK --dry-run
   ```

4. Check the `remove` count and `Remove:` list, read any `Warnings:`, and fix anything under `Would refuse:`. See [crate usb](usb.md#errors).
5. Write it, with the same options:

   ```console
   $ crate usb /Volumes/MYSTICK
   ```

6. Check the `Exported …` line and any `Warnings:`.
7. Run the dry run again. It should show `copy 0, convert 0, remove 0`.
8. Eject the stick in the Finder.

> [!WARNING]
> A stopped write can leave a track half written. Run the same command again and let it finish before you play from the stick.

> [!WARNING]
> Only add `--prune` when the `Remove:` list is what you mean to remove. Those tracks' deck cues go too.

## Put a stick's old library back

```console
$ crate usb /Volumes/MYSTICK --backups
$ crate usb /Volumes/MYSTICK --restore 20261217-104300
```

Leave the time out for the newest. See [Backups](../decks/backups.md).

## Try out a stick's layout without a stick

```console
$ crate usb --stage ~/crate-stick --dry-run
$ crate usb --stage ~/crate-stick
```

`--stage` copies the audio too, so leave room.

## Plan a mix, then render it

1. Prepare the family, so planning doesn't stop to analyse tracks:

   ```console
   $ crate prepare --family House
   ```

2. Check which track your words find:

   ```console
   $ crate next rick wade 2 am detroit
   ```

3. Plan it. This prints the tracklist and renders no audio:

   ```console
   $ crate mix --family House --minutes 45 --arc rise --start rick wade 2 am detroit --plan-only
   ```

4. For another tracklist, add `--seed 1` (or any number).
5. Render it by running the same command without `--plan-only`.
6. List it with `crate mixes`. Plans show as `plan only`.

[crate mix](mix.md) has every option.

## Try things on a copy of your library

```console
$ home="$(mktemp -d)/home"
$ cp -cR ~/.crate "$home"
$ CRATE_HOME="$home" crate status
```

The copy still uses your real music folders and Discogs token, and still writes to a real stick: use `--stage` instead.

## When something's wrong

Start with `crate status`.

| What you see | What to do |
| --- | --- |
| All zeros when you expected tracks | Check `CRATE_HOME` |
| `Found 0 tracks` | Choose music folders in the app's Library tab |
| `… more in folders that aren't there` | Plug in the drive and scan again |
| `… more in folders Crate couldn't read` | Give Crate, or Terminal, access in System Settings › Privacy & Security › Files and Folders, then scan again |
| `… more in folders that are empty now` | See [Music folders](../library/music-folders.md#when-a-folder-is-unreadable-or-empty) |
| `analysis errors` above zero | `crate analyse --retry-errors` |
| `releases with styles` well below `releases` | Check your token, then `crate discogs --retry-missing` |
| `No Discogs token yet` | Save a token in the app. See [Discogs](../library/discogs.md) |
| `Discogs turned down your token` | Save a new token |
| `Crate needs ffmpeg` | `brew install ffmpeg` |
| `Crate needs baken to write USB sticks` | `brew install M-Igashi/tap/baken` |
| `There are no playlists yet` | `crate cluster`, or `crate all` |
| `Couldn't export:` | Fix each reason. See [crate usb](usb.md#errors) |
| `Couldn't make the mix:` | Change what the reason says. Often the family has under 40 tracks, or no track matches your words |
| `This library was made by a newer Crate` | `git pull` in the checkout |
| `CRATE_SORT_HOME is set to …` | See [Getting the command](getting-the-command.md#an-older-library-in-crate-sort) |

A Python error trace's last line says what went wrong. For the app, read the end of `~/.crate/app.log`. See [Troubleshooting](../help/troubleshooting.md).

## See also

- [Getting the command](getting-the-command.md)
- [Using Crate with an agent](agents.md)
- [Updating your library](../library/updating.md)
- [Writing a stick](../decks/writing-a-stick.md)
- [Make a mix](../mixes/make-a-mix.md)
