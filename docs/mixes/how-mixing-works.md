---
title: How mixing works
summary: What Crate does between Make the mix and the finished MP3, for when you wonder why a mix went the way it did.
---

## In short

1. Gather the family's tracks that are fit to mix.
2. Build a tracklist that follows the arc through matching keys and close tempos.
3. Find each track's beats, bars and sections.
4. Set each track's tempo, and shift a key where it helps.
5. Plan each transition.
6. Render, level and write the MP3.
7. Listen back to each transition and note anything worth a listen.

## Which tracks are in the running

Tracks in the family that have a tempo, are 4 to 15 minutes long and sound danceable to the [analysis](../library/listening.md). A picked opener always gets in.

After analysis, a track must also be steady and at least 64 bars long. One that fails is replaced, and you'll see a step such as `Replacing 2 of 18 tracks (1 unsteady, 1 too short)`.

## Choosing and ordering

### The rules

- **Keys go together:** same key, one step round the Camelot wheel, relative key, or two steps up. A track with no key goes anywhere.
- **Tempos within 6%** of the track before. Tempos are read as 70 to 180 BPM, so 65 counts as 130.
- **No tune twice**, counting remixes, dubs and edits.
- **Artists** don't return within five tracks.
- **No more than six tracks** in a row in one key.

At most about once every 25 minutes, Crate may step up a semitone into a more driving track, an energy boost.

If nothing passes, Crate relaxes the rules in turn: the same-key limit, then tempo to 8%, then the artist gap to two. It never relaxes the key rule or repeats a tune. If still nothing fits, the mix ends early.

### The score

Tracks that pass are scored on sound, key, energy and tempo. See [Energy arcs](energy-arcs.md#how-an-arc-steers-the-mix). Crate grows 24 tracklists side by side and keeps the best whole mix, so it doesn't paint itself into a corner.

### How long each track plays

A little over half the track, in eight-bar phrases, between 64 and 160 bars. The [phase](energy-arcs.md#phases) stretches or trims it. The last track is trimmed to hit your length.

## Beats, bars and sections

A model marks every beat and bar, and Crate fits an even grid to them. A track that stays close to its grid is **steady**. Crate also follows the kick every four bars so long blends stay locked.

It then reads each track bar by bar for the **intro** and **outro**, **breakdowns**, **phrases**, **vocals**, **notes** and **loudness**. This happens once per track. See [Preparing ahead](preparing.md).

## Tempo

- No track plays more than 6% off its own tempo. Crate prefers small changes, and speeding up to slowing down.
- Between neighbours the tempo moves by at most 2% and 1.75 BPM where it can.
- In a blend the tempo glides a beat at a time, so a mix can climb several BPM in small steps.

Time-stretching keeps the pitch. The **BPM** column shows `124.0→126.0` for a track played off its own tempo.

## Key

After ordering, Crate may move a track up or down one semitone if it clearly helps its neighbours. The **Key** column shows `8A→3A` for a moved track.

## Transitions

Crate scores every way of getting from A (outgoing) to B (incoming) and takes the best. Every transition:

- lands on A's phrases or section edges
- follows at least 32 bars of A alone (16 before a drop swap)
- leaves B at least 32 bars
- only overlaps if both tracks are steady and within about 2% tempo, otherwise A stops and B starts
- is thrown out if the notes would grate

| Transition | What you hear | When |
| --- | --- | --- |
| **bass swap** | A 16-bar blend. B comes in without bass, the basses swap after eight bars, then A fades | The everyday choice |
| **long EQ blend** | The same over 32 bars | B has a long bass-free intro. Favoured in House and Techno |
| **drop swap** | B builds under A's breakdown, and B's drop lands as the breakdown ends | A has a breakdown and B an early drop. Favoured in the build and peak |
| **filter handover** | A 16-bar filter blend | The tracks are from different families |
| **drum blend** | A plain crossfade over 16 or 32 bars | A's outro or B's intro has no bass. Favoured in the warm-up |
| **echo out** | A echoes away, B starts a bar later | Favoured in Electro & Breaks, else a last resort |
| **cut** | A stops, B starts on the next bar | Favoured in Electro & Breaks, else the very last resort |

Crate prefers handovers near the end of A's slot, with B's bass arriving on the swap and carrying on, B starting near its top, and no clashing vocals. Bass swaps and long blends are the norm, and repeated unusual transitions cost a little. The seed breaks near-ties.

Each handover line on the **Mixes** tab names the transition and its main reasons. See [Notes on a transition](reading-a-mix.md#notes-on-a-transition).

## Vocals

Where two vocals would clash, a model takes one out for that transition: B's before the swap, A's from it. The model comes with **Download the models**. `crate mix --no-stems` removes nothing and avoids vocal overlaps harder.

## Loudness

1. **Each track** is levelled to the target from where it's in full swing, by up to 12 dB.
2. **Each transition** nudges B by up to 3 dB to match the level across the swap, and turns down pairs that add up too loud.
3. **The whole mix** is brought to **−14 LUFS** with true peaks under **−1 dBTP**, checked again after encoding.

The open mix's heading shows the result. `crate mix --loudness` sets another target.

## The start and the end

The first track plays from the top. The last plays out to its end if that's within 32 bars, else fades over 16.

## The checks afterwards

Crate listens back from eight bars before each transition to eight after, for kicks out of step, clashing basslines, missing bass, level jumps, unsteady beats and key clashes. Anything past its limit becomes a note on that transition. Crate doesn't grade transitions or mixes, because a note can be a breakdown the track was written with. See [What the check listens for](reading-a-mix.md#what-the-check-listens-for).

## Mixing a run

A [run](../playing/runs.md) keeps your tracks and order, minus any it can't beatmatch. Everything from tempo onwards works the same, with an echo out or a cut where neighbours can't blend.

## See also

- [Energy arcs](energy-arcs.md)
- [Reading a mix](reading-a-mix.md)
- [Preparing ahead](preparing.md)
- [What goes next](../playing/what-goes-next.md)
