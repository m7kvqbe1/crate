---
title: Keys and mouse
summary: Every key Crate answers to, the function-key bar in each tab, and the mouse.
---

The first tables are the list the app shows on <kbd>?</kbd> or <kbd>F1</kbd>. Letters are shown as capitals but pressed without <kbd>Shift</kbd> unless <kbd>Shift</kbd> is shown. Caps Lock makes no difference.

<!-- crate:keys -->

## The function-key bar

The bottom row shows what <kbd>F1</kbd> to <kbd>F10</kbd> do in the current tab and pane. A dimmed label does nothing yet. Click a label to press its key. Function keys work while you type.

![The Deck, and under it the function-key bar: 1 Help, 2 Setup, 3 What next, 4 Edit, 5 Re-sort, 6 Move, 7 New, 9 Save and 10 Quit](../img/function-key-bar.png "The function-key bar on the Crates tab")

The same in every tab:

| Key | Label | What it does |
| --- | --- | --- |
| <kbd>F1</kbd> | Help | Opens Help |
| <kbd>F2</kbd> | Setup | Opens Setup. See [Settings](settings.md) |
| <kbd>F9</kbd> | Save | Saves crate changes and retries any run that didn't save |
| <kbd>F10</kbd> | Quit | Quits the Mac app. Asks first if there are unsaved changes or work running |

By tab:

| Tab and pane | <kbd>F3</kbd> | <kbd>F4</kbd> | <kbd>F5</kbd> | <kbd>F6</kbd> | <kbd>F7</kbd> | <kbd>F8</kbd> |
| --- | --- | --- | --- | --- | --- | --- |
| Crates, the list of crates | What next | Edit | Re-sort | Merge | New | Dissolve |
| Crates, the tracks | What next | Edit | Re-sort | Move | New | |
| Tracks, Tempo and Roles | What next | Crate | | | | |
| Runs, the list of runs | What next | Rename | Mix | | Undo | Delete |
| Runs, the tracks | What next | Rename | Mix | | Undo | Remove |
| Mixes | | | Mix | Stop | | Delete |
| Library | | | Update | Retry | | Stop |
| USB | | | Write | Check | Eject | Stop |

| Label | What it does |
| --- | --- |
| What next | Opens What goes next for the highlighted track |
| Edit | Renames the open crate or changes its folder. Not on Unsorted |
| Re-sort | Shows how sorting the whole library from scratch would change your crates, and saves the new ones if you choose. Also undoes the last re-sort. Dimmed until your first update has made crates, while you have unsaved changes, and while an update runs or a stick is being written or checked. See [Re-sort from scratch](../crates/how-crates-are-made.md#re-sort-from-scratch) |
| Merge | Merges the open crate into one you pick |
| Move | Moves the marked tracks, or the highlighted one, to a crate you pick |
| New | Makes a crate from the marked tracks, or the highlighted one |
| Dissolve | Moves the open crate's tracks to Unsorted |
| Crate | Opens the highlighted track's crate on the Crates tab. Dimmed when the track is in no crate |
| Rename | Renames the open run |
| Mix | Opens **Make a mix**. On the Runs tab, mixes the open run in its own order |
| Delete | Deletes the open run, or moves the open mix to the Bin. Asks first |
| Remove | Takes the marked tracks, or the highlighted one, out of the run. Removing the last track deletes the run, after asking |
| Undo | Undoes the last change to a run's tracks |
| Update | Starts a library update |
| Retry | Updates and re-analyses tracks that failed. See [Try failed tracks again](../library/formats.md#try-failed-tracks-again) |
| Stop | Stops the running update, mix, prepare, write or check |
| Write | Writes your crates to the chosen stick, after asking |
| Check | Shows what a write would do, without writing |
| Eject | Ejects the chosen stick |

The Welcome screen has only Help, Setup and Quit. What goes next has only Help, Setup, Save and Quit.

## Opening a tab

Click the tab's name, or hold <kbd>Alt</kbd> (<kbd>⌥</kbd> on a Mac) and press its highlighted letter.

| Key | Tab |
| --- | --- |
| <kbd>Alt</kbd>+<kbd>C</kbd> | Crates |
| <kbd>Alt</kbd>+<kbd>A</kbd> | Tracks |
| <kbd>Alt</kbd>+<kbd>T</kbd> | Tempo |
| <kbd>Alt</kbd>+<kbd>R</kbd> | Roles |
| <kbd>Alt</kbd>+<kbd>U</kbd> | Runs |
| <kbd>Alt</kbd>+<kbd>M</kbd> | Mixes |
| <kbd>Alt</kbd>+<kbd>L</kbd> | Library |
| <kbd>Alt</kbd>+<kbd>S</kbd> | USB |

## More zoom keys

<kbd>⌘</kbd>+<kbd>+</kbd> also zooms in. The **View** menu has **Zoom In**, **Zoom Out** and **Actual Size**.

## More keys in the lists

On the Crates, Tracks, Tempo, Roles and Runs tabs:

| Key | What it does |
| --- | --- |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | Move ten at a time |
| <kbd>↑</kbd> <kbd>↓</kbd> | Move through the list while you type in the filter or the search |
| <kbd>Esc</kbd> | In the box: back to the list, filter or search kept. In the list: clears the filter, or on the Tracks tab the search, keeping the highlighted track |
| <kbd>G</kbd> | Tracks, Tempo, Roles and Runs tabs: opens the highlighted track's crate on the Crates tab |
| <kbd>Del</kbd> or <kbd>Backspace</kbd> | Runs tab, tracks: takes the marked or highlighted tracks out of the run. <kbd>Backspace</kbd> is <kbd>delete</kbd> on a Mac |

Marking works on the Crates and Runs tabs. <kbd>O</kbd> orders the Crates, Tracks, Tempo and Roles tabs. Reorder a run with <kbd>Alt</kbd>+<kbd>↑</kbd> and <kbd>Alt</kbd>+<kbd>↓</kbd>.

## More keys in What goes next

| Key | What it does |
| --- | --- |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | Move eight suggestions at a time |
| <kbd>Home</kbd> <kbd>End</kbd> | First or last suggestion |
| <kbd>Enter</kbd> | Plays the highlighted suggestion |
| <kbd>Space</kbd> | With nothing on the Deck: plays the suggestions from the top |

<kbd>←</kbd> and <kbd>S</kbd> need a run of two or more tracks. Click a track under **Your run** to go back to it.

## More keys in the Mixes tab

| Key | What it does |
| --- | --- |
| <kbd>Enter</kbd> | On **+ Make a mix**: opens the dialog. On a mix: its tracks. On a track: plays the mix from there |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | Move ten mixes at a time |
| <kbd>Esc</kbd> | Clears the filter |
| <kbd>Space</kbd> | Plays or pauses the open mix |
| <kbd>N</kbd> | Next track of the playing mix |
| <kbd>P</kbd> | Start of the track, or the track before within its first 3 seconds |

## Buttons and fields

On the Library tab, the Welcome screen and the USB tab: <kbd>Tab</kbd> moves between controls, <kbd>Enter</kbd> presses a button and <kbd>Space</kbd> ticks a box or presses the focused button. Click an **Output** box to scroll it with the arrows, <kbd>PgUp</kbd>, <kbd>PgDn</kbd>, <kbd>Home</kbd> and <kbd>End</kbd>.

## In dialogs

| Key | What it does |
| --- | --- |
| <kbd>Enter</kbd> | Presses the highlighted button, or the one in focus |
| <kbd>Esc</kbd> | Cancels |
| <kbd>Tab</kbd> | Moves to the next field or button, and from the last back to the first. <kbd>Shift</kbd>+<kbd>Tab</kbd> goes the other way |
| <kbd>Alt</kbd>+letter | Jumps to the field with that letter highlighted |
| <kbd>↑</kbd> <kbd>↓</kbd> <kbd>PgUp</kbd> <kbd>PgDn</kbd> <kbd>Home</kbd> <kbd>End</kbd> | Scroll a dialog taller than the window |
| <kbd>Space</kbd> | Ticks or unticks the box in focus |

| Dialog | Letters |
| --- | --- |
| Setup | <kbd>C</kbd> **Clip length**, <kbd>R</kbd> **Crates** |
| New crate, Edit crate | <kbd>N</kbd> **Name**, <kbd>F</kbd> **Folder** |
| Move to, Merge into | <kbd>F</kbd> **Find a crate** |
| Add to | <kbd>F</kbd> **Find a run** |
| Save run, Rename run, New run, Save as run | <kbd>N</kbd> **Name** |
| Make a mix | <kbd>F</kbd> **Family**, <kbd>L</kbd> **Length**, <kbd>A</kbd> **Arc**, <kbd>S</kbd> **Start with**, <kbd>N</kbd> **Name**, <kbd>E</kbd> **Seed**, <kbd>O</kbd> **Loudness** |

- **Move to**, **Merge into** and **Add to**: type to narrow the list. <kbd>↑</kbd> <kbd>↓</kbd> move, <kbd>PgUp</kbd> <kbd>PgDn</kbd> move eight, <kbd>Enter</kbd> or a click picks.
- **New crate** and **Edit crate**: click a folder under **Folder** to use it.
- **Make a mix**: <kbd>+</kbd> and <kbd>-</kbd> change the length outside a field. See [Make a mix](../mixes/make-a-mix.md) for picking the opener.
- **Quit**: when macOS asks Crate to quit, **Cancel** is highlighted.

## While you type

In a field, letters and numbers are typed. Only <kbd>Esc</kbd>, <kbd>Enter</kbd>, <kbd>↑</kbd>, <kbd>↓</kbd>, <kbd>Tab</kbd>, <kbd>PgUp</kbd>, <kbd>PgDn</kbd> and the function keys still act. In the search on Tracks and the filter on Crates, Tempo, Roles and Runs, <kbd>⌘</kbd>+<kbd>F</kbd> acts too.

## The Deck

The player along the bottom.

| Do this | To |
| --- | --- |
| Click or drag the position bar | Jump there |
| Click the position bar, then <kbd>←</kbd> <kbd>→</kbd> | Move 5 seconds |
| Click or drag the **Volume** bar | Set the volume, in ten steps |
| Click the **Volume** bar, then <kbd>←</kbd> <kbd>→</kbd> | Volume down or up a step |
| Click the word **Volume** | Mute or unmute |
| Click **auto-advance on** or **auto-advance off** | Switch auto-advance |
| Click **shuffle on** or **shuffle off** | Switch shuffle |
| Click **◄◄**, **►** or **►►** | Previous, play or pause, next |

## With the mouse

In the lists and track tables:

- Click a crate, artist, playlist, run or mix to open it.
- Click a track to highlight it. Double-click to play it.
- Click the narrow column after the track number to play or pause.
- Crates and Runs tabs: click a track number to mark it. Click **#** to mark all, or clear the marks.
- Crates, Tracks, Tempo and Roles tabs: click **Artist**, **Title**, **BPM**, **Key** or **Energy** to order by it. Click again to reverse, and a third time for the list's own order.
- Click the path beside **Folder** to show the track in Finder.
- Tracks, Tempo, Roles and Runs tabs: click the crate beside **Crate** to open it.
- Runs tab: click **✕** to take a track out of the run.

In an open mix:

- Click or drag the timeline to play from there. Then <kbd>←</kbd> <kbd>→</kbd> move 30 seconds.
- Hover a **▼** mark to read that handover and its notes.
- Click a **↳** line to jump to that transition.
- Double-click a track to play the mix from it.
- Click **Phase** to show why each track was picked, and **Why** to go back.

Scroll bars: **▲** and **▼** move three rows, the bar moves a page, and the block drags.

On the USB tab, click a stick to pick it. For a text-mode block pointer, turn on **Text-mode mouse cursor** in [Settings](settings.md).

## If Crate can't start

The start-up screen shows the error and two buttons.

| Key | What it does |
| --- | --- |
| <kbd>T</kbd> | **Try again** |
| <kbd>O</kbd> | **Open log** |

## See also

- [The screen](../start/the-screen.md)
- [Settings](settings.md)
- [Glossary](glossary.md)
