---
title: The screen
summary: A tour of Crate's window, from the menu bar and its seven tabs at the top to the function keys along the bottom, with the text mouse, zoom, Help and quitting on the way.
---

## The layout

Crate's window has four parts, from top to bottom:

1. The **menu bar**, with the tabs on the left and the clock on the right.
2. **Two panes** side by side, which change with the tab.
3. The **Deck**, which plays tracks and mixes.
4. The **function-key bar**, which shows what <kbd>F1</kbd> to <kbd>F10</kbd> do right now.

Crate is built for the keyboard, and the mouse works throughout: tabs, rows, buttons and function-key slots can all be clicked.

![The Crates tab, with the list of crates on the left, the open crate's tracks on the right, the Deck playing a track and the function keys along the bottom](../img/screen-overview.png "The Crates tab with a track playing")

## The menu bar and tabs

Each tab has one highlighted letter. Hold <kbd>Alt</kbd>, the key also marked Option or ⌥, and press that letter to open the tab.

| Tab | Key | What's there |
| --- | --- | --- |
| **Crates** | <kbd>Alt</kbd>+<kbd>C</kbd> | Your crates and the tracks in each. See [Browsing crates](../crates/browsing.md) and [Editing crates](../crates/editing.md). |
| **Tempo** | <kbd>Alt</kbd>+<kbd>T</kbd> | The tempo playlists. See [Tempo and Roles](../crates/tempo-and-roles.md). |
| **Roles** | <kbd>Alt</kbd>+<kbd>R</kbd> | Warm-up, peak time and closing playlists. |
| **Runs** | <kbd>Alt</kbd>+<kbd>U</kbd> | Chains of tracks you build with What goes next. See [Runs](../playing/runs.md). |
| **Mixes** | <kbd>Alt</kbd>+<kbd>M</kbd> | The DJ mixes you've made. See [Make a mix](../mixes/make-a-mix.md) and [Reading a mix](../mixes/reading-a-mix.md). |
| **Library** | <kbd>Alt</kbd>+<kbd>L</kbd> | Your music folders, the Discogs token, the models and the update. See [Update your library](../library/updating.md). |
| **USB** | <kbd>Alt</kbd>+<kbd>S</kbd> | Writing your crates to a USB stick. See [Writing a stick](../decks/writing-a-stick.md). |

The tab keys don't act while a dialog is open or while you're typing in a field such as **Filter**. Press <kbd>Esc</kbd> to leave the field first.

The right-hand end of the menu bar shows, from left to right:

- **A message.** What Crate last did, such as "Library updated" or "Shuffle on". A message stays for six seconds. When there is no newer message and you have crate edits you haven't saved, this spot reads "◆ Unsaved changes · F9 saves". If a run couldn't be saved, it reads "Runs not saved · F9 tries again".
- **A new version**, when Crate has found one: `Crate 1.19.0 is available`, then **Restart to update**. The button is dimmed while restarting would lose something, and says why. When a message needs the room, this shortens to `Crate 1.19.0`. If that isn't enough, **Restart to update** and then the version step aside until the message goes. If Crate can't restart yet or the update fails, a message says so in a few words, such as `Can't restart yet: unsaved changes`, and **Help** has the whole sentence. See [Getting a new version](../help/upgrading.md#getting-a-new-version).
- **The zoom level**, when it isn't 100%.
- **The clock.** The word Crate, then the date and time.

## The two panes

On most tabs the left pane is a list and the right pane shows what you picked from it. The name of each pane is on its top border.

| Tab | Left pane | Right pane |
| --- | --- | --- |
| **Crates** | **Crates**, the list of crates | **Crate**, the tracks in the one you opened |
| **Tempo** | **Tempo** | **Tempo** |
| **Roles** | **Roles** | **Role** |
| **Runs** | **Runs** | **Run** |
| **Mixes** | **Mixes** | **Mix**, or **Make a mix** on the top row of the list |
| **Library** | **Library**, the numbers and settings | **Update** |
| **USB** | **Sticks** | **Write**, or **Write to** and the stick's name once one is picked |

On Crates, Tempo, Roles, Runs and Mixes, the keys act on one pane at a time. That pane's name is highlighted, and <kbd>Tab</kbd> switches to the other one. The bottom border counts where you are: the list pane shows how many of its rows the filter is letting through, such as `12 of 40`, and the track pane shows which track you're on, such as `3 / 25`.

On the Crates tab, a `*` after **Crate** means you have unsaved crate edits.

When you press <kbd>F3</kbd> on a track, a **What goes next** panel opens over the track pane. See [What goes next](../playing/what-goes-next.md).

## The function keys

The bar along the bottom has ten slots, numbered 1 to 10 for <kbd>F1</kbd> to <kbd>F10</kbd>. A slot with a dimmed name does nothing at the moment, and an empty slot does nothing on this tab. You can click a slot instead of pressing its key.

Four keys are the same on every tab:

| Key | Name | What it does |
| --- | --- | --- |
| <kbd>F1</kbd> | **Help** | Lists every key. <kbd>?</kbd> does the same. |
| <kbd>F2</kbd> | **Setup** | Opens the settings. <kbd>,</kbd> does the same. |
| <kbd>F9</kbd> | **Save** | Saves your crate edits, and any run that didn't save. It's lit only when there's something to save. |
| <kbd>F10</kbd> | **Quit** | Quits Crate. |

The rest change with the tab:

| Key | Crates | Tempo, Roles | Runs | Mixes | Library | USB |
| --- | --- | --- | --- | --- | --- | --- |
| <kbd>F3</kbd> | Next | Next | Next | | | |
| <kbd>F4</kbd> | Edit | | Rename | | | |
| <kbd>F5</kbd> | | | Mix | Mix | Update | Write |
| <kbd>F6</kbd> | Merge or Move | | | Stop | Retry | Check |
| <kbd>F7</kbd> | New | | | | | Eject |
| <kbd>F8</kbd> | Dissolve | | Delete or Remove | Delete | Stop | Stop |

On Crates and Runs, two slots depend on the pane you're in:

- On **Crates**, <kbd>F6</kbd> is **Merge** in the list of crates and **Move** in the tracks. <kbd>F8</kbd> is **Dissolve** in the list and empty in the tracks.
- On **Runs**, <kbd>F8</kbd> is **Delete** in the list of runs and **Remove** in the tracks.

**Next** is [What goes next](../playing/what-goes-next.md) for the highlighted track. While that panel is open, the bar only has **Help**, **Setup**, **Save** and **Quit**. On the Welcome screen it only has **Help**, **Setup** and **Quit**.

The function keys still work while you're typing in a field. They don't work while a dialog is open.

> [!TIP]
> On a Mac laptop the top row of keys changes the brightness and volume unless you hold <kbd>fn</kbd>. Hold <kbd>fn</kbd> and press <kbd>F5</kbd>, or turn on "Use F1, F2, etc. keys as standard function keys" in System Settings › Keyboard.

## The Deck

The **Deck** sits under the panes on every tab. From left to right it has:

- A large clock that counts through the track.
- The artist and title of what's playing, a progress bar you can click or drag to move through the track, and a line that says how much of each track plays and whether auto-advance and shuffle are on.
- Previous, play or pause, and next buttons.
- The BPM, key and energy of what's playing, and the volume.

<kbd>Space</kbd> plays or pauses, and <kbd>N</kbd> and <kbd>P</kbd> go to the next or previous track. [Browsing crates](../crates/browsing.md) covers playing in full, and [Keys and mouse](../reference/keys.md) lists every key.

## The mouse and the text mouse

Crate works with the mouse as it is: click a tab, a row, a button or a function-key slot.

If you'd like the pointer to match the text-mode look, turn on the text mouse:

1. Press <kbd>F2</kbd> or <kbd>,</kbd> to open **Setup**.
2. Under **Options**, tick **Text-mode mouse cursor**.
3. Press <kbd>Enter</kbd>, or choose **OK**.

The Mac's pointer disappears inside Crate's window. In its place a block the size of one character moves from cell to cell, and inverts the colours of whatever is under it. It clicks the same as before.

The text mouse is off to begin with, and Crate remembers your choice. [Settings](../reference/settings.md) lists the others.

## Zoom

If the text is too small, zoom the whole window in.

| Key | What it does |
| --- | --- |
| <kbd>⌘</kbd>+<kbd>=</kbd> | Zoom in |
| <kbd>⌘</kbd>+<kbd>-</kbd> | Zoom out |
| <kbd>⌘</kbd>+<kbd>0</kbd> | Back to 100% |

<kbd>⌘</kbd>+<kbd>+</kbd> zooms in as well. The same three are in the **View** menu as **Zoom In**, **Zoom Out** and **Actual Size**.

- There are five levels: 100%, 125%, 150%, 175% and 200%.
- When the window is too small for the next level, Crate makes it bigger and centres it on the screen. Zooming out leaves the window the size it is.
- If the screen has no room for the next level, the zoom stays where it is and the menu bar says how far it can go, such as "This screen has room for up to 175%".
- While the zoom isn't 100%, the menu bar shows the level beside the clock.
- Crate remembers the level and opens at it next time. On a screen too small for it, Crate opens at the highest level that fits.

## Help and Setup

<kbd>F1</kbd> or <kbd>?</kbd> opens **Help**. Under **Version** it names the version of Crate you're running, such as `This is Crate 1.11.1.`, then, in a copy of Crate that can install new versions, says whether there's a newer one, with **Check for a new version** or **Restart to update**. Under **Manual** it links to these docs. Then it lists every key under ten headings: Anywhere, Moving around, Listening, Building runs, Sorting crates, Runs, Mixes, The library, USB sticks and Zoom. Scroll it with <kbd>↑</kbd> and <kbd>↓</kbd> or <kbd>PgUp</kbd> and <kbd>PgDn</kbd>, and close it with <kbd>Enter</kbd> or <kbd>Esc</kbd>. [Keys and mouse](../reference/keys.md) has the same list.

<kbd>F2</kbd> or <kbd>,</kbd> opens **Setup**, with the clip length and two options: **Auto-advance to the next track** and **Text-mode mouse cursor**. In a copy of Crate that can install new versions it also has **Check for a new version once a day**, which is on to begin with. See [Settings](../reference/settings.md).

In any dialog, <kbd>Enter</kbd> confirms and <kbd>Esc</kbd> cancels.

## Quitting

Press <kbd>F10</kbd> or <kbd>⌘</kbd>+<kbd>Q</kbd>, or close the window. If there is nothing to lose, Crate quits at once.

If there is, a **Quit** dialog says what you'd lose:

| When | It says |
| --- | --- |
| You have crate edits or runs that aren't saved | You have unsaved changes. Save them before you go? |
| A stick is being written | `MYSTICK` is still being written. If you quit now, it may hold a half-written track, so write it again before you play from it. |
| A mix is being made | A mix is still being made. If you quit now, you'll need to make it again. |
| The library is being updated | Your library is still being updated. If you quit now, the next update picks up where this one stopped. |

`MYSTICK` stands for the name of your stick. When more than one applies, the dialog gives each warning in turn.

![The Quit dialog over the Crates tab, saying there are unsaved changes, with Save and quit, Don't save and Cancel](../img/quit-unsaved.png "Quitting with unsaved changes")

The buttons depend on whether you have unsaved changes:

| Button | When it's offered | What it does |
| --- | --- | --- |
| **Save and quit** | You have unsaved changes | Saves your crate edits and runs, then quits. If the save fails, Crate stays open. |
| **Don't save** | You have unsaved changes | Quits without saving. |
| **Quit anyway** | Nothing is unsaved, but Crate is busy | Quits, and stops the stick write, mix or update. |
| **Cancel** | Always | Goes back to Crate. <kbd>Esc</kbd> does the same. |

> [!WARNING]
> **Don't save** throws away every crate edit since your last save.

Crate also asks when macOS is the one quitting it: from the Dock, or when you log out, restart or shut down. If there's something to lose, it stops that quit, brings its window to the front and shows the same dialog with **Cancel** already chosen, so a stray <kbd>Enter</kbd> doesn't quit.

## See also

- [Browsing crates](../crates/browsing.md)
- [Keys and mouse](../reference/keys.md)
- [Settings](../reference/settings.md)
- [Editing crates](../crates/editing.md)
