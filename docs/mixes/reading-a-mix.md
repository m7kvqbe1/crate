---
title: Reading a mix
summary: Open a mix on the Mixes tab to play it, see each transition and check how it came out.
---

## The list

Your mixes, newest first. Each row's mark shows how it checked out:

| Mark | Meaning |
| --- | --- |
| `√` green | Good |
| `~` yellow | Fair |
| `!` red | Poor |
| `p` | Plan only, no audio |
| `·` | Audio, but no checks recorded |

<kbd>/</kbd> filters by name.

![The Mixes tab with a finished mix open: the list of mixes on the left, and on the right the mix's heading, buttons, timeline and tracklist with a handover line under each track](../img/mixes-tab.png "A finished mix open on the Mixes tab")

## The heading

The mix's name and [verdict](#verdicts), then its details, loudness and peak.

| Button | Key |
| --- | --- |
| **► Play** / **║ Pause** | <kbd>Space</kbd> |
| **MP3** | <kbd>3</kbd> |
| **Cue sheet** | <kbd>S</kbd> |
| **Tracklist** | <kbd>T</kbd> |
| **Save as run** ([more](../playing/runs.md#save-a-mix-as-a-run)) | <kbd>R</kbd> |
| **Show in Finder** | <kbd>F</kbd> |
| **Delete** | <kbd>D</kbd> or <kbd>F8</kbd> |

## The timeline

Each block is a track. Shaded blocks (`▒`) are overlaps. A **▼** marks each transition, coloured by its verdict. Hover over either for details, and click or drag to play from there.

## The tracklist

- **BPM** `124.0→126.0` means the track plays at 126.
- **Key** `8A→3A` means it's shifted a semitone into 3A.
- **Energy** is its energy within the family. See [Energy arcs](energy-arcs.md).
- The `↳` line under each track describes the handover: when it starts, the transition, bars of overlap, the verdict and the notes. Click it to hear the transition.

### Phase and why

<kbd>W</kbd> switches the last column between **Phase** (see [Energy arcs](energy-arcs.md#phases)) and **Why**, a line such as `+1 key, sound 0.87, lifts`.

| Part | Meaning |
| --- | --- |
| `same key`, `+1 key`, `−1 key`, `relative key`, `+2 key lift` | The key move from the track before |
| `energy boost +1 semitone` | A deliberate step up a semitone |
| `key unknown` | One of the two has no key |
| `key clash` | The keys don't mix. Only in a mix from a run |
| `sound 0.87` | How alike it sounds to the tracks before. 1 is closest |
| `lifts`, `drops`, `holds` | The energy change from the track before |
| `long key run` | Seventh or later track in a row in one key |
| `tempo jump +7.2%` | More than 6% from the track before |
| `artist repeat` | An artist from the previous five tracks |

The last three mean Crate relaxed a rule, or the mix came from a run.

## Verdicts

A transition is **good** if every measure is within the good limit, **fair** if within the fair limit, and **poor** otherwise.

| Measure | Good, up to | Fair, up to |
| --- | --- | --- |
| Gap between the kicks | 5 ms | 12 ms |
| Kick drift across the overlap | 5 ms | 10 ms |
| Beats with both basslines | 2 | 6 |
| Level rise or dip | 1.5 LU | 3 LU |
| Beat wander | 15 ms | 25 ms |
| Bars missing bass in the 16 after the swap | 2 | 6 |
| Key fit lost by playing together | 0.05 | 0.10 |

A mix takes its worst transition's verdict, and is poor if its peak exceeds −0.5 dBTP. Listen to poor transitions first, and try another **Seed** to change them.

## Notes on a transition

**A** is the outgoing track, **B** the incoming one, and the **swap** is when the bass passes from A to B.

### From the check

These appear when a measure misses the good limit. Most read plainly, such as `kicks 8.2 ms apart` or `two basslines for 8 beats`.

| Note | Meaning |
| --- | --- |
| `level rises …` / `level dips …` | Together louder or quieter than either alone |
| `incoming track … louder` / `quieter` | The level steps with no overlap |
| `beat wanders 18 ms RMS` | The beat isn't steady through the transition |
| `keys clash while both play (fit drops 0.08)` | The notes grate |
| `no overlap` | An echo out or a cut. Doesn't lower the verdict |

### From the plan

Up to three reasons, strongest first. Most read plainly, such as `B's bass drops on the swap` or `A's outro starts after the swap`.

| Note | Meaning |
| --- | --- |
| `A carries the bass for 72 of 80 bars` | Bars A played with bass, out of those planned |
| `B's bass is still building after the swap` | B's bassline is thinner than A's |
| `B is already full under A` | B is in full flow while A still leads |
| `vocals handed over at the swap` | Crate kept A's vocal until the swap and B's after it |
| `downbeat unclear` | Crate isn't sure where a bar starts |
| `unsteady beat grid`, `tempos 3.2% apart` | Why the tracks couldn't blend |
| `filter smooths the key or style change` | Filter handover for different families or weak keys |
| `no clean blend fits` | An echo out or cut because no blend worked |
| `two drops in a row` and similar | How this follows the transition before. Bass swaps and long blends are the norm |

[How mixing works](how-mixing-works.md#transitions) describes each transition.

## Plan-only mixes

Made with **Plan only** or `crate mix --plan-only`. You can read the tracklist and planned handovers, but there's no audio, no verdicts, and the ▼ marks are grey. The folder holds only `tracklist.txt` and `mix.json`.

## Deleting a mix

Press <kbd>D</kbd> or <kbd>F8</kbd>, or choose **Delete**. Crate asks, then moves the mix's folder to the Bin, where you can restore it until you empty it.

## Keys

| Key | What it does |
| --- | --- |
| <kbd>F5</kbd> or <kbd>M</kbd> | Make a mix |
| <kbd>Tab</kbd>, <kbd>←</kbd> <kbd>→</kbd> | Switch between the list and the tracklist |
| <kbd>Enter</kbd> in the tracklist | Play from the highlighted track |
| <kbd>N</kbd> <kbd>P</kbd> | Next or previous track |
| <kbd>W</kbd> | Switch **Phase** and **Why** |
| <kbd>/</kbd> | Filter the list |

The buttons' keys are [above](#the-heading).

## See also

- [Make a mix](make-a-mix.md)
- [How mixing works](how-mixing-works.md)
- [crate mixes](../commands/mixes.md)
- [Every key](../reference/keys.md)
