---
title: Energy arcs
summary: An arc is the shape the energy takes across a mix. There are six, and the one you choose decides how driving the tracks are at each point, how fast they are and how long each one plays.
---

## The six arcs

Energy runs from 0, the most relaxed tracks in the family, to 1, the most driving. Each picture shows the energy Crate aims for from the start of the mix, on the left, to the end.

| Arc | Shape | Energy it aims for | In the dialog |
| --- | --- | --- | --- |
| **Journey** | ![Journey](../img/arcs/journey.svg) | Starts at 0.30, reaches 0.45 a fifth of the way in, climbs to 0.80 by 70%, tops out at 0.95 at 88%, then eases to 0.65 | Journey: warm up, build, peak, then release |
| **Rise** | ![Rise](../img/arcs/rise.svg) | A straight climb from 0.20 to 0.90 | Rise: a steady climb |
| **Peak** | ![Peak](../img/arcs/peak.svg) | Starts at 0.70, reaches 0.90 by 30%, then edges up to 0.95 | Peak: high energy from the start |
| **Warm-up** | ![Warm-up](../img/arcs/warm-up.svg) | A gentle climb from 0.15 to 0.50 | Warm-up: relaxed, with room to build |
| **Closing** | ![Closing](../img/arcs/closing.svg) | Comes down from 0.75 to 0.40 | Closing: bring the floor down gently |
| **Flat** | ![Flat](../img/arcs/flat.svg) | Holds 0.50, or the opener's energy if you pick one | Flat: hold the start track's energy |

An arc stretches to fit the length you ask for. Journey peaks 88% of the way through whether the mix is 20 minutes or 120.

In the app the arc is the **Arc** choice in the **Make a mix** dialog, and **Journey** is chosen to begin with. On the command line it is `--arc`, written `journey`, `rise`, `peak`, `warm-up`, `closing` or `flat`.

## What energy means here

Crate gives every track it could mix from the family an energy from 0 to 1 by ranking those tracks against each other. A track ranks higher the more it sounds like a party, the more aggressive and the less relaxed it sounds, the busier and louder it is, and the faster its tempo. A track at 0.5 sits in the middle of the family, and one at 0.95 is among its most driving.

Because it's a ranking, energy compares tracks within one family in your library. A 0.9 in Funk & Soul is not the same as a 0.9 in Techno.

The **Energy** meter beside each track on the **Mixes** tab shows this number. Hover over it for the figure.

## How an arc steers the mix

Crate builds the tracklist one track at a time. At each step it reads the arc at that point in the mix and scores every track that could follow on four things:

| What | Share of the score |
| --- | --- |
| How close it sounds to the track playing and to the mix so far | 45% |
| How well its key follows | 20% |
| How close its energy is to the arc | 20% |
| How close its tempo is to the tempo the arc asks for | 15% |

So the arc pulls the mix towards the right energy without overruling how the tracks sound together. A track whose energy is 0.5 or more away from the arc earns nothing for energy, and it can still be chosen if it's the best fit on everything else. A small random nudge, set by the seed, settles near-ties.

The arc sets a tempo as well as an energy. Crate takes the family's slower and faster ends, the tempos that a fifth of its tracks are below and a fifth are above, and aims between them: the slower end where the arc is at 0, the faster end where it is at 1. A track about 6% or more away from that tempo earns nothing for tempo. The same target nudges the tempo each track is played at.

Some things the arc never bends. Every track has to follow in a key that mixes, at a tempo within reach, with no tune played twice. [How mixing works](how-mixing-works.md) has those rules.

## The opener

If you don't pick an opener, Crate takes the eight tracks closest to the arc's starting energy and tempo and the seed chooses one of them. That's why another **Seed** can open the mix on another track.

If you pick the opener, the mix starts there whatever its energy, and the arc carries on from its own starting level. **Flat** is the exception: it holds the energy of the track you picked for the whole mix.

## Phases

Each arc is split into phases, and every track in a mix belongs to the phase it starts in. The **Phase** column on the **Mixes** tab shows it.

| Arc | Phases, by how far through the mix |
| --- | --- |
| Journey | warm-up to 20%, build to 70%, peak to 88%, then release |
| Rise | warm-up to 25%, build to 85%, then peak |
| Peak | build to 30%, then peak |
| Warm-up | warm-up throughout |
| Closing | release throughout |
| Flat | build throughout |

The phase changes two things:

- **How long a track plays.** Tracks play a quarter longer in the warm-up and a fifth shorter at the peak.
- **How tracks are handed over.** Crate leans towards drums-only blends in the warm-up and towards swapping on a drop in the build, more so at the peak.

## Mixes from a run

A mix made from a saved run keeps the run's order, so the arc doesn't choose its tracks. The arc still sets each track's phase, and with it how long tracks play and which handovers Crate leans towards. Choose it under **Arc** when you make the mix from the **Runs** tab, or give it with `--arc` to `crate mix --run`. Either way it starts as Journey.

## See also

- [Make a mix](make-a-mix.md)
- [Reading a mix](reading-a-mix.md)
- [How mixing works](how-mixing-works.md)
- [Tempo and roles](../crates/tempo-and-roles.md)
