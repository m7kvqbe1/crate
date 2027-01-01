---
title: Browsing crates
summary: Find your way around the Crates tab, filter and order it, and listen as you go.
---

## The two panes

Open the **Crates** tab with <kbd>Alt</kbd>+<kbd>C</kbd>. Crates are on the left, the open crate's tracks on the right. <kbd>Tab</kbd> or a click switches pane.

![The Crates tab with a crate open: folders of crates with their tempo ranges and track counts on the left, and on the right the crate's energy, its chart of styles, its buttons and its tracks](../img/crates-tab.png "A crate open on the Crates tab")

The **Tracks**, **Tempo**, **Roles** and **Runs** tabs work the same way. To find any track, see [Finding tracks](finding-tracks.md).

## Move around

| Key | In the list of crates | In the tracks |
| --- | --- | --- |
| <kbd>↑</kbd> <kbd>↓</kbd> | Open the crate above or below | Move the highlight |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | Move ten crates | Move a page |
| <kbd>Home</kbd> <kbd>End</kbd> | First or last crate | First or last track |
| <kbd>Enter</kbd> | Go to the tracks | Play |
| <kbd>→</kbd> | Go to the tracks | [What goes next](../playing/what-goes-next.md), as do <kbd>F3</kbd> and <kbd>W</kbd> |
| <kbd>←</kbd> | | Back to the list |

Double-click a track to play it.

## What the list shows

Each row has the crate's name, its [tempo range](how-crates-are-made.md#the-tempo) in BPM (Crates tab only) and its track count. **new** marks crates the latest update made. See [How crates are made](how-crates-are-made.md).

## Filter the list

Press <kbd>/</kbd> and type. Crates whose name or folder contains every word stay. <kbd>Esc</kbd> leaves the box, and <kbd>Esc</kbd> again clears the filter. The filter doesn't look inside crates: to find a track, [search the Tracks tab](finding-tracks.md#search) with <kbd>⌘</kbd>+<kbd>F</kbd>.

## What the track pane shows

Above the tracks: the crate's name, a chart of up to five styles true of most of its tracks, and a line such as `48 tracks, mid energy · 120–126 BPM`. Each bar is the share of tracks that carry or sound like the style, by the rules in [How a crate gets its name](how-crates-are-made.md#how-a-crate-gets-its-name).

| Column | Shows |
| --- | --- |
| **#** | The track's place, or **√** when [marked](editing.md) |
| (unnamed) | **♫** playing, **♪** paused. Click to play or pause |
| **Artist** | The artist |
| **Title** | The title, or the file name |
| **BPM** | Tempo |
| **Key** | Camelot key, such as `8A` |
| **Energy** | Eight blocks, green to red, ranked against your library. Hover for the figure |
| **Styles** | Discogs or genre-tag styles, then up to three heard in the audio. Hover to see which |

Under the tracks: the highlighted track's **Folder**, styles and dance **Family**. On the other tabs the line starts with its **Crate**: click it or press <kbd>G</kbd> to [open the crate](finding-tracks.md#open-a-track-s-crate). A track marked `not in your library` has gone and can't be played.

## Order the tracks

Press <kbd>O</kbd> to step through artist, title, BPM, key, energy and back to the crate's own order (slowest first). <kbd>Shift</kbd>+<kbd>O</kbd> reverses. Clicking a column heading does the same.

Ordering is only a view: it isn't saved. Runs keep their own order: you [move their tracks](../playing/runs.md#move-tracks-up-or-down) instead.

## Listen

| Key | Does |
| --- | --- |
| <kbd>Enter</kbd> | Play the highlighted track, or play or pause the loaded one |
| <kbd>Space</kbd> | Play or pause |
| <kbd>N</kbd> <kbd>P</kbd> | Next or previous track |
| <kbd>A</kbd> | Audition the list from the top |
| <kbd>C</kbd> | Auto-advance on or off |
| <kbd>Shift</kbd>+<kbd>S</kbd> | Shuffle on or off |
| <kbd>-</kbd> <kbd>+</kbd> | Volume |
| <kbd>0</kbd> | Mute |

The **Deck** at the bottom shows what's playing.

### What plays next

The rest of the list, in the order showing. It keeps playing while you browse other crates.

### Auto-advance

On by default: the next track starts when a clip ends. Click **auto-advance** in the Deck, or change **Auto-advance to the next track** in Setup (<kbd>F2</kbd>).

### Shuffle

Off by default. Plays the rest of the list in random order. Click **shuffle** in the Deck to toggle it.

### Clip length

Crate plays a clip from about a third of the way in. Change its length in Setup (<kbd>F2</kbd>) under **Clip length**: **15 seconds**, **30 seconds** (the default), **1 minute**, **2 minutes** or **Full track**.

### Volume

Ten steps. Click or drag the **Volume** bar in the Deck, or click **Volume** to mute.

### Move within a track

Click or drag the progress bar in the Deck. It covers only the clip, so choose **Full track** to reach any point. After a click on the bar, <kbd>←</kbd> and <kbd>→</kbd> move 5 seconds.

## Show a track in Finder

Press <kbd>F</kbd>, or click the folder name under the tracks.

## If a track won't play

The Deck says `Couldn't play that.` and what to check. See [Troubleshooting](../help/troubleshooting.md).

## See also

- [Editing crates](editing.md)
- [What goes next](../playing/what-goes-next.md)
- [The screen](../start/the-screen.md)
- [Settings](../reference/settings.md)
- [Keys](../reference/keys.md)
