---
title: Tempo and Roles
summary: Two sets of playlists for playing out. Tempo holds every track by tempo band in key order. Roles holds warm-up, peak time and closing playlists per dance family.
---

## What the two tabs have in common

Both are rebuilt from scratch in every **Cluster** step of a [library update](../library/updating.md). You can't edit them, but [browsing](browsing.md) and <kbd>F3</kbd> for [what goes next](../playing/what-goes-next.md) work as usual. <kbd>G</kbd> or <kbd>F4</kbd> [opens the highlighted track's crate](finding-tracks.md#open-a-track-s-crate). For a list of your own, build a [run](../playing/runs.md).

## The Tempo tab

Open it with <kbd>Alt</kbd>+<kbd>T</kbd>. Every sorted track is in one band, such as `120–123 BPM`.

![The Tempo tab, with the list of tempo bands on the left and the tracks of one band on the right, in Camelot key order](../img/tempo-tab.png "A tempo band open on the Tempo tab")

### Where the tempo comes from

A track's tempo comes from its [beat grid](../decks/beat-grids.md), rounded to a whole BPM, so a track at 119.6 BPM is in `120–123 BPM`. A grid rarely takes a track for half or double its speed, as the tempo measured in the **Analyse** step sometimes does. The **BPM** column still shows the measured tempo.

Crate goes by the measured tempo instead when:

- the track has no beat grid yet
- the two differ by more than 2% and only the measured tempo is usual for the track's style, such as 90 BPM rather than 180 for hip-hop

### The bands

- 4 BPM wide, from `80–83 BPM` to `156–159 BPM`, plus `Under 80 BPM` and `160+ BPM`.
- A band under 30 tracks joins the next one up (or down, for the fastest), such as `116–123 BPM`.
- A band over 150 tracks splits by energy into `low energy`, `mid energy` and `high energy`.
- Tempos aren't halved or doubled: a 174 BPM track is in `160+ BPM`.

### The order

Camelot key order, `1A` to `12B`, then lowest energy first within a key. Tracks with no key come last.

### Tempo playlists on your decks

Under **Crate › Tempo** in [rekordbox](../decks/rekordbox.md) and on a [stick](../decks/on-the-deck.md).

## The Roles tab

Open it with <kbd>Alt</kbd>+<kbd>R</kbd>. Each dance family gets up to three playlists, slowest first:

| Playlist | What's in it |
| --- | --- |
| **Warm-up** | Deeper, more relaxed, still danceable |
| **Peak time** | The most driving tracks |
| **Closing** | Emotional or uplifting tracks that hold the floor |

### How a track gets a role

Tracks are ranked on drive (mood, busyness, loudness and tempo) against the rest of their family in your library:

- **Peak time**: the top fifth.
- **Warm-up**: the bottom quarter, if danceable enough.
- **Closing**: the most emotional third of those in between.

Other tracks have no role. Adding music can change a track's role.

### The families

A track's family comes from its strongest heard style. It shows beside **Family** under the tracks.

| Family | Styles |
| --- | --- |
| **House** | House, Deep House, Tech House, Progressive House, Acid House, Disco, Nu-Disco, Tribal House, Ghetto House, Euro House, Garage House, Italo House, Hip-House, Beatdown, Italo-Disco |
| **Techno** | Techno, Minimal Techno, Minimal, Dub Techno, Deep Techno, Hard Techno, Acid, Bleep, Schranz |
| **Electro & Breaks** | Electro, Breakbeat, Breaks, Progressive Breaks, UK Garage, Speed Garage, Dubstep, Broken Beat, Ghetto, Juke, Bassline, Freestyle, Miami Bass |
| **Drum & Bass** | Drum n Bass, Jungle, Halftime |
| **Trance** | Trance, Progressive Trance, Psy-Trance, Goa Trance, Hard Trance, Tech Trance, Hands Up |
| **Hard Dance** | Hardstyle, Hardcore, Gabber, Happy Hardcore, Speedcore, Hard House, Jumpstyle, Makina, Donk |
| **Funk & Soul** | Funk, Soul, Boogie, P.Funk, Free Funk, Afrobeat, Rhythm & Blues, UK Street Soul, Jazz-Funk, Euro-Disco, Hi NRG |
| **Hip-Hop & R&B** | Boom Bap, Bounce, Britcore, Cloud Rap, Conscious, Crunk, Cut-up/DJ, G-Funk, Gangsta, Grime, Hardcore Hip-Hop, Horrorcore, Instrumental, Jazzy Hip-Hop, Pop Rap, Ragga HipHop, RnB/Swing, Screw, Thug Rap, Trap, Turntablism, Bass Music, Hip Hop, Contemporary R&B, Neo Soul, New Jack Swing, Swingbeat |

Only the dance genre's style counts: Electronic Hardcore is Hard Dance, Rock Hardcore isn't. Other styles have no family.

### The 40-track minimum

A family needs **40 tracks** to appear here or in [make a mix](../mixes/make-a-mix.md). An empty tab means none has 40 yet, or the library needs updating.

### Roles on your decks

Under **Crate › Roles › House › Peak time** and so on, in rekordbox and on a stick.

## See also

- [How crates are made](how-crates-are-made.md)
- [Browsing crates](browsing.md)
- [Runs](../playing/runs.md)
- [Make a mix](../mixes/make-a-mix.md)
- [Listening to your tracks](../library/listening.md)
