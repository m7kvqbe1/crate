---
title: Tempo and Roles
summary: Besides your crates, Crate makes two sets of playlists for playing out. The Tempo tab holds every track by tempo band, in key order. The Roles tab holds warm-up, peak time and closing playlists for each dance family.
---

## What the two tabs have in common

Crate builds both sets in the **Cluster** step of a [library update](../library/updating.md), from what it measured when it [listened to your tracks](../library/listening.md). Each update that includes Cluster builds them again from scratch.

You can't edit them. The function keys for editing crates aren't there, and tracks can't be marked. Everything else works as it does in the **Crates** tab: [moving around, filtering, ordering and listening](browsing.md), and <kbd>F3</kbd> for [what goes next](../playing/what-goes-next.md).

To change what's in them, change your library and update it. To keep a hand-picked list in an order of your own, build a [run](../playing/runs.md).

## The Tempo tab

Open it with <kbd>Alt</kbd>+<kbd>T</kbd>. It lists playlists under **By tempo**, each named for its tempo band, such as `120–123 BPM`. Every track Crate has sorted is in one of them, so this is the place to find everything you own at a given speed.

![The Tempo tab, with the list of tempo bands on the left and the tracks of one band on the right, in Camelot key order](../img/tempo-tab.png "A tempo band open on the Tempo tab")

### The bands

- Bands are 4 BPM wide and start at 80: `80–83 BPM`, `84–87 BPM` and so on up to `156–159 BPM`.
- Everything slower goes in `Under 80 BPM`, and everything from 160 up goes in `160+ BPM`.
- A band with fewer than 30 tracks is joined to the next band up. If the fastest band you have is that small, it's joined to the next band down. The name covers them all, such as `116–123 BPM`, `Under 84 BPM` or `152+ BPM`. Bands with an empty band between them aren't joined.
- A band with more than 150 tracks is split by energy into up to three playlists, such as `124–127 BPM · low energy`, `124–127 BPM · mid energy` and `124–127 BPM · high energy`. Low, mid and high are the bottom, middle and top thirds of the energy scale.

A track goes by the tempo Crate measured. Crate doesn't halve or double it to fit a band, so a 174 BPM track is in `160+ BPM`.

### The order

Inside a playlist, tracks run in Camelot key order: `1A`, `1B`, `2A`, `2B` and on to `12B`. Tracks in the same key run from the lowest energy to the highest. Tracks with no key come last.

That keeps the tracks in one key together, with the keys either side of it on the wheel close by.

### Tempo playlists on your decks

In rekordbox and on a USB stick, these playlists are in **Crate › Mix**. See [rekordbox](../decks/rekordbox.md) and [On the deck](../decks/on-the-deck.md).

## The Roles tab

Open it with <kbd>Alt</kbd>+<kbd>R</kbd>. For each dance family you have enough of, it lists up to three playlists:

| Playlist | What's in it |
| --- | --- |
| **Warm-up** | The deeper, more relaxed end of the family: still danceable, with room to build |
| **Peak time** | The most driving, party-ready tracks |
| **Closing** | Emotional or uplifting tracks that still hold the floor |

Tracks in each run from the slowest to the fastest.

### How a track gets a role

Crate ranks the tracks of a family against each other, so a role means "for this family, in your library".

- **Drive** ranks each track on how party-like and how aggressive it sounds, how far from relaxed, how busy and how loud it is, and its tempo.
- **Peak time** is the most driving fifth of the family.
- **Warm-up** is the least driving quarter, leaving out any track that isn't danceable enough.
- **Closing** comes from the tracks in between: the most emotional of them, about a third.

The rest of the family has no role, and no track has two. A role with no tracks isn't listed. Because the ranking is within the family, adding music can change which role a track has.

### The families

A track's family comes from the style Crate hears most strongly in it. You can see it beside **Family**, in the line under the tracks of any list.

| Family | Styles that belong to it |
| --- | --- |
| **House** | House, Deep House, Tech House, Progressive House, Acid House, Disco, Nu-Disco, Tribal House, Ghetto House, Euro House, Garage House, Italo House, Hip-House, Beatdown, Italo-Disco |
| **Techno** | Techno, Minimal Techno, Minimal, Dub Techno, Deep Techno, Hard Techno, Acid, Bleep, Schranz |
| **Electro & Breaks** | Electro, Breakbeat, Breaks, Progressive Breaks, UK Garage, Speed Garage, Dubstep, Broken Beat, Ghetto, Juke, Bassline, Freestyle, Miami Bass |
| **Drum & Bass** | Drum n Bass, Jungle, Halftime |
| **Trance** | Trance, Progressive Trance, Psy-Trance, Goa Trance, Hard Trance, Tech Trance, Hands Up |
| **Hard Dance** | Hardstyle, Hardcore, Gabber, Happy Hardcore, Speedcore, Hard House, Jumpstyle, Makina, Donk |
| **Funk & Soul** | Funk, Soul, Boogie, P.Funk, Free Funk, Afrobeat, Rhythm & Blues, UK Street Soul, Jazz-Funk, Euro-Disco, Hi NRG |
| **Hip-Hop & R&B** | Boom Bap, Bounce, Britcore, Cloud Rap, Conscious, Crunk, Cut-up/DJ, G-Funk, Gangsta, Grime, Hardcore Hip-Hop, Horrorcore, Instrumental, Jazzy Hip-Hop, Pop Rap, Ragga HipHop, RnB/Swing, Screw, Thug Rap, Trap, Turntablism, Bass Music, Hip Hop, Contemporary R&B, Neo Soul, New Jack Swing, Swingbeat |

These are Discogs style names. Where Discogs has a style of the same name under another genre, only the dance one counts: Hardcore filed under Electronic is Hard Dance, and Hardcore filed under Rock is not. A track whose strongest style isn't in the table, such as Experimental or Dub, has no family and so no role.

### The 40-track minimum

A family gets its playlists only when at least **40 tracks** in your library belong to it. Below that the family doesn't appear in the Roles tab, and it isn't offered when you [make a mix](../mixes/make-a-mix.md) either.

If the tab is empty, no family has reached 40 tracks yet, or the library hasn't been updated since the tracks were analysed.

### Roles on your decks

In rekordbox and on a USB stick, each family is a folder in **Crate › Roles**, with its playlists inside: **Crate › Roles › House › Peak time**, for example.

## See also

- [How crates are made](how-crates-are-made.md)
- [Browsing crates](browsing.md)
- [Runs](../playing/runs.md)
- [Make a mix](../mixes/make-a-mix.md)
- [Listening to your tracks](../library/listening.md)
