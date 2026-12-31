---
title: Settings
summary: Every setting Crate remembers, where to change it and its values.
---

## All the settings

| Setting | Values | Default | Change it |
| --- | --- | --- | --- |
| Clip length | 15 seconds, 30 seconds, 1 minute, 2 minutes or full track | 30 seconds | Setup |
| Crates | About 20, 30, 40, 50, 60 or 80 | About 20 | Setup |
| Auto-advance | On or off | On | Setup, <kbd>C</kbd>, or the Deck |
| Shuffle | On or off | Off | <kbd>Shift</kbd>+<kbd>S</kbd>, or the Deck |
| Text-mode mouse cursor | On or off | Off | Setup |
| Volume | Ten steps | Full | <kbd>-</kbd> and <kbd>+</kbd>, or the **Volume** bar |
| Mute | On or off | Off | <kbd>0</kbd>, or the word **Volume** |
| Zoom | 100% to 200% in steps of 25% | 100% | <kbd>⌘</kbd>+<kbd>=</kbd>, <kbd>⌘</kbd>+<kbd>-</kbd>, <kbd>⌘</kbd>+<kbd>0</kbd> |
| Music folders | 1 to 20 | None | The Library tab or Welcome screen |
| Discogs lookup | On or off | Off. Saving a token turns it on | **Look up styles on Discogs** |
| Daily check for a new version | On or off | On | Setup, in a Mac app that can update itself |
| Phone remote | On or off | Off | Setup |

Changes save straight away. <kbd>F9</kbd> isn't needed.

## The Setup dialog

<kbd>F2</kbd> or <kbd>,</kbd> opens it. **OK** or <kbd>Enter</kbd> applies. **Cancel** or <kbd>Esc</kbd> discards.

![The Setup dialog, with Clip length choices from 15 seconds to Full track, Crates choices from About 20 to About 80, tick boxes for Auto-advance to the next track and Text-mode mouse cursor, and a Phone remote tick box for Control Crate from a phone on the same Wi-Fi](../img/setup-dialog.png "The Setup dialog")

## Clip length

How much of a track plays when you audition it, from about a third of the way in. Short tracks, and **Full track**, play from the start. Applies from the next track. Mixes always play whole.

## Crates

How many crates a sort from scratch aims for. Crate sorts from scratch until you first save, and when you [re-sort](../crates/how-crates-are-made.md#re-sort-from-scratch), getting as close to the number as the music allows. It then merges [look-alike crates](../crates/how-crates-are-made.md#look-alike-crates), so it can end with fewer. [Tools](../crates/how-crates-are-made.md#tools) and Unsorted come on top. Crates you've saved stay as they are. See [How crates are made](../crates/how-crates-are-made.md#how-tracks-are-grouped).

## Auto-advance

Plays the next track when one ends. No effect on mixes.

## Shuffle

Plays the rest of the list in random order. <kbd>N</kbd> and <kbd>P</kbd> follow that order. Not in Setup.

## Text-mode mouse cursor

Draws the pointer as a one-character block.

## Volume and mute

Crate's own volume, separate from your Mac's. <kbd>+</kbd> or <kbd>=</kbd> raises it. Changing the volume unmutes.

## Zoom

Mac app only. Also in the **View** menu. The menu bar shows the level when it isn't 100%. If the screen is too small, Crate uses the largest level that fits and says so, such as `This screen has room for up to 175%`. In a browser through [crate review](../commands/review.md), the browser's zoom applies and isn't saved.

## Music folders

Add with **Add a folder…** or <kbd>A</kbd> on the Library tab. Remove with **✕**. Each must exist and be different. See [Music folders](../library/music-folders.md).

## Discogs lookup

Whether updates look up styles on Discogs. See [Discogs](../library/discogs.md#turn-the-lookup-on-and-off).

## Daily check for a new version

Asks GitHub at most once a day whether a newer Crate exists. Never installs by itself: choose **Restart to update**. Ticking **Check for a new version once a day** asks straight away. See [Getting a new version](../help/upgrading.md#getting-a-new-version) and [what checking sends](../help/licence.md#what-leaves-your-mac).

## Phone remote

Lets a phone on the same Wi-Fi play, pause and pick what plays. Turning it on opens the QR code to pair a phone. See [Phone remote](../playing/phone-remote.md).

## What Crate doesn't keep

Reset each time Crate opens:

- List order, filter and search.
- **Sound** on the USB tab: **Lossless**.
- Update steps: all ticked, **Discogs** only if the lookup is on.
- **Phase** or **Why** in an open mix.
- Choices in **Make a mix**.

The Deck is remembered, in `deck.json`.

## The file

`settings.json` in your [library folder](files.md), shared by the app and the `crate` command.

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
| `crates` | Crates. 20 if missing | `20`, `30`, `40`, `50`, `60` or `80` |
| `roots` | Music folders | 1 to 20 different absolute paths |
| `auto` | Auto-advance | `true` or `false` |
| `textMouse` | Text-mode mouse cursor | `true` or `false` |
| `volume` | Volume | `0` to `1` |
| `muted` | Mute | `true` or `false` |
| `zoom` | Zoom | `1`, `1.25`, `1.5`, `1.75` or `2` |
| `shuffle` | Shuffle | `true` or `false` |
| `discogs` | Discogs lookup | `true` or `false` |
| `newVersions` | Daily check. On if missing | `true` or `false` |
| `phone` | Phone remote | `true` or `false` |
| `newVersionChecked` | Last check, written by Crate | A date and time with a time zone, such as `"2026-12-20T09:30:00Z"` |

Unchanged settings may be missing. To edit by hand, quit Crate first. Invalid entries are ignored and dropped on the next save.

## See also

- [Keys and mouse](keys.md)
- [Where things live](files.md)
- [Music folders](../library/music-folders.md)
