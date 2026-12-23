---
title: Beat grids
summary: A beat grid tells the deck where every beat falls, so it shows the BPM at once and sync and quantise work. Crate finds the grids by itself after each library update.
---

## Why a grid matters

Without a grid, the deck shows a track's BPM only once it has detected it while playing, and sync and quantise can't use it. After a write, Crate warns how many tracks went without:

```text
212 of them have no beat grid in the XML (no TEMPO): players show their BPM only once playing, and quantize and beat sync can't use them
```

Tracks with no beat at all, such as ambient pieces, aren't counted in that warning: a grid would mean nothing for them. The write says how many there were instead:

```text
220 tracks have no beat, so no grid
```

The same grids go into [rekordbox.xml](rekordbox.md).

## Which tracks get one

A track gets a grid once Crate has analysed it and found a beat. Tracks with no beat, or that Crate can't read, get none.

Records played live, or cut from vinyl, often drift in tempo. Crate gives them a grid that follows the drift, bar by bar, the way rekordbox's dynamic analysis does. It checks every grid against where the kick drum lands and keeps it only if it stays in time. Where the kick is too faint to check, it keeps the grid only if it follows the beat closely. Tracks it can't be sure of get no grid rather than a wrong one.

Mixes use only tracks with a steady tempo, so a track with a drifting grid plays fine on the deck but isn't picked for a mix.

## How tracks get analysed

| What you do | What it analyses |
| --- | --- |
| [Update your library](../library/updating.md) | Every track in your playlists, in the background afterwards |
| **Find beat grids** on the **USB** tab (<kbd>G</kbd>) | The same, straight away |
| [Make a mix](../mixes/make-a-mix.md) | The tracks in that mix |
| **Prepare** in [Make a mix](../mixes/preparing.md#prepare-a-family-in-the-app), or [crate prepare](../commands/prepare.md) | One dance family |
| [crate grids](../commands/grids.md) | Every track in your playlists |

Each track is analysed once, and again only if its file changes.

## Find the grids in the app

After each library update, Crate finds the missing grids in the background. Your crates are ready straight away, and a stick written meanwhile gets the grids found so far.

The **USB** tab shows the progress, such as `Finding beat grids: analysing 20/225 tracks, 0.17 a second, about 20 min left`, with **Stop finding grids**. Otherwise it says how many tracks are left, such as `! 1,234 tracks have no beat grid yet.`, with **Find beat grids**.

Stopping, quitting or starting another update keeps what's been found, and the next run carries on. An update pauses it and it resumes afterwards.

## Analyse everything with crate grids

Build your crates first, then run it in Terminal. See [Getting the command](../commands/getting-the-command.md).

```console
$ crate grids
10/2,400 tracks, 0.50 a second, about 1 h 20 min left
```

It skips tracks already analysed and prints its pace every ten tracks.

### How long it takes

Hours for a big library: about half a track a second on an M1 Pro. `--workers` sets how many tracks it analyses at once. The default is a third of your Mac's cores.

### Stopping and carrying on

Press <kbd>Ctrl</kbd>+<kbd>C</kbd> once. It finishes the tracks in progress and stops. Run `crate grids` again to carry on.

### What it says at the end

```text
Analysed 2,393 tracks, 2,204 with a beat grid; 6 couldn't be analysed; 1 track took longer than 10 minutes and will be tried again; 12 tracks couldn't be found
```

Tracks that crashed, timed out or couldn't be found are tried again next run. Ones that couldn't be analysed aren't, unless the file changes.

## Fix a grid by ear

Play a track on the Deck and press **Shift+T**, or click **click off**, to hear its grid as a click over the music, with a higher click on bar 1. If the clicks are off, fix them while it plays:

- **[** and **]** move bar 1 a beat earlier or later.
- **{** and **}** move the whole grid 5 ms earlier or later.
- **<** and **>** halve or double the tempo.
- **No grid** keeps a grid off the stick, and **Use this grid** puts one on a track Crate left without. **Reset** puts the grid back as Crate found it.

Crate keeps your fix when it analyses the track again, and writes it to the stick next time.

## Get the grids onto the stick

1. Let Crate find the grids (the **USB** tab shows them), or run `crate grids`.
2. [Write the stick](writing-a-stick.md) again.
3. Check the warning: fewer tracks should have no beat grid.

For rekordbox, export and import again.

## See also

- [Writing a stick](writing-a-stick.md)
- [On the deck](on-the-deck.md)
- [Preparing ahead](../mixes/preparing.md)
- [How mixing works](../mixes/how-mixing-works.md)
- [crate grids](../commands/grids.md)
