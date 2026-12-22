---
title: How crates are made
summary: Crate groups tracks that sound alike and share styles, names each group, and keeps the crates you've saved.
---

## What a crate is

A list of tracks that belong together, slowest first. A track is in one crate at a time. Crates are made in the **Cluster** step of a [library update](../library/updating.md), or by [crate cluster](../commands/cluster.md).

## How tracks are grouped

Crate compares tracks on [how they sound](../library/listening.md) and on their styles, from the audio and from [Discogs](../library/discogs.md) or the genre tag.

- A group needs at least 6 tracks to become a crate.
- Similar groups are joined, up to 150 tracks.
- Tracks from smaller groups join the closest crate, or go to [Unsorted](#unsorted).

Tracks that couldn't be analysed aren't sorted: see [File formats](../library/formats.md).

### One copy of each recording

Duplicates of one recording are sorted once: see [Two copies of one recording](../library/formats.md#two-copies-of-one-recording).

## How a crate gets its name

```text
Deep House · Tech House, Minimal · 120–126
```

| Part | What it is |
| --- | --- |
| `Deep House` | The leading style |
| `Tech House, Minimal` | Up to two styles that set it apart, when strong enough |
| `120–126` | Its tempo in BPM, ignoring the slowest and fastest tenth |

Two crates with the same name in a folder are numbered `(1)`, `(2)` and so on.

### Folders

Electronic crates are filed under their leading style, such as `Techno`. Others go under their genre, such as `Jazz`.

### The name in the app

The **Crates** tab drops the folder from the name and shows the tempo beside it, so the crate above shows as `Tech House, Minimal` under **Deep House**. That tempo follows your edits. rekordbox and your decks get the full name.

## Unsorted

Tracks that fit no group. It comes last, and only appears when it has tracks. Each update tries them again, so they can move into crates as your library grows.

## What a rebuild keeps

Until you first save, every rebuild sorts the whole library afresh. Once you've saved with <kbd>F9</kbd>, a rebuild:

1. Keeps each saved crate's name, folder and tracks.
2. Adds new tracks to the closest saved crate.
3. Groups the leftovers into crates marked **new**.
4. Puts the rest in Unsorted.

Saved crates drop tracks that have left your library, and vanish when empty.

> [!WARNING]
> A rebuild uses your last save. Save before an update that includes **Cluster**. See [Editing crates](editing.md).

## New tracks

[Update the library](../library/updating.md) after adding music. Save to keep any **new** crates.

## See also

- [Browsing crates](browsing.md)
- [Editing crates](editing.md)
- [Tempo and Roles](tempo-and-roles.md)
- [Updating your library](../library/updating.md)
- [crate cluster](../commands/cluster.md)
