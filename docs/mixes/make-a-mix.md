---
title: Make a mix
summary: Pick a family, a length and an energy arc. Crate chooses the tracks, orders them by key, tempo and energy, then beatmatches them and renders the whole mix as one MP3.
---

## Before you start

- Crate mixes one dance family at a time: House, Techno, Electro & Breaks, Drum & Bass, Trance, Hard Dance, Funk & Soul or Hip-Hop & R&B.
- A family needs at least **40 tracks** in your library before Crate offers it.
- The first mixes from a family take longest, because Crate finds the beats and bars of each track it picks before it can mix it. It keeps what it finds, so later mixes are quicker. **Prepare** in the dialog does that work in advance: see [Preparing ahead](preparing.md).

## Make one

1. Open the **Mixes** tab and press <kbd>F5</kbd> or <kbd>M</kbd>.
2. Choose a **Family**. Only families with enough tracks are listed.
3. Set the **Length** with <kbd>+</kbd> and <kbd>-</kbd>, or the arrows beside it: 20 to 120 minutes, in steps of 10. It starts at 60.
4. Choose an **Arc**, the shape the energy takes across the mix. [Energy arcs](energy-arcs.md) shows all six.
5. If you like, search under **Start with** for the track to open on.
6. If you like, give the mix a **Name**. Left empty, it takes the family and the arc, such as `House journey`.
7. If you like, change the options under **Seed**. [More options](#more-options) says what each does.
8. Press <kbd>Enter</kbd>, or choose **Make the mix**.

![The Make a mix dialog, with House chosen under Family, 60 min under Length and Journey under Arc, then Start with, Name, Seed, Quick preview, Plan only, the vocal and run options, Loudness and a Prepare House button](../img/make-a-mix-dialog.png "The Make a mix dialog")

<kbd>+</kbd> and <kbd>-</kbd> change the length unless you're typing in a field. <kbd>Alt</kbd> with an underlined letter jumps to that part of the dialog, such as <kbd>Alt</kbd>+<kbd>A</kbd> for **Arc**.

The dialog keeps what you chose until you quit Crate, so the next mix starts from the same settings.

> [!NOTE]
> Crate makes one mix at a time. While one is rendering, the dialog shows how far along it is, and you can start the next once it's done or stopped.

## While it's being made

The dialog closes and the **+ Make a mix** row at the top of the list shows how far along the mix is. With that row selected, the pane beside it names the step Crate is on: choosing tracks, analysing them, planning transitions, rendering, checking, then writing.

When it's done the mix joins the list, marked **new**, and opens if you're still on the **+ Make a mix** row. If it fails, that row says **failed** and the pane gives the reason.

To stop a mix part way, press <kbd>F6</kbd> on the **Mixes** tab, or choose **Stop** beside **Make a mix…**. The step changes to **Stopping** until Crate reaches a point where it can stop, which can take a moment while tracks are rendering. Nothing of the mix is kept, unless it was already written when you pressed **Stop**: then it joins the list as usual. Either way, you can make the next one straight away. Quitting Crate stops a mix that's still being made in the same way.

A mix can come out shorter than you asked when Crate runs out of tracks that follow on well. If nothing at all follows the opener, the mix fails and the reason names that track.

## Pick the opener

Under **Start with**, type words from the artist, the title or the file's path. Crate lists up to eight matches, each with its BPM, key, family and folder.

| Key | What it does |
| --- | --- |
| <kbd>↓</kbd> <kbd>↑</kbd> | Move through the matches |
| <kbd>Enter</kbd> | Take the first match |
| <kbd>Esc</kbd> | Clear the search |

If the track you pick belongs to a family you can mix, **Family** changes to match. To let the arc choose the opener again, press the **✕** beside the track you picked.

The opener has to be a track Crate can beatmatch. If its tempo isn't steady, it's shorter than 64 bars, its file has gone or it couldn't be analysed, the mix fails with a reason that begins `Can't start with`.

## Another take

Don't like the tracklist? Change the **Seed** from 0 to 1 and make it again. Another seed gives another mix from the same settings.

**Quick preview** uses a faster, lower-quality time-stretch. It's a good way to judge a tracklist before you make the one you'll keep.

## More options

| Option | What it does | To begin with |
| --- | --- | --- |
| **Quick preview** | Uses a faster, lower-quality time-stretch | Off |
| **Plan only** | Chooses the tracks and plans every transition, then stops before rendering. The mix joins the list marked `[plan only]`, with its timeline and tracklist but no audio. It takes a fraction of the time | Off |
| **Take a vocal out where two vocals would clash** | Where two vocals would overlap in a transition, takes one of them out. Off, both play, and the first mix needs no vocal model | On |
| **Save the tracklist as a run on the Runs tab** | Once the mix is made, its tracks are saved as a run under the mix's name, ready to play, change or take to the decks. It shows on the **Runs** tab straight away | Off |
| **Loudness** | How loud the mix is mastered, in LUFS, from −24 to −6. −14 suits listening at home and streaming; a louder figure, such as −9, sits closer to club tracks | −14 |

## What you get

Each mix gets its own folder in `~/.crate/mixes`, named for the date, the time and the mix. The audio is a 320 kbps MP3 mastered to the **Loudness** you chose, −14 LUFS unless you changed it. A mix made with **Plan only** has no `mix.mp3` or `mix.cue`.

```text
~/.crate/mixes/20261219-1402-house-journey/
├── mix.mp3         the mix, with a chapter for each track
├── mix.cue         cue sheet
├── tracklist.txt   times, keys, tempos and each handover
└── mix.json        the plan and the checks, as data
```

[Reading a mix](reading-a-mix.md) explains the timeline, the verdict on each transition and the keys for an open mix.

## Other ways to make one

- To mix tracks you chose yourself, in your order, save them as a run and press <kbd>F5</kbd> on the **Runs** tab. The same dialog opens, with only the arc and the options below it to choose. See [Runs](../playing/runs.md).
- [crate mix](../commands/mix.md) does everything the dialog does, and can also take a length outside 20 to 120 minutes or a loudness outside −24 to −6 LUFS.

## See also

- [Energy arcs](energy-arcs.md)
- [Reading a mix](reading-a-mix.md)
- [How mixing works](how-mixing-works.md)
- [crate mix](../commands/mix.md)
