---
title: Glossary
summary: The words Crate uses, and what it means by each.
---

## Your library

| Term | Meaning |
| --- | --- |
| Library | Everything Crate knows about your music: the tracks it has scanned, what it found out about each, and the crates, playlists, runs and mixes made from them |
| Library folder | The folder Crate keeps the library in, `~/.crate`. Your music isn't in it. See [Where things live](files.md) |
| Music folder | A folder you've told Crate to scan for music. You can have up to 20 |
| Update | Bringing the library up to date with your music folders, in up to five steps: Scan, Discogs (when the lookup is on), Analyse, Cluster and Export. Each step only does what's new |
| Scan | The step that finds new, changed and removed music files |
| Release | The record a track comes from, such as an album, EP or single. Crate looks each release up on Discogs once |
| Discogs | The music database Crate asks for each release's styles. It's the only service Crate tells anything about your library, and it needs a token of your own |
| Token | A personal key from your Discogs account that lets Crate look releases up |
| Analyse | The step in which Crate listens to each track and measures its tempo, key, energy and sound |
| Models | The files Crate analyses music with. They download once and stay on your Mac |
| Style | A kind of music, such as Deep House or Dub Techno, named as Discogs names them. A track's styles come from two places: its release on Discogs, or its genre tag when Discogs has none, and what the analysis heard in the audio |
| Engine | The part of Crate that does the work behind the interface. The `crate` command is the same engine |

## Crates and playlists

| Term | Meaning |
| --- | --- |
| Crate | A group of tracks that sound alike. Crate makes them, names each from its leading styles and tempo range, and leaves them for you to edit |
| Cluster | The step that sorts tracks into crates and rebuilds the Tempo and Roles playlists. It keeps your crate edits |
| Folder | The heading a crate is filed under, taken from its leading style or genre. You can change it with **Edit** |
| Unfiled | The folder a crate of your own goes in when you don't name one |
| Unsorted | The crate for tracks that didn't sit well with any group. Dissolving a crate sends its tracks here |
| new | The label on a crate that has appeared since the last update |
| Mark | To pick out tracks, with <kbd>X</kbd> or a click on the number, so that the next move, new crate or removal acts on all of them |
| Merge | To move every track of one crate into another |
| Dissolve | To break a crate up. Its tracks move to Unsorted |
| Tempo playlist | A playlist of every track in one band of tempo, in Camelot key order, ready to mix from. A band with a lot of tracks is split into low, mid and high energy |
| Family | One of eight broad kinds of dance music: House, Techno, Electro & Breaks, Drum & Bass, Trance, Hard Dance, Funk & Soul and Hip-Hop & R&B. A track belongs to the family of the style heard most strongly in it, and some tracks belong to none |
| Role | The part of a night a track suits. Each family with at least 40 tracks gets three role playlists: Warm-up, Peak time and Closing |
| Warm-up | The role for the most relaxed quarter of a family's tracks that are still danceable |
| Peak time | The role for the most driving fifth of a family's tracks |
| Closing | The role for the most emotional of the tracks between warm-up and peak time |

## Tracks

| Term | Meaning |
| --- | --- |
| BPM | Beats per minute: a track's tempo |
| Camelot key | A track's musical key written as a number from 1 to 12 and a letter, A for minor and B for major, such as 8A. Keys with the same letter and neighbouring numbers, or with the same number, mix well |
| Energy | How hard a track hits compared with the rest of your library, from its loudness, how danceable it is and how busy it is. Shown as a meter |
| Beat grid | Where a track's beats and bars fall: its tempo and the position of its first bar. A deck needs one to show the BPM straight away and to sync and quantise |
| Steady | A track has a steady beat when its beats stay on an even grid from start to finish. Only steady tracks get a beat grid on a stick or in rekordbox, and Crate only beatmatches steady tracks in a mix |

## Listening

| Term | Meaning |
| --- | --- |
| Deck | The player along the bottom of the screen. "The decks" are your CDJs or XDJs |
| Audition | To start playing a list from its first track. With auto-advance on, Crate carries on down the list, a clip at a time |
| Clip | The part of a track that plays when you audition it, starting about a third of the way in. You set its length in Setup |
| Auto-advance | Starting the next track in the list when the one playing ends |
| Shuffle | Playing the rest of the list in a random order |

## What goes next and runs

| Term | Meaning |
| --- | --- |
| What goes next | The panel that lists tracks that would mix well after the highlighted one: within 6% of its tempo and in a compatible key, ranked mostly by how alike they sound |
| Score | How well a suggestion would mix in after the current track, out of 1. It is mostly how alike they sound, then the key move, the tempo shift and the change in energy |
| Alike | How alike a suggestion and the current track sound, as a percentage |
| Key move | How the key changes from the current track to the suggestion: `same key`, `+1 key`, `−1 key`, `relative key`, `+2 key lift` or `key unknown` |
| Relative key | The key with the same Camelot number and the other letter, such as 8A and 8B |
| Tempo | In What goes next, how far the suggestion has to be sped up or slowed down to match, as a percentage. `half-time` or `double-time` means it matches at half or twice its speed |
| Energy (suggestions) | Whether the suggestion `lifts`, `holds` or `drops` the energy |
| Run | A chain of tracks that mix one into the next, in the order you'll play them. You build one in What goes next and save it to the Runs tab |

## Mixes

| Term | Meaning |
| --- | --- |
| Mix | One MP3 that Crate makes from a family or a run, with the tracks beatmatched and blended, plus a cue sheet and a tracklist |
| Arc | The shape the energy takes across a mix. There are six: Journey, Rise, Peak, Warm-up, Closing and Flat |
| Phase | The part of the arc a track was picked for: warm-up, build, peak or release |
| Why | The reason Crate gives for picking a track |
| Opener | The first track of a mix. You can choose it under **Start with**, or leave it to the arc |
| Seed | A number that varies the choice of tracks. Another seed gives another mix from the same settings |
| Quick preview | A mix made with a faster, lower-quality time-stretch, for judging a tracklist |
| Time-stretch | Changing a track's tempo without changing its pitch, so two tracks can play in time |
| Stretch | How much a track was sped up or slowed down in a mix, as a percentage |
| Pitch | How far a track's key was moved in a mix, in semitones |
| Stems | The separate parts of a track, such as its vocal. Crate finds the vocal so that it can take one out where two would clash |
| Transition | The stretch of a mix where one track gives way to the next. The tracklist calls it a handover |
| Verdict | Crate's own check of a transition after the mix is made: good, fair or poor. A mix takes the verdict of its worst transition, and is poor whatever they say if the finished file peaks above −0.5 dBTP |
| Plan only | A mix with a tracklist but no audio, made with `crate mix --plan-only` |
| Cue sheet | A file that marks where each track starts in the mix |
| LUFS | A measure of how loud a mix is overall. Crate aims for −14 |
| dBTP | Decibels true peak: how high the loudest instant of a mix reaches, with 0 as full scale |

## Kinds of transition

| Name | What happens |
| --- | --- |
| Bass swap | The two tracks play together. The new track comes in without its bass, then the basslines swap: the old one's cuts out as the new one's comes in |
| Long EQ blend | A bass swap over a longer overlap, with the old track thinned out gradually. Crate prefers it for House and Techno |
| Drop swap | A swap that lands on the new track's drop, timed against a breakdown in the old track. The old track's bass goes first, a filter sweeps the rest away, and the new bass arrives on the swap |
| Filter handover | Both tracks pass through filters: the new one opens up as the old one is filtered away. Crate uses it to smooth a change of key or style |
| Drum blend | A plain crossfade where only drums overlap: the old track's bassless outro over the new track's kick-only intro |
| Echo out | The old track stops and echoes away over a bar, then the new track starts. The two don't overlap |
| Cut | The old track stops and the new one starts, with no overlap |

## Sticks and decks

| Term | Meaning |
| --- | --- |
| Stick | A USB stick that Crate writes your crates, playlists and music to, for Pioneer CDJ and XDJ players |
| rekordbox | Pioneer DJ's library software. Crate can hand it your crates as an XML file, and writes sticks without it |
| rekordbox XML | The file, `rekordbox.xml`, that rekordbox imports your crates and playlists from |
| Device Library | The library format on a stick that the CDJ-3000, XDJ-XZ, XDJ-RX3 and older players read. It's what Crate writes |
| OneLibrary | The newer library format that the CDJ-3000X, CDJ-1500X, XDJ-AZ, XDJ-AN, OPUS-QUAD and OMNIS-DUO need. rekordbox 7.3 or later adds it when you connect a stick Crate has written |
| baken | The program Crate hands the writing of a stick to. The Mac app comes with it |
| Check | A trial run of a write. It shows what would be copied, converted and removed, and changes nothing |
| Lossless | The **Sound** choice that puts FLAC and ALAC tracks on the stick as AIFF |
| Smaller | The **Sound** choice that puts them on as 320 kbps MP3, in about a third of the space |
| Waveform | The picture of a track that a player shows as it plays. Crate writes one for every track on a stick |
| Backup | A copy Crate keeps on your Mac. It backs up your crate edits and runs each time they're saved, and a stick's library before replacing it |
| Staging folder | An ordinary folder that `crate usb --stage` writes a stick's contents into, in place of a stick |

## See also

- [Keys and mouse](keys.md)
- [How crates are made](../crates/how-crates-are-made.md)
- [Tempo and roles](../crates/tempo-and-roles.md)
- [What goes next](../playing/what-goes-next.md)
- [How mixing works](../mixes/how-mixing-works.md)
- [Players](../decks/players.md)
