---
title: Keys and mouse
summary: Every key Crate answers to, what the function-key bar holds in each tab, and what you can do with the mouse instead.
---

The first tables are the list the app shows when you press <kbd>?</kbd> or <kbd>F1</kbd>. The sections after them cover the function-key bar, and the keys and mouse actions that list leaves out. Letters are mostly shown as capitals, as the app shows them. Press them without <kbd>Shift</kbd> unless <kbd>Shift</kbd> is shown. Caps Lock makes no difference: Crate tells <kbd>S</kbd> from <kbd>Shift</kbd>+<kbd>S</kbd> by whether you hold <kbd>Shift</kbd>.

<!-- crate:keys -->

## The function-key bar

The bottom row of the screen shows what <kbd>F1</kbd> to <kbd>F10</kbd> do in the tab and pane you're in. A dimmed label means the key does nothing at the moment. You can click a label instead of pressing its key, and the function keys still work while you're typing in a field.

![The Deck, and under it the function-key bar: 1 Help, 2 Setup, 3 Next, 4 Edit, 6 Move, 7 New, 9 Save and 10 Quit](../img/function-key-bar.png "The function-key bar on the Crates tab")

Four keys are the same in every tab:

| Key | Label | What it does |
| --- | --- | --- |
| <kbd>F1</kbd> | Help | Opens the Help dialog |
| <kbd>F2</kbd> | Setup | Opens the Setup dialog. See [Settings](settings.md) |
| <kbd>F9</kbd> | Save | Saves your crate changes, and tries again with any run that didn't save. Dimmed when there's nothing to save |
| <kbd>F10</kbd> | Quit | Quits the Mac app. Crate asks first if you have unsaved changes, or if a stick is being written, a mix is being made or the library is being updated |

The keys in between change with the tab:

| Tab and pane | <kbd>F3</kbd> | <kbd>F4</kbd> | <kbd>F5</kbd> | <kbd>F6</kbd> | <kbd>F7</kbd> | <kbd>F8</kbd> |
| --- | --- | --- | --- | --- | --- | --- |
| Crates, the list of crates | Next | Edit | | Merge | New | Dissolve |
| Crates, the tracks | Next | Edit | | Move | New | |
| Tempo and Roles | Next | | | | | |
| Runs, the list of runs | Next | Rename | Mix | | | Delete |
| Runs, the tracks | Next | Rename | Mix | | | Remove |
| Mixes | | | Mix | | | Delete |
| Library | | | Update | | | Stop |
| USB | | | Write | Check | Eject | Stop |

| Label | What it does | When you can use it |
| --- | --- | --- |
| Next | Opens What goes next for the highlighted track | The highlighted track is in your library |
| Edit | Changes the open crate's name or folder | Any crate but Unsorted is open |
| Merge | Merges the open crate into one you pick | A crate is open |
| Move | Moves the marked tracks, or the highlighted one, to a crate you pick | A track is highlighted |
| New | Makes a crate from the marked tracks, or the highlighted one | A track is highlighted |
| Dissolve | Moves the open crate's tracks to Unsorted | Any crate but Unsorted is open |
| Rename | Renames the open run | A run is open |
| Mix | On the Runs tab, makes a mix of the open run in its own order. On the Mixes tab, opens **Make a mix** | On the Runs tab, a run is open and no mix is being made |
| Delete | On the Runs tab, deletes the open run. On the Mixes tab, moves the open mix to the Bin. Both ask first | A run or a mix is open |
| Remove | Takes the marked tracks, or the highlighted one, out of the run | A track is highlighted |
| Update | Starts a library update | No update is running and no stick is being written |
| Stop | On the Library tab, stops the update. On the USB tab, stops the write or the check | An update or a write is running |
| Write | Writes your crates to the chosen stick, after asking | The chosen stick is ready |
| Check | Shows what a write would do, without writing | The chosen stick is ready |
| Eject | Ejects the chosen stick | A stick is chosen and nothing is being written to it |

Two screens cut the bar down. The Welcome screen has only Help, Setup and Quit. While What goes next is open, the bar has only Help, Setup, Save and Quit.

## Opening a tab

Click a tab's name in the menu bar, or hold <kbd>Alt</kbd> and press its highlighted letter. On a Mac keyboard <kbd>Alt</kbd> is the <kbd>⌥</kbd> Option key.

| Key | Tab |
| --- | --- |
| <kbd>Alt</kbd>+<kbd>C</kbd> | Crates |
| <kbd>Alt</kbd>+<kbd>T</kbd> | Tempo |
| <kbd>Alt</kbd>+<kbd>R</kbd> | Roles |
| <kbd>Alt</kbd>+<kbd>U</kbd> | Runs |
| <kbd>Alt</kbd>+<kbd>M</kbd> | Mixes |
| <kbd>Alt</kbd>+<kbd>L</kbd> | Library |
| <kbd>Alt</kbd>+<kbd>S</kbd> | USB |

## More keys that work everywhere

| Key | What it does |
| --- | --- |
| <kbd>?</kbd> | Opens Help, like <kbd>F1</kbd> |
| <kbd>,</kbd> | Opens Setup, like <kbd>F2</kbd> |
| <kbd>=</kbd> | Volume up, like <kbd>+</kbd> |
| <kbd>⌘</kbd>+<kbd>Q</kbd> | Quits the Mac app, like <kbd>F10</kbd> |
| <kbd>⌘</kbd>+<kbd>+</kbd> | Zooms in, like <kbd>⌘</kbd>+<kbd>=</kbd> |

The Mac app's **View** menu has the zoom keys as **Zoom In**, **Zoom Out** and **Actual Size**.

## More keys in the lists

These work on the Crates, Tempo, Roles and Runs tabs.

| Key | What it does |
| --- | --- |
| <kbd>Shift</kbd>+<kbd>Tab</kbd> | Switches between the list and the tracks, like <kbd>Tab</kbd> |
| <kbd>→</kbd> or <kbd>Enter</kbd> | In the list: goes to the tracks |
| <kbd>←</kbd> | In the tracks: goes back to the list |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | In the list: moves ten at a time |
| <kbd>↑</kbd> <kbd>↓</kbd> | While you type in the filter: still move through the list |
| <kbd>Esc</kbd> | In the filter: goes back to the list and keeps the filter. In the list: clears the filter |
| <kbd>⌘</kbd>+<kbd>A</kbd> | Marks or unmarks everything, like <kbd>Ctrl</kbd>+<kbd>A</kbd> |
| <kbd>E</kbd> | Crates tab: **Edit**, like <kbd>F4</kbd> |
| <kbd>M</kbd> | Crates tab: **Merge into…** |
| <kbd>D</kbd> | Crates tab: **Dissolve**. Runs tab: **Delete** |
| <kbd>R</kbd> | Runs tab: **Rename**, like <kbd>F4</kbd> |
| <kbd>K</kbd> | Runs tab: **Make a mix from this run**, like <kbd>F5</kbd> |
| <kbd>Delete</kbd> or <kbd>Backspace</kbd> | Runs tab, in the tracks: takes the marked tracks, or the highlighted one, out of the run |

Marking works on the Crates and Runs tabs only. Ordering with <kbd>O</kbd> works on the Crates, Tempo and Roles tabs: a run always keeps the order you built it in.

## More keys in What goes next

| Key | What it does |
| --- | --- |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | Move eight suggestions at a time |
| <kbd>Home</kbd> <kbd>End</kbd> | Jump to the first or last suggestion |
| <kbd>Enter</kbd> | Plays the highlighted suggestion |
| <kbd>Space</kbd> | With nothing on the Deck: plays the suggestions from the top |
| <kbd>Backspace</kbd> | Takes the last track off your run, like <kbd>←</kbd> and <kbd>B</kbd> |

<kbd>←</kbd> and <kbd>S</kbd> need a run of at least two tracks. With the mouse, click a track under **Your run** to go back to it.

## More keys in the Mixes tab

| Key | What it does |
| --- | --- |
| <kbd>M</kbd> | Opens **Make a mix**, like <kbd>F5</kbd> |
| <kbd>Enter</kbd> | On **+ Make a mix**: opens the dialog. On a mix: goes to its tracks. On a track: plays the mix from that track |
| <kbd>→</kbd> <kbd>←</kbd> | Go to the open mix's tracks, or back to the list |
| <kbd>Shift</kbd>+<kbd>Tab</kbd> | Switches between the list and the tracks, like <kbd>Tab</kbd> |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | In the list: move ten mixes at a time |
| <kbd>Esc</kbd> | In the list or the filter: clears the filter |
| <kbd>Space</kbd> | Plays or pauses the open mix |
| <kbd>N</kbd> | While a mix plays: jumps to its next track |
| <kbd>P</kbd> | While a mix plays: goes back to the start of the track, or to the track before if you're within its first 3 seconds |

## More keys in the Library tab and the Welcome screen

| Key | What it does |
| --- | --- |
| <kbd>U</kbd> | Library tab: **Update the library**, like <kbd>F5</kbd> |
| <kbd>B</kbd> | Welcome screen: **Build my crates** |
| <kbd>O</kbd> | Welcome screen: **Open my crates**, once they're built |

On these two screens and the USB tab, <kbd>Tab</kbd> moves between the buttons, tick boxes and fields, <kbd>Enter</kbd> presses a button and <kbd>Space</kbd> ticks a box. On these screens, once <kbd>Tab</kbd> has put a button in focus, <kbd>Space</kbd> presses that button instead of playing or pausing. Click in an **Output** box and the arrow keys, <kbd>PgUp</kbd>, <kbd>PgDn</kbd>, <kbd>Home</kbd> and <kbd>End</kbd> scroll it.

## In dialogs

| Key | What it does |
| --- | --- |
| <kbd>Enter</kbd> | Does what the highlighted button does, such as **OK** or **Make the mix**. With another button in focus, presses that one |
| <kbd>Esc</kbd> | Cancels and closes the dialog |
| <kbd>Tab</kbd> | Moves between the fields and buttons |
| <kbd>Alt</kbd>+letter | Jumps to the field with that letter highlighted in its label |
| <kbd>↑</kbd> <kbd>↓</kbd> <kbd>PgUp</kbd> <kbd>PgDn</kbd> <kbd>Home</kbd> <kbd>End</kbd> | Scroll a dialog that's too long for the window, such as Help |
| <kbd>Space</kbd> | Ticks or unticks the box in focus |

The letters, dialog by dialog:

| Dialog | Letters |
| --- | --- |
| Setup | <kbd>C</kbd> **Clip length** |
| New crate, Edit crate | <kbd>N</kbd> **Name**, <kbd>F</kbd> **Folder** |
| Move to, Merge into | <kbd>F</kbd> **Find a crate** |
| Save run, Rename run | <kbd>N</kbd> **Name** |
| Make a mix | <kbd>F</kbd> **Family**, <kbd>L</kbd> **Length**, <kbd>A</kbd> **Arc**, <kbd>S</kbd> **Start with**, <kbd>N</kbd> **Name**, <kbd>E</kbd> **Seed** |

Some dialogs have keys of their own:

- **Move to** and **Merge into**: type to narrow the list of crates. <kbd>↑</kbd> and <kbd>↓</kbd> move through it, <kbd>PgUp</kbd> and <kbd>PgDn</kbd> move eight at a time and <kbd>Enter</kbd> picks the highlighted crate. Clicking a crate picks it straight away.
- **New crate** and **Edit crate**: click a folder's name under **Folder** to use it.
- **Make a mix**: <kbd>+</kbd> and <kbd>-</kbd> change the length unless you're typing in a field. [Make a mix](../mixes/make-a-mix.md) has the keys for picking the opener.
- **Quit**: when macOS asks Crate to quit, from the Dock or at a log out, the dialog opens with **Cancel** highlighted and <kbd>Enter</kbd> cancels.

## While you type

When the cursor is in a field, such as the filter, letters and numbers go into the field. Only <kbd>Esc</kbd>, <kbd>Enter</kbd>, <kbd>↑</kbd>, <kbd>↓</kbd>, <kbd>Tab</kbd>, <kbd>PgUp</kbd>, <kbd>PgDn</kbd> and the function keys keep their meaning.

## The Deck

The Deck is the player along the bottom of the screen.

| Do this | To |
| --- | --- |
| Click or drag along the position bar | Jump to that point in the track or mix |
| Click the position bar, then <kbd>←</kbd> <kbd>→</kbd> | Move 5 seconds back or on |
| Click or drag along the **Volume** bar | Set the volume, in ten steps |
| Click the **Volume** bar, then <kbd>←</kbd> <kbd>→</kbd> | Turn the volume down or up a step |
| Click the word **Volume** | Mute, or unmute |
| Click **auto-advance on** or **auto-advance off** | Turn auto-advance off or on |
| Click **shuffle on** or **shuffle off** | Turn shuffle off or on |
| Click **◄◄**, **►** or **►►** | Previous track, play or pause, next track |

## With the mouse

In the lists and the track tables:

- Click a crate, playlist, run or mix to open it.
- Click a track to highlight it. Double-click it to play it.
- Click the narrow column between a track's number and its artist to play or pause that track.
- On the Crates and Runs tabs, click a track's number to mark or unmark it. Click the **#** heading to mark every track, or to clear the marks when some are set.
- On the Crates, Tempo and Roles tabs, click the **Artist**, **Title**, **BPM**, **Key** or **Energy** heading to order by it. Click it again to reverse the order, and a third time to go back to the list's own order.
- Click the path beside **Folder**, under the tracks, to show the highlighted track in Finder.
- On the Runs tab, click the **✕** at the end of a row to take that track out of the run.

In an open mix:

- Click or drag along the timeline to play from that point. Once you've clicked it, <kbd>←</kbd> and <kbd>→</kbd> move 30 seconds back or on.
- Hold the pointer over a **▼** mark on the timeline to read the handover there, its verdict and any notes.
- Click a line that starts with **↳** to jump to that transition.
- Double-click a track to play the mix from it.
- Click the **Phase** heading to show why each track was picked, and **Why** to go back.

Scroll bars work as they look:

- Click **▲** or **▼** to move three rows.
- Click the bar above or below the block to move a page.
- Drag the block.

On the USB tab, click a stick to pick it. If you'd like the pointer drawn as a text-mode block, turn on **Text-mode mouse cursor** in [Settings](settings.md).

## If Crate can't start

When the Mac app can't start its engine, the start-up screen shows what went wrong and two buttons.

| Key | What it does |
| --- | --- |
| <kbd>T</kbd> | **Try again** |
| <kbd>O</kbd> | **Open log** |

## See also

- [The screen](../start/the-screen.md)
- [Settings](settings.md)
- [Glossary](glossary.md)
