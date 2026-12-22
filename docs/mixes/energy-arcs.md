---
title: Energy arcs
summary: An arc is the shape the energy takes across a mix. It sets how driving each track is, how fast, and how long it plays.
---

## The six arcs

Energy runs from 0 (most relaxed) to 1 (most driving). Each picture runs from the start of the mix to the end.

| Arc | Shape | Energy it aims for |
| --- | --- | --- |
| **Journey** | ![Journey](../img/arcs/journey.svg) | Starts at 0.30, then 0.45 at 20%, 0.80 at 70%, 0.95 at 88%, then down to 0.65 |
| **Rise** | ![Rise](../img/arcs/rise.svg) | A straight climb from 0.20 to 0.90 |
| **Peak** | ![Peak](../img/arcs/peak.svg) | Starts at 0.70, 0.90 by 30%, then 0.95 |
| **Warm-up** | ![Warm-up](../img/arcs/warm-up.svg) | A gentle climb from 0.15 to 0.50 |
| **Closing** | ![Closing](../img/arcs/closing.svg) | Down from 0.75 to 0.40 |
| **Flat** | ![Flat](../img/arcs/flat.svg) | Holds 0.50, or the opener's energy if you pick one |

Arcs stretch to fit any length. Choose one under **Arc** (**Journey** to start), or with `--arc journey`, `rise`, `peak`, `warm-up`, `closing` or `flat`.

## What energy means here

Crate ranks the family's tracks against each other: more party, aggressive, busy, loud and fast ranks higher. So 0.9 in Funk & Soul isn't 0.9 in Techno. Hover over the **Energy** meter on the **Mixes** tab for the figure.

## How an arc steers the mix

At each step Crate scores every track that could follow:

| What | Share |
| --- | --- |
| Sounds like the track playing and the mix so far | 45% |
| Key follows well | 20% |
| Energy near the arc | 20% |
| Tempo near the arc's target | 15% |

The arc pulls without overruling sound, and the seed breaks near-ties. A track 0.5 or more off the arc's energy, or about 6% off its tempo, scores nothing for that part. The tempo target runs from the family's slower end at 0 to its faster end at 1.

The arc never breaks the key, tempo and no-repeats rules in [How mixing works](how-mixing-works.md).

## The opener

With no opener picked, the seed chooses one of the eight tracks closest to the arc's start. A picked opener starts the mix whatever its energy. **Flat** then holds that energy throughout.

## Phases

Each track belongs to the phase it starts in, shown in the **Phase** column.

| Arc | Phases, by how far through |
| --- | --- |
| Journey | warm-up to 20%, build to 70%, peak to 88%, then release |
| Rise | warm-up to 25%, build to 85%, then peak |
| Peak | build to 30%, then peak |
| Warm-up | warm-up throughout |
| Closing | release throughout |
| Flat | build throughout |

- **Warm-up:** tracks play a quarter longer, with drums-only blends preferred.
- **Build:** handovers lean towards swapping on a drop.
- **Peak:** tracks play a fifth shorter, and lean harder towards drop swaps.

## Mixes from a run

A [run](../playing/runs.md) keeps its own tracks and order. The arc only sets each track's phase. It starts as Journey.

## See also

- [Make a mix](make-a-mix.md)
- [Reading a mix](reading-a-mix.md)
- [How mixing works](how-mixing-works.md)
- [Tempo and roles](../crates/tempo-and-roles.md)
