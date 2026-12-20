---
title: Settings
summary: Every setting Crate remembers, where you change it and the values it takes. All of them are saved in one file, settings.json, in your library folder.
---

## All the settings

| Setting | Values | To begin with | Where you change it |
| --- | --- | --- | --- |
| Clip length | 15 seconds, 30 seconds, 1 minute, 2 minutes or the full track | 30 seconds | The Setup dialog |
| Auto-advance | On or off | On | The Setup dialog, <kbd>C</kbd>, or a click on the Deck |
| Shuffle | On or off | Off | <kbd>Shift</kbd>+<kbd>S</kbd>, or a click on the Deck |
| Text-mode mouse cursor | On or off | Off | The Setup dialog |
| Volume | Ten steps from silent to full | Full | <kbd>-</kbd> and <kbd>+</kbd>, or the **Volume** bar on the Deck |
| Mute | On or off | Off | <kbd>0</kbd>, or a click on the word **Volume** |
| Zoom | 100%, 125%, 150%, 175% or 200% | 100% | <kbd>⌘</kbd>+<kbd>=</kbd>, <kbd>⌘</kbd>+<kbd>-</kbd> and <kbd>⌘</kbd>+<kbd>0</kbd> in the Mac app |
| Music folders | 1 to 20 folders | None | The Library tab and the Welcome screen |
| Discogs lookup | On or off | Off. Saving a token turns it on | **Look up styles on Discogs** on the Library tab and the Welcome screen |
| Daily check for a new version | On or off | On | The Setup dialog, in a Mac app that can install new versions |

Crate saves a setting as soon as you change it. There's nothing to save by hand, and <kbd>F9</kbd> isn't involved.

## The Setup dialog

Press <kbd>F2</kbd> or <kbd>,</kbd> in any tab. The dialog holds **Clip length** and, under **Options**, two tick boxes: **Auto-advance to the next track** and **Text-mode mouse cursor**. In a Mac app that can install new versions, a third, **Check for a new version once a day**, follows them, with a line saying it doesn't tell GitHub which version you have or anything about your library. <kbd>Enter</kbd> or **OK** applies your choices. <kbd>Esc</kbd> or **Cancel** leaves everything as it was.

![The Setup dialog, with Clip length choices from 15 seconds to Full track, and tick boxes for Auto-advance to the next track and Text-mode mouse cursor](../img/setup-dialog.png "The Setup dialog")

## Clip length

How much of a track plays when you audition it. A clip starts about a third of the way into the track. A track no more than twice as long as the clip plays its clip from the start. **Full track** plays the whole track from the start.

A change takes effect from the next track you play. The Deck shows the length in use, such as `30 second clips` or `full tracks`. Mixes aren't clipped: a mix always plays whole.

## Auto-advance

With auto-advance on, the next track in the list starts when a track or clip ends. With it off, playing stops there. <kbd>C</kbd> switches it from any tab, and so does a click on **auto-advance on** or **auto-advance off** on the Deck. It has no effect while a mix is playing.

## Shuffle

With shuffle on, Crate plays the rest of the list in a random order, and <kbd>N</kbd> and <kbd>P</kbd> step through that order. <kbd>Shift</kbd>+<kbd>S</kbd> switches it, and so does a click on **shuffle on** or **shuffle off** on the Deck. Shuffle isn't in the Setup dialog.

## Text-mode mouse cursor

Hides the usual pointer and draws a block the size of one character, which moves a character at a time. Clicking works as before.

## Volume and mute

The volume has ten steps. <kbd>-</kbd> turns it down a step and <kbd>+</kbd> or <kbd>=</kbd> turns it up. You can also click or drag along the **Volume** bar on the Deck. <kbd>0</kbd> mutes and unmutes, as does a click on the word **Volume**. Changing the volume while muted turns the sound back on.

This is Crate's own volume, separate from your Mac's.

## Zoom

In the Mac app, <kbd>⌘</kbd>+<kbd>=</kbd> zooms in, <kbd>⌘</kbd>+<kbd>-</kbd> zooms out and <kbd>⌘</kbd>+<kbd>0</kbd> goes back to 100%. The same three are in the **View** menu as **Zoom In**, **Zoom Out** and **Actual Size**. While the zoom isn't 100%, the menu bar shows the level beside the clock.

If the window is too small for the new level, Crate makes it bigger. If your screen is too small for it, Crate stays at the largest level that fits and says so, for example `This screen has room for up to 175%`. Crate goes back to your saved zoom each time it opens.

When you use the interface in a browser through [crate review](../commands/review.md), the zoom keys are the browser's own and Crate doesn't remember the level.

## Music folders

The folders Crate scans for music. Add one with **Add a folder…** or <kbd>A</kbd> on the Library tab, and stop using one with the **✕** beside it. Crate needs at least one folder, so the **✕** is dimmed while only one is listed. You can have up to 20, and each has to be a different folder that exists.

[Music folders](../library/music-folders.md) covers what happens to your tracks when you add or remove one.

## Discogs lookup

Whether updates look up each release's styles on Discogs. It's off to begin with, and saving a Discogs token turns it on. [Discogs](../library/discogs.md#turn-the-lookup-on-and-off) says what changes when it's off.

## Daily check for a new version

Whether the Mac app asks GitHub once a day if there's a newer Crate. It's on to begin with: untick **Check for a new version once a day** in Setup and press **OK** to stop it, and tick it again to ask straight away. It never installs anything by itself: a new version waits for you to choose **Restart to update**. Crate keeps the time it last asked, so it asks at most once a day however often you open it. It's only in Setup in a copy of Crate that can install new versions, and never in a browser. [Getting a new version](../help/upgrading.md#getting-a-new-version) covers the rest, and [Licence and privacy](../help/licence.md#what-leaves-your-mac) what checking sends.

## What Crate doesn't keep

These go back to where they began each time you open Crate:

- The order you sorted a list into, and the filter.
- **Sound** on the USB tab, which begins at **Lossless**.
- The steps ticked for a library update. All of them begin ticked, apart from **Discogs**, which begins ticked only while the Discogs lookup is on.
- Whether an open mix shows **Phase** or **Why**.
- What you last chose in **Make a mix**.

Crate does remember what was on the Deck, and how far in, so you can carry on where you stopped. That's kept in `deck.json`, not with the settings.

## The file

Settings are saved in `settings.json` in your library folder, which is `~/.crate` unless you've set [`CRATE_HOME`](environment.md). The app and the `crate` command share the file: the command reads its music folders from it.

```text
{
 "clip": 30,
 "roots": [
  "/Users/you/Music"
 ],
 "auto": true,
 "textMouse": false,
 "volume": 0.8,
 "muted": false,
 "zoom": 1.25,
 "shuffle": false,
 "discogs": true
}
```

| Name | Setting | Values |
| --- | --- | --- |
| `clip` | Clip length | `15`, `30`, `60`, `120` or `"full"` |
| `roots` | Music folders | A list of 1 to 20 different folders, each written as a full path from `/` |
| `auto` | Auto-advance | `true` or `false` |
| `textMouse` | Text-mode mouse cursor | `true` or `false` |
| `volume` | Volume | A number from `0` to `1` |
| `muted` | Mute | `true` or `false` |
| `zoom` | Zoom | `1`, `1.25`, `1.5`, `1.75` or `2` |
| `shuffle` | Shuffle | `true` or `false` |
| `discogs` | Discogs lookup | `true` or `false` |
| `newVersions` | Daily check for a new version. Left out, it's on | `true` or `false` |
| `newVersionChecked` | When the daily check last asked. Crate writes it | A date and time with a time zone, such as `"2026-12-20T09:30:00Z"` |

A setting you've never changed may not be in the file. You shouldn't need to edit it by hand. If you do, quit Crate first, because the app reads the file when it opens. Crate ignores any name or value that doesn't fit the table, uses the starting value in its place, and drops the entry the next time it saves a setting.

## See also

- [Keys and mouse](keys.md)
- [Where things live](files.md)
- [Music folders](../library/music-folders.md)
