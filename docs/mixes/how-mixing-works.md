---
title: How mixing works
summary: What Crate does to your music between pressing Make the mix and hearing the result, and why. You don't need any of this to make a mix. It's here for when you wonder why a mix went the way it did.
---

## In short

1. Crate gathers the tracks of one family that are fit to mix.
2. It builds a tracklist that follows the arc, moving through keys that go together at tempos that are close.
3. It finds the beats, bars and sections of each track it picked.
4. It settles the tempo each track plays at, and shifts a key here and there if that helps.
5. It plans each transition: where one track leaves, where the next comes in and how the bass changes hands.
6. It renders the mix, levels it and writes the MP3.
7. It listens back to every transition and gives each a verdict.

## Which tracks are in the running

Crate starts from the family you chose and keeps the tracks that:

- have a tempo
- are between 4 and 15 minutes long
- sound danceable to the [analysis](../library/listening.md)

A track you pick as the opener is always let in, whatever its family or length.

Two more tests come later, once a track has been picked and its beats found. Its tempo has to be steady enough to beatmatch, and it has to be at least 64 bars long. A track that fails is swapped for another and the tracklist is built again from that point. You'll see a step such as `Replacing 2 of 18 tracks (1 unsteady, 1 too short)` go by.

## Choosing and ordering

Crate builds the tracklist from the opener onwards. For each next track it first rules out everything that breaks a rule, then scores what's left.

### The rules

- **Keys that go together.** The next track is in the same key, one step either way round the Camelot wheel, the relative major or minor, or two steps up for a lift. A track with no key can go anywhere.
- **Tempos within reach.** The next track's tempo is within 6% of the one before. Tempos are read as between 70 and 180 BPM, so a track measured at 65 BPM is treated as 130.
- **No repeats.** No tune is played twice. Another version of a tune already played, such as a dub or a remix, counts as the same tune.
- **Artists spaced out.** An artist doesn't come back within five tracks.
- **Keys kept moving.** No more than six tracks in a row share a key.

About once every 25 minutes at most, Crate may also step up a semitone into a more driving track. Crate calls this an energy boost. It's the one key move that leaves the wheel on purpose.

When nothing passes every rule, Crate relaxes them one at a time: first the limit on tracks in one key, then the tempo limit, to 8%, then the gap between an artist's tracks, to two. It never relaxes the key rule or plays a tune twice. If there's still nothing, the mix ends there, shorter than you asked.

### The score

What's left is scored on how close it sounds to the mix so far, how well its key follows, how close its energy is to the arc and how close its tempo is to the tempo the arc asks for. [Energy arcs](energy-arcs.md) has the shares. Sound counts most.

Among key moves, the same key scores best, then a step round the wheel, then the relative key, then the two-step lift. Tracks of five minutes or more get a slight edge.

Crate doesn't take the best next track and move on. It grows 24 tracklists side by side, keeps the strongest at every step and picks the best whole mix at the end. That stops it painting itself into a corner with a track nothing follows.

### How long each track plays

Each track gets a slot of a little over half its length, in whole eight-bar phrases, between 64 and 160 bars. That slot is then made a quarter longer in the warm-up and a fifth shorter at the peak. The last track is trimmed so the mix ends near the length you asked for.

## Beats, bars and sections

Before a track can be mixed, Crate has to know where its beats are. A beat-tracking model listens to the track and marks every beat and the first beat of each bar. Crate fits an even grid to those marks, which gives the track's exact tempo and the position of bar one.

If the marks stay close to an even grid, the track is **steady** and can be beatmatched. A track whose tempo wanders or changes isn't, and it's left out of mixes.

Even a steady track can sit a few thousandths of a second off its grid in places. Crate checks the kick drum against the grid every four bars and follows it where it strays, so the kicks stay locked through a long blend.

Then Crate reads the track bar by bar:

- where the bass comes in at the start and drops away at the end, which marks the **intro** and the **outro**
- where the bass falls away in the middle for four bars or more, which marks a **breakdown**
- where the eight-bar **phrases** fall
- which bars have a **vocal**
- which **notes** sound in each bar
- how **loud** each bar is

All of this is kept, so a track is only analysed once. [Preparing ahead](preparing.md) has more.

## Tempo

Each track plays at one steady tempo, chosen for the whole mix at once.

- A track is never played more than 6% faster or slower than its own tempo.
- Crate prefers the least change it can get away with, and it would sooner speed a track up than slow it down by the same amount.
- From one track to the next, the tempo moves by no more than 2% and no more than 1.75 BPM, unless the two are too far apart for that to be possible.
- The arc pulls gently: where it asks for more energy, tempos lean faster.

During a blend the tempo glides from the outgoing track's to the incoming track's, a beat at a time, and both tracks follow it. Outside the blend each track sits at its own tempo. That's how a mix can climb several BPM across its length in small moves.

Tempo changes are made by time-stretching, which changes the speed without changing the pitch. **Quick preview** uses a faster stretch of lower quality.

The **BPM** column on the **Mixes** tab shows `124.0→126.0` when a track is played at a tempo other than its own.

## Key

The tracklist is already in keys that go together. Once it's settled, Crate looks along the whole run of keys and asks whether moving any track up or down a semitone would make its neighbours fit better. It only does so when the gain is clear, and never by more than one semitone.

A shifted track is sped up or slowed down like a record on a turntable, which moves its pitch, and then stretched back to the tempo it should be at. The **Key** column shows `8A→3A` for a track that has been moved.

## Transitions

For each pair of tracks, Crate lines up every way it could get from one to the other, scores them all and takes the best. A is the outgoing track and B the incoming one.

Some things hold for every transition:

- It's placed on A's eight-bar phrases or on the edges of its sections, not in the middle of one.
- A plays on its own for at least 32 bars first, or 16 before a drop swap.
- B has at least 32 bars left to play after it.
- The two tracks only overlap if both are steady and their tempos are within about 2% of each other. Otherwise A stops and B starts.
- A blend where the notes of the two tracks would grate is thrown out.

| Transition | What you hear | When Crate reaches for it |
| --- | --- | --- |
| **bass swap** | A 16-bar blend. B fades in without its bass. After eight bars the bass is swapped on the beat: A's out, B's in. A's mids and highs ease back and it fades over the last four bars | The everyday transition. It asks nothing special of either track |
| **long EQ blend** | The same idea over 32 bars, with the swap after 16 | When B has a long intro with no bass that runs into solid bass. Favoured in House and Techno, held back elsewhere |
| **drop swap** | B comes in up to 16 bars before its drop, with its bass held back, while A goes into its breakdown. A is filtered up over the last four bars, and B's drop lands where A's breakdown ends. A fades over eight more bars | When A has a breakdown and B has a drop near its start to line it up with. Favoured as the mix builds, and most at the peak |
| **filter handover** | A 16-bar blend done with filters. B comes in thin and fills out, opens fully after eight bars, and A thins away upwards | When the two tracks are from different families, as can happen in a mix from a run or after an opener from another family. Otherwise held back |
| **drum blend** | A plain crossfade over 16 or 32 bars | Only where A's outro has no bass, or B starts with kick and no bassline. Favoured in the warm-up |
| **echo out** | A's last beat echoes away and B starts a bar later, where its bass comes in | Favoured in Electro & Breaks. Elsewhere, a last resort |
| **cut** | A stops and B starts on the next bar, where its bass comes in | Favoured in Electro & Breaks. Elsewhere, the very last resort |

Within those, Crate weighs the details:

- A should hand over about where its slot ends, ideally as its outro begins, and while it still has its bass.
- B's bass should arrive on the swap, and keep going after it. A swap into a stretch of B with no bass, or with a thinner bassline than A's, counts against it.
- B should come in near its start, not halfway through.
- B shouldn't already be in full flow underneath A before the swap.
- Two vocals shouldn't run over each other.
- Bass swaps and long blends are the norm. After the first transition, a drop swap, a filter handover or a drum blend carries a small penalty, and two filter handovers or drum blends in a row carry a larger one.
- An unclear bar line in either track counts against blending them.

The seed adds a small random nudge, so near-ties can fall another way on another seed.

On the **Mixes** tab each handover line names the transition and the main reasons for it. [Reading a mix](reading-a-mix.md#notes-on-a-transition) lists them.

## Vocals

Crate knows which bars of each track have a vocal. When it scores a transition it counts the bars where both tracks would be singing at once.

Where two vocals would clash, Crate takes one out. A separate model splits the vocal from the rest of the track, and Crate removes it on one side of the swap, in that transition only:

- before the swap, B's vocal is held back, so you hear A's
- from the swap, A's vocal is taken out, so you hear B's

Each change is made over the bar before the swap. The model comes with **Download the models**. If it's missing, the first mix that needs it downloads it.

With `crate mix --no-stems` nothing is removed. Crate then avoids overlapping vocals much more strongly when it chooses transitions.

## Loudness

Tracks are mastered at different levels, so Crate evens them out in three stages.

1. **Each track.** Crate measures how loud the track is where it's in full swing, with the bass playing, and turns it up or down to match the target. It moves a track by up to 12 dB.
2. **Each transition.** B is nudged by up to 3 dB so the level in the four bars after the swap matches the four bars before it, and the nudge is let go slowly afterwards. A drop swap is left alone. Where two tracks together come out louder than either alone, the pair is turned down for those bars.
3. **The whole mix.** The finished mix is brought to **−14 LUFS** and passed through a limiter that keeps true peaks under **−1 dBTP**. After the MP3 is written Crate measures its peaks again, because encoding can raise them, and limits harder if they've crept over.

The heading of an open mix shows the loudness and the peak it ended up with. `crate mix --loudness` sets another target.

## The start and the end

The first track plays from its first bar, or from the very start of the file if there's more than half a second of lead-in before that bar.

The last track plays out to its end if that's within 32 bars of where its slot finishes, fading over the last eight bars. Otherwise it fades out over 16 bars, with the bass filtered away over the last eight.

## The checks afterwards

Once the MP3 is written, Crate listens back to each transition, from eight bars before it to eight bars after. It measures whether the kicks landed together and stayed together, whether two basslines played at once, whether the bass dropped out after the swap, whether the level jumped or sagged, whether the beat stayed steady and whether the keys clashed.

Each transition gets a verdict of good, fair or poor, and the mix takes the worst of them. [Reading a mix](reading-a-mix.md#verdicts) has the limits.

## Mixing a run

A mix made from a saved run uses your tracks in your order, so the choosing and ordering above don't apply. A track in the run that can't be beatmatched is dropped. Everything from the tempo onwards is done the same way, and where two neighbours can't be blended Crate uses an echo out or a cut. See [Runs](../playing/runs.md).

## See also

- [Energy arcs](energy-arcs.md)
- [Reading a mix](reading-a-mix.md)
- [Preparing ahead](preparing.md)
- [What goes next](../playing/what-goes-next.md)
