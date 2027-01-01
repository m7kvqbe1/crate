---
title: The screen
summary: A tour of Crate's window, from the tabs at the top to the function keys at the bottom.
---

## The layout

From top to bottom:

1. The **menu bar**: tabs on the left, messages and the clock on the right.
2. **Two panes**, which change with the tab.
3. The **Deck**, which plays tracks and mixes.
4. The **function-key bar**, showing what <kbd>F1</kbd> to <kbd>F10</kbd> do now.

Everything works from the keyboard, and you can click it too.

![The Crates tab, with the list of crates on the left, the open crate's tracks on the right, the Deck playing a track and the function keys along the bottom](../img/screen-overview.png "The Crates tab with a track playing")

## The menu bar and tabs

Hold <kbd>Alt</kbd> (⌥) and press a tab's highlighted letter to open it.

| Tab | Key | What's there |
| --- | --- | --- |
| **Crates** | <kbd>Alt</kbd>+<kbd>C</kbd> | Your crates and their tracks. See [Browsing crates](../crates/browsing.md). |
| **Tracks** | <kbd>Alt</kbd>+<kbd>A</kbd> | Every track in your library, by artist. See [Finding tracks](../crates/finding-tracks.md). |
| **Tempo** | <kbd>Alt</kbd>+<kbd>T</kbd> | Tempo playlists. See [Tempo and Roles](../crates/tempo-and-roles.md). |
| **Roles** | <kbd>Alt</kbd>+<kbd>R</kbd> | Warm-up, peak time and closing playlists. |
| **Runs** | <kbd>Alt</kbd>+<kbd>U</kbd> | Chains of tracks. See [Runs](../playing/runs.md). |
| **Mixes** | <kbd>Alt</kbd>+<kbd>M</kbd> | Your DJ mixes. See [Make a mix](../mixes/make-a-mix.md). |
| **Library** | <kbd>Alt</kbd>+<kbd>L</kbd> | Music folders, Discogs, models and updates. See [Update your library](../library/updating.md). |
| **USB** | <kbd>Alt</kbd>+<kbd>S</kbd> | Writing USB sticks. See [Writing a stick](../decks/writing-a-stick.md). |

Tab keys don't work while a dialog is open or you're typing in a field. Press <kbd>Esc</kbd> to leave the field first.

The right of the menu bar shows:

- **A message** about what Crate last did, for six seconds. With nothing newer, it reads "◆ Unsaved changes · F9 saves" when you have unsaved crate edits, or "Runs not saved · F9 tries again".
- **A new version**, when there is one: `Crate 0.31.0-beta is available` and **Restart to update**. It shortens to make room for a message. See [Getting a new version](../help/upgrading.md#getting-a-new-version).
- **The zoom level**, when it isn't 100%.
- **The clock.**

## The two panes

The left pane is a list and the right pane shows what you picked. On Crates, Tracks, Tempo, Roles, Runs and Mixes, the keys act on the highlighted pane, and <kbd>Tab</kbd> switches pane. The bottom border shows where you are, such as `12 of 40` rows let through by the filter or track `3 / 25`. A `*` after **Crate** means unsaved crate edits.

<kbd>F3</kbd> on a track opens [What goes next](../playing/what-goes-next.md) over the track pane.

## The function keys

A dimmed slot does nothing right now, and an empty one does nothing on this tab. You can click a slot instead of pressing its key.

**Help** (<kbd>F1</kbd> or <kbd>?</kbd>), **Setup** (<kbd>F2</kbd> or <kbd>,</kbd>), **Save** (<kbd>F9</kbd>) and **Quit** (<kbd>F10</kbd>) are the same on every tab. **Save** is lit only when there are crate edits or runs to save.

The others change with the tab:

| Key | Crates | Tracks, Tempo, Roles | Runs | Mixes | Library | USB |
| --- | --- | --- | --- | --- | --- | --- |
| <kbd>F3</kbd> | What next | What next | What next | | | |
| <kbd>F4</kbd> | Edit | Crate | Rename | | | |
| <kbd>F5</kbd> | Re-sort | | Mix | Mix | Update | Write |
| <kbd>F6</kbd> | Merge or Move | | | Stop | Retry | Check |
| <kbd>F7</kbd> | New | | Undo | | | Eject |
| <kbd>F8</kbd> | Dissolve | | Delete or Remove | Delete | Stop | Stop |

On **Crates**, <kbd>F6</kbd> is **Merge** in the list and **Move** in the tracks, and **Dissolve** only works in the list. On **Runs**, <kbd>F8</kbd> is **Delete** in the list and **Remove** in the tracks. On **Tracks**, **Tempo** and **Roles**, <kbd>F4</kbd> **Crate** opens the highlighted track's crate.

While **What goes next** is open, the bar has only **Help**, **Setup**, **Save** and **Quit**. Function keys work while you type in a field, but not while a dialog is open.

> [!TIP]
> On a Mac laptop, hold <kbd>fn</kbd> to use the function keys, or turn on "Use F1, F2, etc. keys as standard function keys" in System Settings › Keyboard.

## The Deck

The **Deck**, under the panes, shows what's playing: a clock, the artist and title, a progress bar you can click or drag, the BPM, key and energy, and the volume. It also shows how much of each track plays and whether auto-advance and shuffle are on.

<kbd>Space</kbd> plays or pauses, and <kbd>N</kbd> and <kbd>P</kbd> go to the next or previous track. See [Browsing crates](../crates/browsing.md) and [Keys and mouse](../reference/keys.md).

## The mouse and the text mouse

For a pointer that matches the text-mode look, open **Setup** (<kbd>F2</kbd>), tick **Text-mode mouse cursor** under **Options** and choose **OK**. The pointer becomes a block one character wide that inverts what's under it. It's off to begin with. See [Settings](../reference/settings.md).

## Zoom

<kbd>⌘</kbd>+<kbd>=</kbd> zooms in, <kbd>⌘</kbd>+<kbd>-</kbd> zooms out and <kbd>⌘</kbd>+<kbd>0</kbd> goes back to 100%. They're in the **View** menu too. Zoom goes up to 200% in steps of 25%, as far as the screen has room for, and Crate remembers it.

## Help and Setup

**Help** shows your version, a link to these docs and every key. In a copy that can install new versions, it also has **Check for a new version** or **Restart to update**.

**Setup** has the clip length, the number of crates, **Auto-advance to the next track**, **Text-mode mouse cursor** and the [phone remote](../playing/phone-remote.md). A copy that can install new versions also has **Check for a new version once a day**, on to begin with. See [Settings](../reference/settings.md).

In any dialog, <kbd>Enter</kbd> confirms and <kbd>Esc</kbd> cancels.

## Quitting

Press <kbd>F10</kbd> or <kbd>⌘</kbd>+<kbd>Q</kbd>, or close the window. Crate quits at once unless you'd lose something. Then the **Quit** dialog says what, one warning at a time:

- **Unsaved changes** to crates or runs.
- **A stick being written.** It may be left with a half-written track, so write it again before you play from it.
- **A mix being made.** You'll need to make it again.
- **A library update.** The next update picks up where it stopped.

![The Quit dialog over the Crates tab, saying there are unsaved changes, with Save and quit, Don't save and Cancel](../img/quit-unsaved.png "Quitting with unsaved changes")

| Button | When | What it does |
| --- | --- | --- |
| **Save and quit** | Unsaved changes | Saves, then quits. If the save fails, Crate stays open. |
| **Don't save** | Unsaved changes | Quits without saving. |
| **Quit anyway** | Busy, nothing unsaved | Quits and stops the stick write, mix or update. |
| **Cancel** | Always | Goes back. <kbd>Esc</kbd> too. |

> [!WARNING]
> **Don't save** throws away every crate edit since your last save.

Quitting from the Dock, or by logging out, restarting or shutting down, shows the same dialog with **Cancel** already chosen, so a stray <kbd>Enter</kbd> doesn't quit.

## See also

- [Browsing crates](../crates/browsing.md)
- [Keys and mouse](../reference/keys.md)
- [Settings](../reference/settings.md)
- [Editing crates](../crates/editing.md)
