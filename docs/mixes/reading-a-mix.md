---
title: Reading a mix
summary: The Mixes tab lists every mix you've made. Open one to play it, see where each track comes in, read why it was picked and check how well each transition came out.
---

## The list

The left pane lists your mixes, newest first, under a heading for each month. The newest opens when you first go to the tab.

Each row has the mix's name, the date and time it was made, its length in minutes and a mark for how it checked out:

| Mark | Meaning |
| --- | --- |
| `√` in green | Checked: good |
| `~` in yellow | Checked: fair |
| `!` in red | Checked: poor |
| `p` | Planned only: there's a tracklist but no audio |
| `·` | There's audio, but no checks were recorded |

A newly made mix is marked **new**. The **+ Make a mix** row at the top shows the progress of a mix being made, or **failed** if the last one didn't finish.

Press <kbd>/</kbd> and type to filter the list by words in the names. <kbd>Enter</kbd> goes to the tracklist and <kbd>Esc</kbd> clears the filter. The foot of the pane counts the mixes shown out of all of them.

![The Mixes tab with a finished mix open: the list of mixes on the left, and on the right the mix's heading, buttons, timeline and tracklist with a handover line under each track](../img/mixes-tab.png "A finished mix open on the Mixes tab")

## The heading

The right pane opens with the month, the mix's name and its verdict in square brackets: `[good]`, `[fair]` or `[poor]`, or `[plan only]` for a mix with no audio.

The line under it gives the date, the length, the number of tracks, the family if one was chosen, `from a saved run` if it was made from one, the arc, the loudness in LUFS and the highest peak in dBTP.

Then come the buttons:

| Button | Key | What it does |
| --- | --- | --- |
| **► Play** or **║ Pause** | <kbd>Space</kbd> | Plays or pauses the mix |
| **MP3** | <kbd>3</kbd> | Downloads the mix |
| **Cue sheet** | <kbd>S</kbd> | Downloads the cue sheet, which marks where each track starts |
| **Tracklist** | <kbd>T</kbd> | Downloads the tracklist |
| **Save as run** | <kbd>R</kbd> | Saves the mix's tracklist as a run. See [Save a mix as a run](../playing/runs.md#save-a-mix-as-a-run) |
| **Show in Finder** | <kbd>F</kbd> | Shows the mix's file, or its folder for a plan-only mix, in Finder |
| **Delete** | <kbd>D</kbd> or <kbd>F8</kbd> | Moves the mix to the Bin |

Downloads are named after the mix, such as `House journey.mp3`, and the app shows each one in Finder once it's saved.

## The timeline

The timeline draws the whole mix from left to right.

- The **blocks** are the tracks, in cyan and blue by turns. Solid blocks (`█`) are one track on its own. Shaded blocks (`▒`) are where two tracks overlap.
- A **▼** above the blocks marks each transition, at the point where the incoming track takes over. It's green, yellow or red for a good, fair or poor transition.
- The **ruler** underneath gives the time.

Hover over a block for the track and the times it enters and leaves. Hover over a ▼ for the two tracks, the kind of transition, its verdict, its times and the notes on it.

Click or drag on the timeline to play from there. After you've clicked it, <kbd>←</kbd> and <kbd>→</kbd> move 30 seconds at a time. The block for the current track turns yellow and a white marker shows where you are.

## The tracklist

| Column | What it shows |
| --- | --- |
| **#** | The track's place in the mix |
| (unnamed) | `►` on the highlighted track, `♫` on the track that's playing, `♪` when it's paused. Click it to play from that track |
| **Time** | When the track takes over |
| **Artist**, **Title** | The track's artist and title. A track with no title shows its file's name |
| **BPM** | The track's tempo. `124.0→126.0` means it's played at 126 |
| **Key** | The track's Camelot key. `8A→3A` means it's shifted a semitone and plays in 3A |
| **Energy** | The track's energy within its family, as a meter. See [Energy arcs](energy-arcs.md) |
| **Phase** or **Why** | The part of the arc the track belongs to, or why it was picked |

Under each track but the last, a line starting `↳` describes the handover to the next one: the time the next track starts to come in, the kind of transition and how many bars the two overlap, the verdict and the notes. Click the line to hear the transition.

The line at the foot of the pane repeats **Why** for the highlighted track and adds **Stretch**, how much the track is sped up or slowed down, and **Pitch** if it's shifted.

### Phase and why

Press <kbd>W</kbd>, or click the column's heading, to switch the last column between **Phase** and **Why**.

**Phase** is `warm-up`, `build`, `peak` or `release`. [Energy arcs](energy-arcs.md#phases) says where each one falls.

**Why** is a short line such as `+1 key, sound 0.87, lifts`. The first track says `start`. The parts are:

| Part | Meaning |
| --- | --- |
| `same key`, `+1 key`, `−1 key`, `relative key`, `+2 key lift` | How the key moves from the track before, on the Camelot wheel |
| `energy boost +1 semitone` | A deliberate step up a semitone into a more driving track |
| `key unknown` | One of the two tracks has no key |
| `key clash` | The keys don't mix. You'll only see this in a mix made from a run, where the order is yours |
| `sound 0.87` | How alike the track sounds to the ones before it. 1 is the closest |
| `lifts`, `drops`, `holds` | Whether the energy goes up, down or stays within 0.1 of the track before |
| `long key run` | It's the seventh track in a row in one key, or later |
| `tempo jump +7.2%` | Its tempo is more than 6% from the track before |
| `artist repeat` | One of its artists was in the five tracks before |

The last three appear when Crate had to relax a rule to keep the mix going, or in a mix made from a run.

## Verdicts

After rendering, Crate measures every transition in the finished audio and calls it **good**, **fair** or **poor**. A transition is good only if every measure is within the good limit, fair if every measure is within the fair limit, and poor otherwise.

| What is measured | Good, up to | Fair, up to |
| --- | --- | --- |
| How far apart the two tracks' kicks land | 5 ms | 12 ms |
| How much the kicks drift across the overlap | 5 ms | 10 ms |
| Beats where both basslines play at once | 2 | 6 |
| How much the level rises or dips | 1.5 LU | 3 LU |
| How much the beat wanders from a steady pulse | 15 ms | 25 ms |
| Bars with the bassline missing, in the 16 bars after the swap | 2 | 6 |
| How much worse the two tracks fit a key together than apart | 0.05 | 0.10 |

The mix's verdict is the worst of its transitions. A mix is also poor if its highest peak comes out above −0.5 dBTP.

A verdict is a measurement, not a judgement of taste. A poor transition is the place to listen first. Making the mix again with another seed can change how that handover is done.

## Notes on a transition

Each handover line can carry two kinds of note: what the check measured, then why Crate planned it that way. In the notes, **A** is the outgoing track and **B** is the incoming one. The **swap** is the moment the bass passes from A to B.

### From the check

A note appears whenever a measure is outside the good limit.

| Note | Meaning |
| --- | --- |
| `kicks 8.2 ms apart` | The two kick drums don't land together |
| `kicks drift 6.0 ms across the overlap` | The kicks start together and slide apart, or the other way round |
| `two basslines for 8 beats` | Both basslines are playing at once |
| `level rises 2.1 LU in the overlap`, `level dips 2.1 LU in the overlap` | The two tracks together are louder, or quieter, than either alone |
| `incoming track 2.1 LU louder`, `incoming track 2.1 LU quieter` | For a transition with no overlap: the level steps up or down |
| `beat wanders 18 ms RMS` | The beat in the finished audio isn't steady through the transition |
| `bassline drops out for 4 bars after the swap` | There's a hole in the bass after the handover |
| `keys clash while both play (fit drops 0.08)` | The notes of the two tracks grate against each other |
| `no overlap` | The tracks don't overlap, as in an echo out or a cut. This doesn't lower the verdict |

### From the plan

Up to three reasons, strongest first.

| Note | Meaning |
| --- | --- |
| `A carries the bass for 72 of 80 bars` | How long A played with the bass, against the length planned for it |
| `A's outro starts after the swap` | The handover is done before A thins out |
| `A stops where its outro starts` | A is cut or echoed out at the start of its outro |
| `A thins out before the swap` | A loses its bass before B's arrives |
| `B's bass drops on the swap` | B's bass comes in exactly at the handover |
| `B's bass enters next to the swap` | B's bass comes in within a bar of the handover |
| `B has no bass after the swap` | B has bars without bass in the 16 bars after the handover |
| `B's bass is still building after the swap` | B's bassline is thinner than the one it replaces |
| `B is already full under A` | B is playing its full arrangement while A still leads |
| `B joins late, at bar 48` | B comes in well into its own length, not near its start |
| `vocals handed over at the swap` | Both tracks have vocals in the overlap, so Crate keeps A's until the swap and B's after it |
| `vocals overlap` | Both tracks have vocals in the overlap and vocals were left alone |
| `keys clash` | The keys don't sit well together |
| `downbeat unclear` | Crate isn't sure where the bar starts in one of the tracks |
| `unsteady beat grid`, `tempos 3.2% apart` | Why the tracks couldn't be blended, so one stops and the other starts |
| `long blend suits house and techno`, `long blend outside house and techno` | A long EQ blend, in or out of its usual place |
| `drops swapped at peak time` | A drop swap, chosen because the mix is at its peak |
| `filter smooths the key or style change` | A filter handover, chosen because the two tracks are from different families, or their keys are a weak match |
| `drums only for the warm-up` | A drum blend in the warm-up |
| `echo out suits breaks`, `cut suits breaks` | An echo out or a cut in Electro & Breaks |
| `no clean blend fits` | An echo out or a cut because no blend could be made to work |
| `two relaxed transitions in a row`, `two drops in a row`, `a drop straight after a rolling blend`, `a drop straight after a relaxed transition`, `eases off after a rolling blend`, `eases off after a drop` | How this transition follows the one before. A rolling blend is a bass swap or a long EQ blend, and a relaxed transition is a filter handover or a drum blend. Crate treats rolling blends as the norm, so the others have to earn their place |

[How mixing works](how-mixing-works.md#transitions) describes each kind of transition.

## Plan-only mixes

A plan-only mix is a tracklist with its transitions planned but no audio. You make one with `crate mix --plan-only`. The **Make a mix** dialog always renders.

It opens like any other mix, with `[plan only]` in the heading and `Planned only: no audio was rendered.` in place of the play and download buttons for audio. You can read the tracklist, the phases, the reasons and the planned handovers, download the tracklist and delete it. There are no verdicts, because there's nothing to measure, and the ▼ marks are grey.

Its folder holds `tracklist.txt` and `mix.json` only.

## Deleting a mix

Press <kbd>D</kbd> or <kbd>F8</kbd>, or choose **Delete**. Crate asks first, then moves the mix's whole folder to the Bin. You can put it back from the Bin until you empty it.

If the mix was playing, it stops.

## Keys

| Key | What it does |
| --- | --- |
| <kbd>F5</kbd> or <kbd>M</kbd> | Make a mix |
| <kbd>Tab</kbd> | Switch between the list and the tracklist |
| <kbd>↑</kbd> <kbd>↓</kbd> | Move through the mixes, or through the tracks |
| <kbd>PageUp</kbd> <kbd>PageDown</kbd> <kbd>Home</kbd> <kbd>End</kbd> | Move further |
| <kbd>→</kbd> or <kbd>Enter</kbd> in the list | Go to the tracklist |
| <kbd>←</kbd> in the tracklist | Go back to the list |
| <kbd>Enter</kbd> in the tracklist | Play from the highlighted track |
| <kbd>Space</kbd> | Play or pause |
| <kbd>N</kbd> <kbd>P</kbd> | Jump to the next or the previous track in the mix |
| <kbd>W</kbd> | Switch between **Phase** and **Why** |
| <kbd>/</kbd> | Filter the list |
| <kbd>3</kbd> <kbd>S</kbd> <kbd>T</kbd> | Download the MP3, the cue sheet or the tracklist |
| <kbd>R</kbd> | Save the tracklist as a run |
| <kbd>F</kbd> | Show in Finder |
| <kbd>D</kbd> or <kbd>F8</kbd> | Move the mix to the Bin |

<kbd>P</kbd> goes back to the start of the current track first if you're more than three seconds into it. Double-clicking a track plays from it too.

## See also

- [Make a mix](make-a-mix.md)
- [How mixing works](how-mixing-works.md)
- [crate mixes](../commands/mixes.md)
- [Every key](../reference/keys.md)
