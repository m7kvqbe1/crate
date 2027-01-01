---
title: Runs
summary: A run is a chain of tracks in the order you'll play them, kept on the Runs tab.
---

## Build a run

1. Highlight a track and choose **What goes next**, or press <kbd>F3</kbd>, to see [what goes next](what-goes-next.md).
2. Highlight a suggestion and press <kbd>→</kbd> or choose **Add to run ►**. <kbd>←</kbd> or **◄ Take off** takes the last one off.
3. Repeat until the run is done.

## Save it

With two tracks or more, press <kbd>S</kbd> or choose **Save run…**, change the **Name** if you like, and press <kbd>Enter</kbd>. Crate opens the run on the **Runs** tab.

If you press <kbd>Esc</kbd> or **Close** first, Crate asks whether to save the run, throw it away or keep building.

## Make a run from tracks you mark

1. [Mark](../crates/editing.md) tracks in the **Crates** or **Runs** tab, or highlight one in the **Crates**, **Tracks**, **Tempo**, **Roles** or **Runs** tab.
2. Press <kbd>U</kbd>, choose **+ New run…** and press <kbd>Enter</kbd>.
3. Change the **Name** if you like and press <kbd>Enter</kbd>.

The run keeps the list's order. It can have a single track.

## The Runs tab

Open it with <kbd>Alt</kbd>+<kbd>U</kbd>. Runs are on the left, the open run's tracks on the right.

![The Runs tab with one run open: its tracks in the order they were built, under the Audition, Rename, Make a mix from this run and Delete buttons](../img/runs-tab.png "A run open on the Runs tab")

It works like [a crate](../crates/browsing.md), except:

- **A run keeps its own order.** <kbd>O</kbd> and the column headings don't sort it. [Move tracks](#move-tracks-up-or-down) instead.
- **Changes save straight away.** <kbd>F7</kbd> [undoes them](#undo-a-change).

<kbd>A</kbd> auditions the run from the top.

### Rename a run

Press <kbd>F4</kbd> or <kbd>R</kbd>, or choose **Rename**.

### Move tracks up or down

Highlight or mark tracks and press <kbd>Alt</kbd>+<kbd>↑</kbd> or <kbd>Alt</kbd>+<kbd>↓</kbd>.

### Add tracks to a run

Mark or highlight tracks as above, press <kbd>U</kbd> and pick a run. They go on the end. Tracks the run already has are left out.

### Take tracks out

Click a track's **✕**, or highlight or [mark](../crates/editing.md) tracks and press <kbd>Delete</kbd>, <kbd>Backspace</kbd> or <kbd>F8</kbd>. They stay in your library and crates.

Taking out the last track deletes the run. Crate asks first.

### Undo a change

<kbd>F7</kbd> or <kbd>⌘</kbd>+<kbd>Z</kbd> undoes the last add, move or take-out, even one that deleted the run. Press again to go further back. It doesn't undo a rename, a new run or **Delete**, and it forgets when Crate closes.

### Delete a run

Press <kbd>D</kbd> or choose **Delete** (or <kbd>F8</kbd> in the list of runs), then confirm. This can't be undone.

### Add to a run with What goes next

Highlight a track in the open run and choose **What goes next** (or press <kbd>F3</kbd>). The panel starts from that track, and the tracks you add go in after it, before the rest of the run. Suggestions leave out every track already in the run.

Press <kbd>S</kbd> or choose **Save to run** to put them in. <kbd>F7</kbd> undoes it. If you close the panel first, Crate asks whether to add them, throw them away or keep going.

### Keys in the Runs tab

| Key | Does |
| --- | --- |
| <kbd>F3</kbd> | What goes next, adding to this run |
| <kbd>F4</kbd> or <kbd>R</kbd> | Rename |
| <kbd>F5</kbd> or <kbd>K</kbd> | Make a mix |
| <kbd>F7</kbd> or <kbd>⌘</kbd>+<kbd>Z</kbd> | Undo |
| <kbd>Alt</kbd>+<kbd>↑</kbd> <kbd>Alt</kbd>+<kbd>↓</kbd> | Move tracks |
| <kbd>U</kbd> | Add tracks to another run |
| <kbd>G</kbd> | Open the highlighted track's crate |
| <kbd>F8</kbd> | Take tracks out, or delete the run from the list of runs |
| <kbd>D</kbd> | Delete the run |

## Make a mix from a run

Press <kbd>F5</kbd> or <kbd>K</kbd>, or choose **Make a mix from this run**.

- The mix plays every track in run order. There's no family, length or opener to choose.
- The **Arc** (**Journey** to start) sets how long tracks play and which handovers Crate prefers. See [Energy arcs](../mixes/energy-arcs.md#mixes-from-a-run).
- An empty **Name** uses the run's name. **Seed** and the [other options](../mixes/make-a-mix.md#more-options) work as usual.
- Crate drops tracks it can't beatmatch: unsteady tempo, under 64 bars, not analysed, or the file has gone.

Press <kbd>Enter</kbd> or choose **Make the mix**. See [Make a mix](../mixes/make-a-mix.md) for what happens next. From the command line: `crate mix --run NAME --arc ARC` ([crate mix](../commands/mix.md)).

## Save a mix as a run

On the **Mixes** tab, open the mix and press <kbd>R</kbd> or choose **Save as run**, then <kbd>Enter</kbd>. The run keeps the mix's order. `crate mix --save-run` does the same.

## Runs on rekordbox and on a stick

Each run is a playlist in **Crate › Runs**. It reaches a stick when you next [write the stick](../decks/writing-a-stick.md), and rekordbox after the next [library update](../library/updating.md) and [re-import](../decks/rekordbox.md).

## If a track goes missing

A track no longer in your library shows `not in your library`. It won't play, mixes skip it, and rekordbox leaves it out. Take it out, or put the file back and [update the library](../library/updating.md).

## Where runs are kept

In `~/.crate/runs.json`, with the newest 10 backups in `~/.crate/backups/runs`. Crate restores a damaged file itself. See [Upgrading](../help/upgrading.md).

If the menu bar reads `Runs not saved · F9 tries again`, press <kbd>F9</kbd>.

## See also

- [What goes next](what-goes-next.md)
- [Make a mix](../mixes/make-a-mix.md)
- [Writing a stick](../decks/writing-a-stick.md)
- [rekordbox](../decks/rekordbox.md)
- [crate mix](../commands/mix.md)
