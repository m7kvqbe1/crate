---
title: Runs
summary: A run is a chain of tracks that mix one into the next, in the order you'll play them. You build one with What goes next, save it to the Runs tab, and from there mix it or take it to the decks.
---

## Build a run

1. Highlight the track to start from and press <kbd>F3</kbd> to see [what goes next](what-goes-next.md).
2. Highlight a suggestion and press <kbd>→</kbd> or <kbd>F</kbd>. It joins your run, and the panel shows what goes next after it.
3. Carry on for as long as you like. <kbd>←</kbd> or <kbd>B</kbd> takes the last track off.

**Your run**, at the top of the panel, shows the tracks so far in order. A track you've added isn't suggested again, and neither is another version of it.

## Save it

1. With at least two tracks in your run, press <kbd>S</kbd> or choose **Save run…**.
2. The **Save run** dialog says how many tracks go into it. Change the **Name** if you like. It starts as `Run from` and the title of the first track.
3. Press <kbd>Enter</kbd>, or choose **OK**.

Crate saves the run, switches to the **Runs** tab and opens it.

> [!WARNING]
> <kbd>Esc</kbd> closes the What goes next panel without saving. A run you haven't saved is gone, and Crate doesn't ask first.

## The Runs tab

Open it with <kbd>Alt</kbd>+<kbd>U</kbd>. Your runs are listed on the left, each with its number of tracks. The tracks of the open run are on the right, in the order you built them, with the same columns as [a crate](../crates/browsing.md) and a **✕** at the end of each row.

![The Runs tab with one run open: its tracks in the order they were built, under the Audition, Rename, Make a mix from this run and Delete buttons](../img/runs-tab.png "A run open on the Runs tab")

Moving around, filtering and listening work as they do in the Crates tab. <kbd>A</kbd> auditions the run from its first track, which is a quick way to hear how it flows.

Two things differ from the other tabs:

- **A run keeps its order.** <kbd>O</kbd> and the column headings don't re-order it, and there is no way to move a track up or down or to add a track to a saved run. To change the order or carry a run on, build a new one.
- **Changes save straight away.** You don't press <kbd>F9</kbd> for them, and <kbd>F7</kbd> [undoes them](#undo-a-change).

### Rename a run

Press <kbd>F4</kbd> or <kbd>R</kbd>, or choose **Rename**. Type the new name in the **Rename run** dialog and press <kbd>Enter</kbd>.

### Take tracks out

| To take out | Do this |
| --- | --- |
| One track | Click the **✕** at the end of its row, or highlight it and press <kbd>Delete</kbd>, <kbd>Backspace</kbd> or <kbd>F8</kbd> with the tracks pane active |
| Several tracks | [Mark them](../crates/editing.md), then press <kbd>Delete</kbd>, <kbd>Backspace</kbd> or <kbd>F8</kbd> |

The tracks stay in your library and in their crates. The message in the menu bar says how many came out, for example `Took 2 tracks out of Friday opener · F7 undoes it`.

A run can't be empty, so taking out its last track deletes it. Crate asks first, for example `Taking out its last track deletes Friday opener. F7 puts it back. Take it out?` Choose **Delete run**, or **Cancel** to keep it.

### Undo a change

Press <kbd>F7</kbd> or <kbd>⌘</kbd>+<kbd>Z</kbd> on the Runs tab to put back the tracks you last took out, even when that deleted the run. Press it again to go back a change further. Crate opens the run and saves it straight away.

Undo covers taking tracks out. It doesn't undo a rename, and it can't bring back a run you deleted with **Delete**. Crate forgets what it can undo when it closes.

### Delete a run

1. Open the run and press <kbd>D</kbd>, or choose **Delete**. <kbd>F8</kbd> does the same while the list of runs is active.
2. Crate asks, for example, `Delete Friday opener? This can't be undone.` Choose **Delete**.

### Start another run from this one

<kbd>F3</kbd> works on the tracks of a run as it does anywhere else. It starts a new run from the highlighted track. It doesn't add to the run you have open.

### Keys in the Runs tab

| Key | Tracks pane active | List of runs active |
| --- | --- | --- |
| <kbd>F3</kbd> | What goes next after the highlighted track | The same |
| <kbd>F4</kbd> or <kbd>R</kbd> | Rename the open run | The same |
| <kbd>F5</kbd> or <kbd>K</kbd> | Make a mix from the open run | The same |
| <kbd>F7</kbd> or <kbd>⌘</kbd>+<kbd>Z</kbd> | Undo the last change to a run | The same |
| <kbd>F8</kbd> | Take the marked tracks out | Delete the open run |
| <kbd>D</kbd> | Delete the open run | The same |

## Make a mix from a run

Open the run and press <kbd>F5</kbd> or <kbd>K</kbd>, or choose **Make a mix from this run**.

Crate switches to the **Mixes** tab and starts on the mix straight away. There is no dialog, because the run already settles what a mix normally asks for:

- The mix plays the run's tracks in the run's order, all of them. Crate doesn't choose or re-order anything, and there is no length or arc to set.
- The mix takes the run's name.
- Crate leaves out any track it can't beatmatch: one whose tempo isn't steady enough, that is shorter than 64 bars, that couldn't be analysed, or whose file has gone.

Crate makes one mix at a time, so the key and the button wait while another mix is being made. [Make a mix](../mixes/make-a-mix.md) says what happens while it's made and what you get, and [Reading a mix](../mixes/reading-a-mix.md) covers the result.

From the command line, `crate mix --run` followed by the run's name does the same, and `crate mix --save-run` goes the other way: it saves the tracklist of the mix it makes as a run, which shows in the Runs tab the next time Crate starts. See [crate mix](../commands/mix.md).

## Runs on rekordbox and on a stick

Runs travel with your crates. Each run is a playlist in **Crate › Runs**, with its tracks in run order.

| Where | When a new or changed run gets there |
| --- | --- |
| A USB stick | The next time you [write the stick](../decks/writing-a-stick.md) |
| rekordbox | After the next [library update](../library/updating.md), whose **Export** step rewrites the rekordbox file. Then [import it again](../decks/rekordbox.md) |

The Runs folder is there only when you have at least one run.

## If a track goes missing

A track that has left your library since you saved the run shows its file name and `not in your library`. It can't be played, a mix skips it, and it's left out of the playlist in rekordbox. Take it out of the run, or put the file back and [update the library](../library/updating.md).

## Where runs are kept

Your runs are in `~/.crate/runs.json`. Each change also puts a copy in `~/.crate/backups/runs`, and Crate keeps the newest 10. If the file is ever damaged, Crate puts the last good copy back itself. [Upgrading](../help/upgrading.md) has more on backups.

If Crate can't save a change to your runs, the menu bar reads `Runs not saved · F9 tries again`. Your change is still showing. Press <kbd>F9</kbd> to try again.

## See also

- [What goes next](what-goes-next.md)
- [Make a mix](../mixes/make-a-mix.md)
- [Writing a stick](../decks/writing-a-stick.md)
- [rekordbox](../decks/rekordbox.md)
- [crate mix](../commands/mix.md)
