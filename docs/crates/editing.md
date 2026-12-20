---
title: Editing crates
summary: Move tracks between crates, merge crates, make new ones, rename them and dissolve the ones you don't want. Nothing is kept until you save with F9.
---

## Before you start

- Crates are edited in the **Crates** tab. The **Tempo** and **Roles** tabs can't be edited, because Crate rebuilds those playlists itself.
- A track is in one crate at a time. Putting it in a crate takes it out of the one it was in.
- Changes show straight away but aren't kept until you [save](#save-your-changes). There is no undo.
- Editing never touches your music files. A crate is a list.

## Mark tracks

Move and New work on the marked tracks. With nothing marked, they work on the highlighted track.

| Key or click | What it does |
| --- | --- |
| <kbd>X</kbd> or <kbd>Ins</kbd> | Mark or unmark the highlighted track, and move down one |
| <kbd>Shift</kbd>+<kbd>↓</kbd> <kbd>Shift</kbd>+<kbd>↑</kbd> | Mark as you move |
| <kbd>⌘</kbd>+<kbd>A</kbd> or <kbd>Ctrl</kbd>+<kbd>A</kbd> | Mark every track, or unmark them all when every track is marked |
| <kbd>Esc</kbd> | Clear the marks |
| <kbd>⌘</kbd>+click or <kbd>Ctrl</kbd>+click | Mark or unmark the track you click |
| <kbd>Shift</kbd>+click | Mark from the highlighted track to the one you click |
| Click a track's number | Mark or unmark that track |
| Click **#** above the numbers | Mark every track, or clear the marks when any are set |

A marked track shows **√** in place of its number, and the bottom edge of the pane counts the marks. Marks clear when you open another crate or change tab.

## Move tracks to another crate

1. Mark the tracks, or highlight one.
2. With the tracks pane active, press <kbd>F6</kbd>. The dialog is headed **Move track to**, or **Move 3 tracks to** with the number you marked.
3. Type under **Find a crate** to narrow the list, and use <kbd>↑</kbd> and <kbd>↓</kbd> to pick a crate. Each row shows the crate's folder, its name and how many tracks it holds.
4. Press <kbd>Enter</kbd>, or click the crate.

The tracks leave the open crate and take their place in the other one by tempo. The first row of the list, **+ New crate…**, puts them in a [new crate](#make-a-new-crate) instead.

![The Move 3 tracks to dialog over the Crates tab, with deep typed under Find a crate and the matching crates listed](../img/move-dialog.png "Moving three marked tracks")

A crate left with no tracks isn't saved.

## Merge one crate into another

1. Open the crate you want to empty.
2. Press <kbd>M</kbd>, or choose **Merge into…**. <kbd>F6</kbd> does the same while the list of crates is active.
3. Pick the crate to merge into, as you would for a move, and press <kbd>Enter</kbd>.

Every track moves to the crate you picked, the first crate goes from the list, and the crate you merged into opens.

## Make a new crate

1. Mark the tracks to put in it, or highlight one.
2. Press <kbd>F7</kbd>. The **New crate** dialog says how many tracks go into it.
3. Type a **Name**. A crate must have one.
4. Set the **Folder**. It starts as the folder of the crate you're in, or `Unfiled` if you're in Unsorted. The folders you already have are listed underneath: click one to use it, or type to narrow them down. A name that matches none makes a new folder. Left empty, the folder is `Unfiled`.
5. Press <kbd>Enter</kbd>, or choose **OK**.

The tracks leave the crates they were in, and the new crate opens. The line above its tracks says `Made by hand`.

## Rename a crate or change its folder

1. Open the crate and press <kbd>F4</kbd> or <kbd>E</kbd>, or choose **Edit**.
2. Change the **Name**, the **Folder**, or both.
3. Press <kbd>Enter</kbd>, or choose **OK**.

The **Name** box holds the short name the list shows. Under it, **In rekordbox** shows the full name that rekordbox and your decks get. Leave the name alone and the crate keeps its full name, with its styles and tempo. Type a new one and the crate is called exactly what you typed.

Changing the folder moves the crate under that folder, here and in rekordbox.

A crate has a name and a folder and nothing else to fill in. The line of text and the style chart above its tracks are written by Crate.

## Dissolve a crate

Dissolving a crate moves all its tracks to **Unsorted** and removes the crate.

1. Open the crate and press <kbd>D</kbd>, or choose **Dissolve**. <kbd>F8</kbd> does the same while the list of crates is active.
2. Crate asks, for example, `Dissolve Tech House, Minimal? Its 48 tracks move to Unsorted.` Choose **Dissolve**.

The tracks aren't lost. The next library update tries to place everything in Unsorted again, so they may join other crates or come back as a new one. See [what a rebuild keeps](how-crates-are-made.md#what-a-rebuild-keeps).

## Unsorted

Unsorted isn't saved as a crate: Crate fills it afresh at each update. So it can't be dissolved, renamed or moved to another folder, and **Edit** and **Dissolve** are dimmed while it's open. You can move tracks out of it, move tracks into it, and merge another crate into it.

## Save your changes

Press <kbd>F9</kbd>. Crate saves every crate in the list and confirms with a line such as `Saved 24 crates`.

While you have changes that aren't saved, the menu bar reads `Unsaved changes · F9 saves` and the title of the tracks pane has a `*` after it.

To throw your changes away, quit Crate and choose **Don't save**.

> [!WARNING]
> A library update that includes **Cluster** sorts from the crates you last saved, so changes you haven't saved play no part in it. Save before you update.

### Where saved crates go

- **A USB stick** gets them the next time you [write it](../decks/writing-a-stick.md).
- **rekordbox** gets them after the next [library update](../library/updating.md), whose **Export** step rewrites the rekordbox file. Then [import them again](../decks/rekordbox.md).

### Backups

Your saved crates are in `~/.crate/curated.json`. Each save that changes anything also puts a copy in `~/.crate/backups/curated`, and Crate keeps the newest 10. If the file is ever damaged, Crate puts the last good copy back itself. [Upgrading](../help/upgrading.md) has more on backups.

## When Crate asks about unsaved changes

| When | What it asks | Your choices |
| --- | --- | --- |
| You quit | `You have unsaved changes. Save them before you go?` | **Save and quit**, **Don't save** or **Cancel** |
| You start an update that includes **Cluster** | `You have unsaved changes to your crates. Save them first so the update keeps them?` | **Save and update** or **Cancel** |
| You write a USB stick | `You have unsaved changes. Save them first so MYSTICK gets them?`, with the name of your stick. When the write would also take files off the stick, it says `You have unsaved changes: Crate saves them first so MYSTICK gets them.` and then asks as in [Going ahead anyway](../decks/writing-a-stick.md#going-ahead-anyway) | **Save and write** (**Save, remove and write** when the write would also take files off the stick) or **Cancel** |

If a save fails, Crate says so in the menu bar and doesn't go on to quit, update or write.

> [!NOTE]
> If an update finishes while you have unsaved changes, for instance because you changed crates while it ran, the menu bar reads `Library updated, but your unsaved crate changes are still showing`. Crate hasn't refreshed the list, so you're looking at the crates from before the update with your changes on top. To keep them, save with <kbd>F9</kbd> and update again so the new tracks are sorted in. To have the update's crates instead, quit and choose **Don't save**.

## Keys for editing

| Key | Tracks pane active | List of crates active |
| --- | --- | --- |
| <kbd>F4</kbd> or <kbd>E</kbd> | Edit the open crate | Edit the open crate |
| <kbd>F6</kbd> | Move the marked tracks | Merge the open crate |
| <kbd>M</kbd> | Merge the open crate | Merge the open crate |
| <kbd>F7</kbd> | New crate from the marked tracks | New crate from the marked tracks |
| <kbd>F8</kbd> | | Dissolve the open crate |
| <kbd>D</kbd> | Dissolve the open crate | Dissolve the open crate |
| <kbd>F9</kbd> | Save | Save |

## See also

- [How crates are made](how-crates-are-made.md)
- [Browsing crates](browsing.md)
- [Updating your library](../library/updating.md)
- [Writing a stick](../decks/writing-a-stick.md)
- [Keys](../reference/keys.md)
