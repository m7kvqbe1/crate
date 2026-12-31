---
title: Glossary
summary: The words Crate uses, and what each means.
---

## Your library

| Term | Meaning |
| --- | --- |
| Library | Your scanned tracks, what Crate learnt about them, and your crates, playlists, runs and mixes |
| [Library folder](files.md) | Where Crate keeps the library: `~/.crate`. Your music isn't in it |
| [Music folder](../library/music-folders.md) | A folder Crate scans for music. Up to 20 |
| [Update](../library/updating.md) | Bringing the library up to date: Scan, Discogs, Analyse, Cluster and Export, each doing only what's new |
| Scan | The step that finds new, changed and removed music files |
| Release | The record a track comes from, such as an album, EP or single |
| [Discogs](../library/discogs.md) | The music database Crate asks for each release's styles, and the only service it tells about your library. Needs your own token |
| Token | A personal key from your Discogs account |
| [Analyse](../library/listening.md) | The step that measures each track's tempo, key, energy and sound |
| Models | The files Crate analyses music with. They download once |
| Style | A kind of music, such as Deep House, from Discogs, the genre tag or the audio |
| Engine | The part of Crate that does the work. The `crate` command is the same engine |

## Crates and playlists

| Term | Meaning |
| --- | --- |
| [Crate](../crates/how-crates-are-made.md) | A group of tracks that sound alike, named from its styles and tempo |
| Cluster | The step that sorts tracks into crates and rebuilds Tempo and Roles. It keeps your edits |
| Folder | The heading a crate is filed under. Change it with **Edit** |
| Unfiled | The folder for a crate you made without naming one |
| Unsorted | The crate for tracks that fit no group, and for a dissolved crate's tracks |
| [Tools](../crates/how-crates-are-made.md#tools) | The folder of crates for DJ tools: acapellas, loops, intros and skits |
| new | The label on a crate that appeared in the last update |
| [Mark](../crates/editing.md) | To pick out tracks, with <kbd>X</kbd> or a click on the number, so the next action covers them all |
| Merge | To move all of one crate's tracks into another |
| Dissolve | To break a crate up, sending its tracks to Unsorted |
| [Tempo playlist](../crates/tempo-and-roles.md) | Every track in one tempo band, in Camelot key order. Large bands split into low, mid and high energy |
| Family | One of eight kinds of dance music: House, Techno, Electro & Breaks, Drum & Bass, Trance, Hard Dance, Funk & Soul and Hip-Hop & R&B |
| Role | The part of a night a track suits. A family with 40 or more tracks gets Warm-up, Peak time and Closing |
| Warm-up | The most relaxed quarter of a family's danceable tracks |
| Peak time | The most driving fifth of a family's tracks |
| Closing | The most emotional tracks between warm-up and peak time |

## Tracks

| Term | Meaning |
| --- | --- |
| BPM | Beats per minute: a track's tempo |
| Camelot key | A key written as 1 to 12 plus A (minor) or B (major), such as 8A. Same number, or same letter and a neighbouring number, mix well |
| Energy | How hard a track hits next to the rest of your library, shown as a meter |
| [Beat grid](../decks/beat-grids.md) | Where a track's beats and bars fall. Decks need one to show BPM, sync and quantise |
| Steady | A beat that stays on an even grid throughout. Only steady tracks get a grid or a beatmatch |

## Listening

| Term | Meaning |
| --- | --- |
| Deck | The player along the bottom of the screen. "The decks" are your CDJs or XDJs |
| Audition | To play a list from the top, a clip at a time |
| [Clip](settings.md) | The part of a track that plays when you audition, from about a third of the way in |
| Auto-advance | Starting the next track when one ends |
| Shuffle | Playing the rest of the list in random order |

## What goes next and runs

| Term | Meaning |
| --- | --- |
| [What goes next](../playing/what-goes-next.md) | Tracks that would mix well after the highlighted one: within 6% of its tempo, in a compatible key, ranked mostly by sound |
| Score | How well a suggestion would follow, out of 1 |
| Alike | How alike two tracks sound, as a percentage |
| Key move | The key change: `same key`, `+1 key`, `−1 key`, `relative key`, `+2 key lift` or `key unknown` |
| Relative key | The same Camelot number with the other letter, such as 8A and 8B |
| Tempo | How far a suggestion must be sped up or slowed down. `half-time` or `double-time` means it matches at half or twice its speed |
| Energy (suggestions) | Whether a suggestion `lifts`, `holds` or `drops` the energy |
| [Run](../playing/runs.md) | A chain of tracks in playing order, built in What goes next |

## Mixes

| Term | Meaning |
| --- | --- |
| [Mix](../mixes/make-a-mix.md) | One beatmatched MP3 made from a family or a run, with a cue sheet and tracklist |
| [Arc](../mixes/energy-arcs.md) | The shape of the energy across a mix: Journey, Rise, Peak, Warm-up, Closing or Flat |
| Phase | The part of the arc a track was picked for: warm-up, build, peak or release |
| Why | Crate's reason for picking a track |
| Opener | The first track of a mix, set under **Start with** |
| Seed | A number that varies the choice of tracks |
| Quick preview | A faster, lower-quality mix for judging a tracklist |
| Time-stretch | Changing tempo without changing pitch |
| Stretch | How much a track was sped up or slowed down, as a percentage |
| Pitch | How far a track's key was moved, in semitones |
| Stems | A track's separate parts. Crate finds the vocal to take one out where two would clash |
| Transition | Where one track gives way to the next. The tracklist calls it a handover |
| [Note](../mixes/reading-a-mix.md#notes-on-a-transition) | Something Crate's check heard at a transition worth a listen, such as kicks out of step. It isn't a grade |
| Plan only | A tracklist with no audio, from `crate mix --plan-only` |
| Cue sheet | A file marking where each track starts |
| LUFS | Overall loudness. Crate aims for −14 |
| dBTP | The loudest instant, in decibels true peak, with 0 as full scale |

## Kinds of transition

See [How mixing works](../mixes/how-mixing-works.md).

| Name | What happens |
| --- | --- |
| Bass swap | Both tracks play. The new one comes in without bass, then the basslines swap |
| Long EQ blend | A longer bass swap, thinning the old track gradually. Preferred for House and Techno |
| Drop swap | A swap landing on the new track's drop, after the old track's bass goes and a filter sweeps the rest |
| Filter handover | The new track filters in as the old one filters out. Smooths a change of key or style |
| Drum blend | A crossfade where only drums overlap |
| Echo out | The old track echoes away over a bar, then the new one starts |
| Cut | The old track stops and the new one starts |

## Sticks and decks

| Term | Meaning |
| --- | --- |
| [Stick](../decks/writing-a-stick.md) | A USB stick Crate writes your crates, playlists and music to, for Pioneer players |
| [rekordbox](../decks/rekordbox.md) | Pioneer DJ's library software. Crate doesn't need it to write sticks |
| rekordbox XML | `rekordbox.xml`, the file rekordbox imports your crates from |
| [Device Library](../decks/players.md) | The stick format Crate writes, read by the CDJ-3000, XDJ-XZ, XDJ-RX3 and older players |
| OneLibrary | The newer format the CDJ-3000X, CDJ-1500X, XDJ-AZ, XDJ-AN, OPUS-QUAD and OMNIS-DUO need. rekordbox 7.3 or later adds it to a Crate stick |
| baken | The program that writes sticks. It comes with the Mac app |
| Check | A trial write that shows what would change and changes nothing |
| [Lossless](../decks/aiff-or-mp3.md) | The **Sound** choice that puts FLAC and ALAC on the stick as AIFF |
| Smaller | The **Sound** choice that puts them on as 320 kbps MP3, in about a third of the space |
| Waveform | The picture a player shows of a track |
| [Backup](../decks/backups.md) | A copy on your Mac of your crate edits and runs, or a stick's library before a write |
| Staging folder | A folder `crate usb --stage` writes in place of a stick |

## See also

- [Keys and mouse](keys.md)
- [How crates are made](../crates/how-crates-are-made.md)
- [Tempo and roles](../crates/tempo-and-roles.md)
- [What goes next](../playing/what-goes-next.md)
- [How mixing works](../mixes/how-mixing-works.md)
- [Players](../decks/players.md)
