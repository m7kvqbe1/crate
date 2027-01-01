---
title: What goes next
summary: Press F3 or choose What goes next on any track to see what in your library mixes in after it, best first.
---

## Open it

Highlight a track in the **Crates**, **Tracks**, **Tempo**, **Roles** or **Runs** tab and choose **What goes next** above the tracks, or press <kbd>F3</kbd>, <kbd>W</kbd> or <kbd>→</kbd> in the tracks pane. The panel lists up to 12 suggestions under **Your run**.

![The What goes next panel over the Crates tab: Your run holds three tracks, and the list under it shows each suggestion's Score, Alike, Key move, Tempo and Energy](../img/what-goes-next.png "What goes next, three tracks into a run")

The first look after Crate starts, or after the library changes, takes longer.

## Which tracks are suggested

Any track in your library that passes all three tests:

- **Tempo** within 6%, or within 6% once halved or doubled.
- **Key** is the same, one step either way on the Camelot wheel, the relative key or two steps up. A track with an unknown key passes too.
- **Not in your run yet**, nor another version of a tune in it (a remix, dub or edit of the same title).

## How they're ranked

Each suggestion gets a **Score** out of 1:

| Part | Share |
| --- | --- |
| How alike they sound | 50% |
| Key move | 25% |
| Tempo shift, falling to nothing at 6% | 15% |
| Energy change | 10% |

Sound leads. Key, tempo and energy break ties.

## What the columns mean

| Column | Shows |
| --- | --- |
| **Alike** | How close it is in sound and styles, as a percentage |
| **Key move** | How its key relates to the track you're on |
| **Tempo** | The pitch change to match it: `+2.5%` is 2.5% faster. `half-time` or `double-time` means it compares after halving or doubling |
| **Energy** | `lifts` (more than 0.1 higher), `drops` (more than 0.1 lower) or `holds` |

The line under the list shows the highlighted track's **Folder**, **Styles** and **Family**.

### Key move

| It says | From 8A | Share of the key marks |
| --- | --- | --- |
| `same key` | 8A | All |
| `+1 key` / `−1 key` | 9A / 7A | 90% |
| `relative key` | 8B | 85% |
| `+2 key lift` | 10A | 60% |
| `key unknown` | | 50% |

The wheel wraps: `+1 key` from 12A is 1A.

## Things to keep in mind

- A `key unknown` suggestion hasn't been key-checked. Listen first.
- `half-time` and `double-time` suggestions only fit if you mix across the halved or doubled beat.
- `Nothing mixable found for this one.` means nothing passed all three tests.
- A line starting `Couldn't find what goes next` gives the reason. If it asks `Is Crate still running?`, see [Troubleshooting](../help/troubleshooting.md).

## Listen to a suggestion

<kbd>Enter</kbd> or a double-click plays the highlighted suggestion, and the rest queue behind it. Other playback keys work as they do [in a crate](../crates/browsing.md).

## Build a run

| Key | Button | What it does |
| --- | --- | --- |
| <kbd>→</kbd> or <kbd>A</kbd> | **Add to run ►** | Add the suggestion to your run and show what goes after it |
| <kbd>←</kbd>, <kbd>T</kbd> or <kbd>Backspace</kbd> | **◄ Take off** | Take the last track off your run |
| <kbd>S</kbd> | **Save run…** | Save the run to the **Runs** tab (two tracks or more) |
| <kbd>Esc</kbd> | **Close** | Close the panel. With two tracks or more, Crate asks first |

Click an earlier track in **Your run** to go back to it. The tracks after it come off.

## Add to a saved run

Open What goes next on a track of a run on the **Runs** tab, and the panel builds onto that run. The line at the top starts with the run's name, then the track you started from, your picks and how many tracks of the run come after them. What you add goes in after the track you started from.

![What goes next over the Runs tab: the top line names the run, then track 3, the track added after it and how many more of the run follow](../img/what-goes-next-run.png "Adding to a saved run")

**Save to run** (<kbd>S</kbd>) puts your picks into the run. See [Add to a run with What goes next](runs.md#add-to-a-run-with-what-goes-next).

[Runs](runs.md) covers what to do with a saved run.

## See also

- [Runs](runs.md)
- [Browsing crates](../crates/browsing.md)
- [Tempo and Roles](../crates/tempo-and-roles.md)
- [crate next](../commands/next.md)
- [Keys](../reference/keys.md)
