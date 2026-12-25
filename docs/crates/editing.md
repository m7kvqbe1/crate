---
title: Editing crates
summary: Move tracks, merge, make, rename and dissolve crates. Nothing is kept until you save with F9.
---

## Before you start

- Only the **Crates** tab can be edited. Crate rebuilds **Tempo** and **Roles** itself.
- A track is in one crate at a time.
- Changes aren't kept until you [save](#save-your-changes), and there's no undo.
- Your music files are never touched.

## Mark tracks

Move and New work on the marked tracks, or the highlighted one if none are marked.

| Key or click | Does |
| --- | --- |
| <kbd>X</kbd> or <kbd>Ins</kbd> | Mark or unmark, and move down |
| <kbd>Shift</kbd>+<kbd>↓</kbd> <kbd>Shift</kbd>+<kbd>↑</kbd> | Mark as you move |
| <kbd>⌘</kbd>+<kbd>A</kbd> or <kbd>Ctrl</kbd>+<kbd>A</kbd> | Mark all, or unmark all |
| <kbd>Esc</kbd> | Clear the marks |
| <kbd>⌘</kbd>+click or <kbd>Ctrl</kbd>+click | Mark or unmark one |
| <kbd>Shift</kbd>+click | Mark a range |
| Click a number, or **#** | Mark one, or all |

Marks clear when you open another crate or change tab.

## Move tracks to another crate

1. Mark the tracks, or highlight one.
2. In the tracks pane, press <kbd>F6</kbd>.
3. Type under **Find a crate**, pick one with <kbd>↑</kbd> <kbd>↓</kbd>, and press <kbd>Enter</kbd>. **+ New crate…** at the top makes a [new crate](#make-a-new-crate) instead.

![The Move 3 tracks to dialog over the Crates tab, with deep typed under Find a crate and the matching crates listed](../img/move-dialog.png "Moving three marked tracks")

An emptied crate isn't saved.

## Merge one crate into another

1. Open the crate to empty.
2. Press <kbd>M</kbd>, or choose **Merge into…**.
3. Pick the crate to merge into and press <kbd>Enter</kbd>.

## Make a new crate

1. Mark the tracks, or highlight one.
2. Press <kbd>F7</kbd>.
3. Type a **Name**.
4. Set the **Folder**: pick one, or type a new name. Empty means `Unfiled`.
5. Press <kbd>Enter</kbd>, or choose **OK**.

## Rename a crate or change its folder

1. Open the crate and press <kbd>F4</kbd> or <kbd>E</kbd>, or choose **Edit**.
2. Change the **Name** or **Folder**, and press <kbd>Enter</kbd>.

**In rekordbox** shows the full name your decks get. Rename the crate and that becomes exactly what you typed.

Once you've typed a name or a folder, rebuilds keep it. A name or folder Crate gave can change when it stops being true: see [What a rebuild keeps](how-crates-are-made.md#what-a-rebuild-keeps).

## Dissolve a crate

1. Open the crate and press <kbd>D</kbd>, or choose **Dissolve**.
2. Confirm with **Dissolve**.

Its tracks move to **Unsorted**. The next update may place them elsewhere: see [What a rebuild keeps](how-crates-are-made.md#what-a-rebuild-keeps).

## Unsorted

Crate refills Unsorted at each update, so you can't dissolve, rename or refile it. You can move tracks in and out, and merge crates into it.

## Save your changes

Press <kbd>F9</kbd>. The menu bar reads `Unsaved changes · F9 saves` until you do. To throw changes away, quit and choose **Don't save**.

> [!WARNING]
> An update with **Cluster** sorts from your last save. Save first, or your changes play no part in it.

### Where saved crates go

- **A USB stick** at the next [write](../decks/writing-a-stick.md).
- **rekordbox** after the next [library update](../library/updating.md). Then [import again](../decks/rekordbox.md).

### Backups

Saved crates live in `~/.crate/curated.json`. Each save that changes something keeps a copy in `~/.crate/backups/curated`, up to 10. Crate restores the last good copy if the file is damaged. See [Upgrading](../help/upgrading.md).

## When Crate asks about unsaved changes

When you quit, start an update with **Cluster**, or write a stick, Crate offers to save first: **Save and quit**, **Save and update** or **Save and write**. For writes that also remove files, see [Going ahead anyway](../decks/writing-a-stick.md#going-ahead-anyway). If the save fails, Crate stops there.

> [!NOTE]
> If an update finishes while you have unsaved changes, you still see your version, not the update's. Save with <kbd>F9</kbd> and update again to sort new tracks in, or quit with **Don't save** to take the update's crates.

## Keys for editing

| Key | Tracks pane | List of crates |
| --- | --- | --- |
| <kbd>F4</kbd> or <kbd>E</kbd> | Edit | Edit |
| <kbd>F5</kbd> | [Re-sort](how-crates-are-made.md#re-sort-from-scratch) | [Re-sort](how-crates-are-made.md#re-sort-from-scratch) |
| <kbd>F6</kbd> | Move marked tracks | Merge |
| <kbd>M</kbd> | Merge | Merge |
| <kbd>F7</kbd> | New crate | New crate |
| <kbd>F8</kbd> | | Dissolve |
| <kbd>D</kbd> | Dissolve | Dissolve |
| <kbd>F9</kbd> | Save | Save |

## See also

- [How crates are made](how-crates-are-made.md)
- [Browsing crates](browsing.md)
- [Updating your library](../library/updating.md)
- [Writing a stick](../decks/writing-a-stick.md)
- [Keys](../reference/keys.md)
