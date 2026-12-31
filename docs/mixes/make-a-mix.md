---
title: Make a mix
summary: Pick a family, a length and an arc, and Crate picks, beatmatches and renders the mix as one MP3.
---

## Before you start

- Crate mixes one dance family at a time: House, Techno, Electro & Breaks, Drum & Bass, Trance, Hard Dance, Funk & Soul or Hip-Hop & R&B.
- A family needs at least **40 tracks** before Crate offers it.
- The first mixes from a family are the slowest, as Crate analyses each new track once. To do that in advance, see [Preparing ahead](preparing.md).

## Make one

1. On the **Mixes** tab, press <kbd>F5</kbd> or <kbd>M</kbd>.
2. Choose a **Family**.
3. Set the **Length**: 20 minutes to 6 hours in steps of 10 minutes, starting at 1 hour. <kbd>+</kbd> and <kbd>-</kbd> change it. A 6-hour mix needs about 15 GB of free disk space while it's made.
4. Choose an **Arc**. See [Energy arcs](energy-arcs.md).
5. Optionally pick a track under **Start with**, a **Name** (empty uses the family and arc, such as `House journey`) and the [options](#more-options).
6. Press <kbd>Enter</kbd> or choose **Make the mix**.

![The Make a mix dialog, with House chosen under Family, 1 h under Length and Journey under Arc, then Start with, Name, Seed, Quick preview, Plan only, the vocal and run options, Loudness and a Prepare House button](../img/make-a-mix-dialog.png "The Make a mix dialog")

<kbd>Alt</kbd> and an underlined letter jumps to that field. The dialog keeps your choices until you quit.

## While it's being made

The **+ Make a mix** row shows progress, and the pane beside it shows the step. When it's done, the mix joins the list marked **new**. If it fails, the row says **failed** and the pane gives the reason.

Crate makes one mix at a time. <kbd>F6</kbd> or **Stop** cancels it, and so does quitting. A stopped mix isn't kept unless it was already written.

A mix can come out shorter than you asked if Crate runs out of tracks that follow on well.

## Pick the opener

Type part of the artist, title or path under **Start with**. <kbd>Enter</kbd> takes the first match, or move to another with <kbd>↓</kbd> <kbd>↑</kbd>. **Family** changes to match. The **✕** lets the arc choose again.

The opener must be beatmatchable: a steady tempo, at least 64 bars, analysed, and its file still there. If not, the mix fails with `Can't start with`.

## Another take

Change the **Seed** and make it again for a different mix from the same settings.

## More options

| Option | What it does | Default |
| --- | --- | --- |
| **Quick preview** | Faster, lower-quality time-stretch. Good for judging a tracklist | Off |
| **Plan only** | Plans the mix without rendering it. The mix is marked `[plan only]` and has no audio | Off |
| **Take a vocal out where two vocals would clash** | Removes one of two clashing vocals in a transition | On |
| **Save the tracklist as a run on the Runs tab** | Saves the tracks as a [run](../playing/runs.md) | Off |
| **Loudness** | Mastering level, −24 to −6 LUFS. −9 sits closer to club tracks | −14 |

## What you get

A folder in `~/.crate/mixes` with a 320 kbps MP3. **Plan only** mixes have no `mix.mp3` or `mix.cue`.

```text
~/.crate/mixes/20261219-1402-house-journey/
├── mix.mp3         the mix, with a chapter for each track
├── mix.cue         cue sheet
├── tracklist.txt   times, keys, tempos and each handover
└── mix.json        the plan and the checks, as data
```

See [Reading a mix](reading-a-mix.md).

## Other ways to make one

- To mix your own tracks in your order, use a [run](../playing/runs.md).
- [crate mix](../commands/mix.md) does the same, and allows lengths and loudness outside the dialog's ranges.

## See also

- [Energy arcs](energy-arcs.md)
- [Reading a mix](reading-a-mix.md)
- [How mixing works](how-mixing-works.md)
- [crate mix](../commands/mix.md)
