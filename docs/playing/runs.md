---
title: Runs
summary: A run is a chain of tracks that mix one into the next, in the order you'll play them. You build one with What goes next, or from tracks you mark, save it to the Runs tab, and from there change it, mix it or take it to the decks.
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

## Make a run from tracks you mark

You can also make a run from any tracks, without What goes next.

1. In the **Crates** or **Runs** tab, [mark](../crates/editing.md) the tracks. Or highlight one track in the **Crates**, **Tempo**, **Roles** or **Runs** tab.
2. Press <kbd>U</kbd>. The **Add to** dialog opens, with **+ New run…** at the top.
3. Press <kbd>Enter</kbd>. The **New run** dialog starts the **Name** as `Run from` and the title of the first track. Change it if you like and press <kbd>Enter</kbd>.

Crate saves the run with the tracks in the order the list shows them, switches to the **Runs** tab and opens it. A run can have a single track.

## The Runs tab

Open it with <kbd>Alt</kbd>+<kbd>U</kbd>. Your runs are listed on the left, each with its number of tracks. The tracks of the open run are on the right, in the run's order, with the same columns as [a crate](../crates/browsing.md) and a **✕** at the end of each row.

![The Runs tab with one run open: its tracks in the order they were built, under the Audition, Rename, Make a mix from this run and Delete buttons](../img/runs-tab.png "A run open on the Runs tab")

Moving around, filtering and listening work as they do in the Crates tab. <kbd>A</kbd> auditions the run from its first track, which is a quick way to hear how it flows.

Two things differ from the other tabs:

- **A run keeps its own order.** <kbd>O</kbd> and the column headings don't re-order it. To change the order, [move tracks up or down](#move-tracks-up-or-down).
- **Changes save straight away.** You don't press <kbd>F9</kbd> for them, and <kbd>F7</kbd> [undoes them](#undo-a-change).

### Rename a run

Press <kbd>F4</kbd> or <kbd>R</kbd>, or choose **Rename**. Type the new name in the **Rename run** dialog and press <kbd>Enter</kbd>.

### Move tracks up or down

Highlight a track, or mark several, and press <kbd>Alt</kbd>+<kbd>↑</kbd> or <kbd>Alt</kbd>+<kbd>↓</kbd>. Each press moves them one place, and marked tracks move together. The highlight stays on the same track.

### Add tracks to a run

1. In the **Crates** or **Runs** tab, mark the tracks to add. Or highlight one track in the **Crates**, **Tempo**, **Roles** or **Runs** tab.
2. Press <kbd>U</kbd>. The **Add to** dialog lists your runs, with the number of tracks in each. On the Runs tab it leaves out the run you have open.
3. Type to narrow the list, highlight a run and press <kbd>Enter</kbd>, or click it.

The tracks go on the end of the run, in the order the list shows them. A track can be in a run only once, so Crate leaves out any the run already has. If it has all of them, the menu bar says so, for example `Friday opener already has these tracks`. Crate stays on the tab you're in.

### Take tracks out

| To take out | Do this |
| --- | --- |
| One track | Click the **✕** at the end of its row, or highlight it and press <kbd>Delete</kbd>, <kbd>Backspace</kbd> or <kbd>F8</kbd> with the tracks pane active |
| Several tracks | [Mark them](../crates/editing.md), then press <kbd>Delete</kbd>, <kbd>Backspace</kbd> or <kbd>F8</kbd> |

The tracks stay in your library and in their crates. The message in the menu bar says how many came out, for example `Took 2 tracks out of Friday opener · F7 undoes it`.

A run can't be empty, so taking out its last track deletes it. Crate asks first, for example `Taking out its last track deletes Friday opener. F7 puts it back. Take it out?` Choose **Delete run**, or **Cancel** to keep it.

### Undo a change

Press <kbd>F7</kbd> or <kbd>⌘</kbd>+<kbd>Z</kbd> on the Runs tab to undo the last change to a run's tracks: tracks you took out, even when that deleted the run, tracks you moved and tracks you added. Press it again to go back a change further. Crate opens the run and saves it straight away.

Undo doesn't cover a rename or a new run, and it can't bring back a run you deleted with **Delete**. Crate forgets what it can undo when it closes.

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
| <kbd>Alt</kbd>+<kbd>↑</kbd> <kbd>Alt</kbd>+<kbd>↓</kbd> | Move the marked tracks up or down | |
| <kbd>U</kbd> | Add the marked tracks to another run, or make a new one | |
| <kbd>F8</kbd> | Take the marked tracks out | Delete the open run |
| <kbd>D</kbd> | Delete the open run | The same |

## Make a mix from a run

Open the run and press <kbd>F5</kbd> or <kbd>K</kbd>, or choose **Make a mix from this run**.

The **Make a mix** dialog opens, without the parts the run already settles: there is no family, length or opener to choose.

- The mix plays the run's tracks in the run's order, all of them. Crate doesn't choose or re-order anything.
- Choose an **Arc**. It doesn't pick the tracks, but it sets each one's phase, and with it how long tracks play and which handovers Crate leans towards. **Journey** is chosen to begin with. See [Energy arcs](../mixes/energy-arcs.md#mixes-from-a-run).
- Left empty, the **Name** is the run's name.
- **Seed** and the [options below it](../mixes/make-a-mix.md#more-options) work as they do for any mix, apart from saving the tracklist as a run, which it already is.
- Crate leaves out any track it can't beatmatch: one whose tempo isn't steady enough, that is shorter than 64 bars, that couldn't be analysed, or whose file has gone.

Press <kbd>Enter</kbd>, or choose **Make the mix**, and Crate switches to the **Mixes** tab and starts on it.

Crate makes one mix at a time, so the key and the button wait while another mix is being made. [Make a mix](../mixes/make-a-mix.md) says what happens while it's made and what you get, and [Reading a mix](../mixes/reading-a-mix.md) covers the result.

From the command line, `crate mix --run` followed by the run's name does the same, with `--arc` for the arc. See [crate mix](../commands/mix.md).

## Save a mix as a run

This goes the other way: it turns the tracklist of a mix into a run, so you can change it and mix it again.

1. On the **Mixes** tab, open the mix and press <kbd>R</kbd>, or choose **Save as run**.
2. The **Save as run** dialog says how many tracks go into it. The **Name** starts as the mix's name, with a number after it if a run already has that name. Press <kbd>Enter</kbd>.

Crate saves the run in the mix's order, switches to the **Runs** tab and opens it. `crate mix --save-run` does the same as it makes a mix, and its run shows in the Runs tab the next time Crate starts. In the **Make a mix** dialog, **Save the tracklist as a run on the Runs tab** does the same, and the run shows straight away.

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
