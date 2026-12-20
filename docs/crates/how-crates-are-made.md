---
title: How crates are made
summary: Crate groups the tracks that sound alike and share styles, names each group after its styles and tempo, and keeps the crates you've saved when it sorts your library again.
---

## What a crate is

A crate is a list of tracks that belong together. Every track sits in one crate at a time, and the tracks in a crate run from the slowest to the fastest.

Crate makes the crates in the **Cluster** step of a [library update](../library/updating.md), or when you run [crate cluster](../commands/cluster.md). You see them in the **Crates** tab, where you can [browse](browsing.md) and [change](editing.md) them.

## How tracks are grouped

Crate compares tracks on two things:

- **How they sound.** This comes from [listening to each track](../library/listening.md).
- **Their styles.** These are the styles heard in the audio, together with the styles [Discogs](../library/discogs.md) lists for the release. A track with no Discogs styles uses the genre in its tags instead.

Tracks that are close on both end up in the same group. Groups that sound much the same are joined, as long as the joined group has no more than 150 tracks. A group needs at least 6 tracks to become a crate. Tracks from smaller groups go into the crate they're closest to, if one is close enough, and into [Unsorted](#unsorted) if not.

Only tracks that have been analysed are sorted. A track that couldn't be analysed isn't in any crate: see [Formats](../library/formats.md).

### One copy of each recording

If your library holds the same recording twice, Crate sorts one copy and leaves the other out of every crate, playlist and suggestion. Two files count as the same recording when they share an artist and title, are within 5 seconds of each other in length, and sound the same. Crate keeps the lossless copy (FLAC, WAV or AIFF) if there is one, and otherwise the larger file.

## How a crate gets its name

A crate's name has up to three parts, joined by dots:

```text
Deep House · Tech House, Minimal · 120–126
```

| Part | What it is |
| --- | --- |
| `Deep House` | The crate's leading style |
| `Tech House, Minimal` | Up to two more styles that set this crate apart from the rest of your library. Left out when no other style is strong enough |
| `120–126` | The crate's tempo in BPM. It runs from a tenth of the way up the crate to nine tenths of the way up, so a few very slow or very fast tracks don't stretch it |

Style names are Discogs styles. Styles from the Non-Music and Children's genres never name a crate.

If two crates in a folder would get the same name, Crate numbers them: `(1)`, `(2)` and so on.

### Folders

Crates are filed in folders. A crate whose leading style is electronic goes in a folder named after that style, such as `Deep House` or `Techno`. Any other crate goes in a folder named after its genre, such as `Jazz` or `Hip Hop`. Commas in a genre become ampersands, so Discogs' "Folk, World, & Country" is the folder `Folk & World & Country`.

### The name in the app

The **Crates** tab lists each crate under its folder, so it leaves the folder's name off the front and shows the tempo beside the name instead of in it. The crate above appears under **Deep House** as `Tech House, Minimal`, with `120–126` beside it and the number of tracks at the end of the row. A numbered crate keeps its number, so `Deep House · Tech House, Minimal · 120–126 (2)` appears as `Tech House, Minimal (2)`.

The tempo beside the name is worked out from the tracks in the crate now, so it follows your changes. The full name, with the tempo it had when the crate was made, is the one rekordbox and your decks show.

## Unsorted

**Unsorted** holds the tracks that didn't sit well with any group. It comes last in the list, in a folder of its own, and is there only when it has tracks in it.

Unsorted isn't a crate you keep. Each time Crate sorts your library it tries those tracks again, so a track can leave Unsorted for a crate once more music like it arrives. You can also [move tracks out of it](editing.md) by hand.

## What a rebuild keeps

Crate keeps the crates you've saved. Until you save for the first time, every rebuild sorts the whole library afresh, and crates can come out differently as your library grows.

Pressing <kbd>F9</kbd> in the **Crates** tab saves every crate in the list as it stands, the ones Crate made as well as the ones you changed. From then on, a rebuild:

1. Keeps each saved crate with its name, its folder and its tracks.
2. Puts each new track into the saved crate it's closest to, if one is close enough.
3. Groups the tracks left over among themselves, the same way as before. These crates are marked **new** in the list.
4. Puts whatever still fits nowhere into Unsorted.

A saved crate drops any track that is no longer in your library, and disappears if none of its tracks are left.

After a rebuild, a saved crate gets a fresh style chart and energy level from the tracks it holds now, the same as a crate made in that rebuild.

> [!WARNING]
> A rebuild works from the crates you last saved. If you have unsaved changes when you start an update that includes **Cluster**, Crate asks whether to save them first. See [Editing crates](editing.md).

## New tracks

After you add music, [update the library](../library/updating.md). New tracks join your saved crates or form new ones, as described above. Crates marked **new** are the ones this update made. Save, and at the next update they are kept like any other crate.

## See also

- [Browsing crates](browsing.md)
- [Editing crates](editing.md)
- [Tempo and Roles](tempo-and-roles.md)
- [Updating your library](../library/updating.md)
- [crate cluster](../commands/cluster.md)
