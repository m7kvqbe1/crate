---
title: What goes next
summary: Highlight any track and press F3. Crate lists the tracks from your whole library that would mix in after it, best first, and lets you follow one suggestion to the next to build a run.
---

## Open it

1. In the **Crates**, **Tempo**, **Roles** or **Runs** tab, highlight a track.
2. Press <kbd>F3</kbd>. In the tracks pane, <kbd>→</kbd> does the same.

The **What goes next** panel opens over the tracks. Under **Your run** it shows the track you started from, then a line such as `After Artist — Title · 124.0 BPM · 8A`, then up to 12 suggestions.

![The What goes next panel over the Crates tab: Your run holds three tracks, and the list under it shows each suggestion's Score, Alike, Key move, Tempo and Energy](../img/what-goes-next.png "What goes next, three tracks into a run")

While Crate works them out, the panel reads `Listening through the library…`. The first time after Crate starts, and the first time after the library changes, takes longer than the rest.

## Which tracks are suggested

Suggestions come from every track in your library, not only the crate you're in. A track is suggested only if all of these are true:

- **Its tempo is within 6% of the track you're on**, so a pitch change of no more than 6% matches the two. A track at half or double the tempo counts too, when halving or doubling brings it within 6%.
- **Its key fits.** That means the same key, one step either way round the Camelot wheel, the relative key, or two steps up. A track is also let through when Crate doesn't know its key, or the key of the track you're on.
- **It isn't in your run already**, and it isn't another version of a tune in your run, such as a remix, a dub or an edit of the same title.

## How they're ranked

Crate gives each suggestion a score out of 1 and lists the highest first. The score has four parts:

| Part | Share | Full marks for |
| --- | --- | --- |
| How alike the two tracks sound | 50% | Tracks with the same sound and styles |
| The key move | 25% | The same key. See the table below for the others |
| The tempo shift | 15% | The same tempo, falling to nothing at 6% |
| The change in energy | 10% | The same energy, falling as the two move apart |

So the list is mostly about sound. Key, tempo and energy settle the order among tracks that sound much alike.

The **Score** column shows it, so you can tell a close call from a clear winner. [crate next](../commands/next.md) prints it too.

## What the columns mean

| Column | What it shows |
| --- | --- |
| **#** | The suggestion's place in the list |
| (unnamed) | **♫** on the track that is playing, **♪** when it's paused. Click here to play or pause it |
| **Artist**, **Title** | The suggested track |
| **BPM** | Its tempo |
| **Key** | Its key as a Camelot code |
| **Score** | Its score out of 1, as worked out [above](#how-they-re-ranked). Higher mixes better |
| **Alike** | How close it is to the track you're on in sound and styles, as a percentage |
| **Key move** | How its key relates to the key of the track you're on |
| **Tempo** | How much faster (`+`) or slower (`-`) it is than the track you're on, as a percentage |
| **Energy** | Whether the energy `lifts`, `holds` or `drops` when you go from the track you're on to this one |

The line under the list gives the highlighted suggestion's **Folder**, its **Styles** and its **Family**.

### Key move

| It says | What it means | Example from 8A | Share of the key marks |
| --- | --- | --- | --- |
| `same key` | The same Camelot code | 8A | All |
| `+1 key` | One step up the wheel, same letter | 9A | 90% |
| `−1 key` | One step down the wheel, same letter | 7A | 90% |
| `relative key` | The same number, other letter | 8B | 85% |
| `+2 key lift` | Two steps up the wheel, same letter | 10A | 60% |
| `key unknown` | Crate doesn't know one of the two keys | | 50% |

The wheel joins up, so `+1 key` from 12A is 1A.

### Tempo

The figure is the pitch change that would match the two tracks. `+2.5%` means the suggestion is 2.5% faster than the track you're on.

`half-time` after the figure means the suggestion runs at about half the tempo, and `double-time` at about double. The figure then compares the two after halving or doubling. From a 174 BPM track, an 86 BPM suggestion shows `-1.1% half-time`.

### Energy

Energy is the same 0 to 1 figure the **Energy** meter shows in the track lists. `lifts` means the suggestion is more than 0.1 higher, `drops` more than 0.1 lower, and `holds` anything in between.

## Things to keep in mind

- **Suggestions rest on the BPM, key and energy Crate measured.** A suggestion marked `key unknown` hasn't been checked for key at all, so listen before you rely on it.
- **`half-time` and `double-time` suggestions aren't at your tempo.** They fit only if you mean to mix across the halved or doubled beat.
- **Nothing listed.** `Nothing mixable found for this one.` means no track in your library passes all three tests above.
- **Something went wrong.** A line starting `Couldn't find what goes next` gives the reason. If it asks `Is Crate still running?`, see [Troubleshooting](../help/troubleshooting.md).

## Listen to a suggestion

| Key | What it does |
| --- | --- |
| <kbd>↑</kbd> <kbd>↓</kbd> | Move the highlight |
| <kbd>PgUp</kbd> <kbd>PgDn</kbd> | Move eight suggestions |
| <kbd>Home</kbd> <kbd>End</kbd> | Go to the first or last suggestion |
| <kbd>Enter</kbd> | Play the highlighted suggestion. A double-click does the same |
| <kbd>Space</kbd> | Play or pause. With nothing loaded, play the suggestions from the top |
| <kbd>N</kbd> <kbd>P</kbd> | Next or previous track |

The other suggestions line up behind the one you play, so with auto-advance on you hear them one after another. Clip length, auto-advance, shuffle and volume work as they do [everywhere else](../crates/browsing.md).

## Follow one suggestion to the next

Following a suggestion adds it to your run and asks the same question again: what goes next after this one?

| Key | Button | What it does |
| --- | --- | --- |
| <kbd>→</kbd> or <kbd>F</kbd> | **Follow ►** | Add the highlighted suggestion to your run and show what goes after it |
| <kbd>←</kbd>, <kbd>B</kbd> or <kbd>Backspace</kbd> | **◄ Back** | Take the last track off your run and go back to the suggestions before it. It does nothing while the run is only the track you started from |
| <kbd>S</kbd> | **Save run…** | Save the run to the **Runs** tab. It needs at least two tracks |
| <kbd>Esc</kbd> | **Close** | Close the panel. A run you haven't saved is gone |

**Your run** shows each track you've followed, numbered in order. Click an earlier track there to go back to it. The tracks after it come off the run.

While the panel is open, the function keys are down to **Help**, **Setup**, **Save** and **Quit**.

[Runs](runs.md) carries on from here: saving a run, mixing it and taking it to the decks.

## See also

- [Runs](runs.md)
- [Browsing crates](../crates/browsing.md)
- [Tempo and Roles](../crates/tempo-and-roles.md)
- [crate next](../commands/next.md)
- [Keys](../reference/keys.md)
