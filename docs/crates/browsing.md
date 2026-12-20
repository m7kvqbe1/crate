---
title: Browsing crates
summary: The Crates tab lists your crates on the left and the tracks of the open crate on the right. Move around with the keyboard, filter and order what you see, and listen to clips as you go.
---

## The two panes

Open the **Crates** tab with <kbd>Alt</kbd>+<kbd>C</kbd>. The left pane lists your crates under their folders. The right pane shows the tracks of the crate that is open. One pane has the keys at a time: <kbd>Tab</kbd> switches between them, and so does a click.

![The Crates tab with a crate open: folders of crates with their tempo ranges and track counts on the left, and the crate's tracks on the right under its buttons](../img/crates-tab.png "A crate open on the Crates tab")

The **Tempo**, **Roles** and **Runs** tabs work the same way. Everything on this page applies to them too, except where it says otherwise.

## Move around

In the list of crates:

| Key | What it does |
| --- | --- |
| <kbd>↑</kbd> <kbd>↓</kbd> | Open the crate above or below |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | Move ten crates |
| <kbd>Home</kbd> <kbd>End</kbd> | Go to the first or last crate |
| <kbd>Enter</kbd> or <kbd>→</kbd> | Go to the tracks |

In the tracks:

| Key | What it does |
| --- | --- |
| <kbd>↑</kbd> <kbd>↓</kbd> | Move the highlight |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | Move a page |
| <kbd>Home</kbd> <kbd>End</kbd> | Go to the first or last track |
| <kbd>←</kbd> | Go back to the list |
| <kbd>→</kbd> or <kbd>F3</kbd> | See [what goes next](../playing/what-goes-next.md) after the highlighted track |

A click highlights a track, and a double-click plays it.

## What the list shows

Each row has the crate's name, its tempo range in BPM, and the number of tracks in it. The other tabs leave the tempo range out. A crate marked **new** was made by the latest library update. [How crates are made](how-crates-are-made.md) explains the names and the folders.

The bottom edge of the pane counts the crates showing, such as `12 of 48`.

## Filter the list

Press <kbd>/</kbd> and type. The list keeps the crates whose name or folder contains every word you typed, in any order and in capitals or not.

While you type, <kbd>↑</kbd> and <kbd>↓</kbd> still open crates and <kbd>Enter</kbd> goes to the tracks. <kbd>Esc</kbd> leaves the filter box with the filter still on, and <kbd>Esc</kbd> again clears it. The filter also clears when you change tab.

## What the track pane shows

Above the tracks:

- The folder and the crate's name.
- A chart of the crate's styles, up to five. Each bar is that style's strength against the leading style, which is 100%.
- A line such as `48 tracks, mid energy · 120–126 BPM`. The energy is low, mid or high, compared with the rest of your library.

A crate you saved before the latest update has no chart and no energy level: see [what a rebuild keeps](how-crates-are-made.md#what-a-rebuild-keeps).

Each track has these columns:

| Column | What it shows |
| --- | --- |
| **#** | The track's place in the list, or **√** when the track is [marked](editing.md) |
| (unnamed) | **♫** on the track that is playing, **♪** when it's paused. Click here to play or pause the track |
| **Artist** | The artist |
| **Title** | The title, or the file's name when the track has no title tag |
| **BPM** | The tempo, to one decimal place |
| **Key** | The key as a Camelot code, such as `8A`. Empty when Crate couldn't tell |
| **Energy** | A meter of eight blocks, from green through yellow to red. It ranks the track against the rest of your library on loudness, danceability and how busy it is. Rest the pointer on it for the figure, from 0 to 1 |
| **Styles** | The styles Discogs lists for the release, then up to three styles heard in the audio. Rest the pointer on a style to see which kind it is. A track with no Discogs styles shows the genre from its tags in their place, marked `From the genre tag` |

Under the tracks, a line gives the highlighted track's **Folder**, its listed styles and its dance **Family**, when it has them. The styles are headed **Discogs** when they came from Discogs, or **Genre** when they came from the track's genre tag. The bottom edge of the pane shows where the highlight is and how many tracks are marked, such as `3 / 48 · 2 marked`.

A track whose file has left your library since the list was made shows its file name and `not in your library`. It can't be played.

## Order the tracks

A crate's own order is by tempo, slowest first. To look at it another way, press <kbd>O</kbd>. Each press moves on to the next column, and one more press after the last goes back to the list's own order:

| Press | Order |
| --- | --- |
| 1 | By artist, A to Z |
| 2 | By title, A to Z |
| 3 | By BPM, slowest first |
| 4 | By key, 1A to 12B |
| 5 | By energy, lowest first |
| 6 | The list's own order |

<kbd>Shift</kbd>+<kbd>O</kbd> reverses the order you're in. You can also click a column heading: once for that column, again to reverse it, and a third time for the list's own order. An arrow beside the heading shows which column is in use and which way.

Tracks with nothing in the column, such as a track with no key, go to the end.

The order is only a way of looking. It doesn't change the crate, it isn't saved, and it stays as you move from crate to crate in the same tab. The **Runs** tab has no ordering, because a run keeps the order you built it in.

## Listen

| Key | What it does |
| --- | --- |
| <kbd>Enter</kbd> | Play the highlighted track. On the track that's loaded, play or pause it |
| <kbd>Space</kbd> | Play or pause. With nothing loaded, play the list from the top |
| <kbd>N</kbd> <kbd>P</kbd> | Next or previous track |
| <kbd>A</kbd> | Audition: play the whole list from the top |
| <kbd>C</kbd> | Turn auto-advance on or off |
| <kbd>Shift</kbd>+<kbd>S</kbd> | Turn shuffle on or off |
| <kbd>-</kbd> <kbd>+</kbd> | Volume down or up |
| <kbd>0</kbd> | Mute, or unmute |

What you're hearing shows in the **Deck** at the bottom of the window, with its BPM, key and energy.

### What plays next

When you start a track, Crate lines up the rest of the list behind it, in the order showing. <kbd>N</kbd> and <kbd>P</kbd> step through that list, and it carries on playing while you look at other crates. If you change the order of the list it came from, the tracks to come follow the new order.

<kbd>P</kbd> on the first track starts it again.

### Auto-advance

With auto-advance on, the next track starts when a clip ends, so <kbd>A</kbd> plays you through a whole crate. With it off, playback stops at the end of each clip. It starts out on. Besides <kbd>C</kbd>, you can click the words **auto-advance** in the Deck, or change **Auto-advance to the next track** in Setup (<kbd>F2</kbd>).

### Shuffle

With shuffle on, the rest of the list plays in a random order. The track you chose plays first, and <kbd>P</kbd> goes back through the tracks you've heard. Turn it off and the list carries on in order from the track that's playing. It starts out off. You can also click the word **shuffle** in the Deck.

### Clip length

Crate plays a clip of each track, not the whole of it. To change the length, press <kbd>F2</kbd> or <kbd>,</kbd> for Setup and choose under **Clip length**:

- **15 seconds**
- **30 seconds**, which it starts out as
- **1 minute**
- **2 minutes**
- **Full track**

A clip starts about a third of the way into the track. When the track is no longer than twice the clip length, the clip starts at the beginning. A full track plays from the start.

A new length applies from the next track you play. The Deck shows the length in use, such as `30 second clips`.

### Volume

<kbd>-</kbd> and <kbd>+</kbd> change the volume in ten steps, and <kbd>0</kbd> mutes. You can also click or drag the **Volume** bar in the Deck, and click the word **Volume** to mute. Changing the volume while muted turns the sound back on.

### Move within a track

Click or drag along the progress bar in the Deck to jump to that point. A clip is all Crate has loaded, so the bar covers the clip, not the whole track. To reach any point in a track, set the clip length to **Full track**. Once you've clicked the bar, <kbd>←</kbd> and <kbd>→</kbd> move 5 seconds at a time.

## Show a track in Finder

Press <kbd>F</kbd> to show the highlighted track's file in Finder, or click the folder's name in the line under the tracks.

## If a track won't play

The Deck shows a line that starts `Couldn't play that.` and says what to check. Crate cuts clips with ffmpeg, so playing a clip needs ffmpeg as well as the track's file. See [Troubleshooting](../help/troubleshooting.md).

## See also

- [Editing crates](editing.md)
- [What goes next](../playing/what-goes-next.md)
- [The screen](../start/the-screen.md)
- [Settings](../reference/settings.md)
- [Keys](../reference/keys.md)
