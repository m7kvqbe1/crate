---
title: How crates are made
summary: Crate groups tracks that sound alike and share styles, names each group, and keeps the crates you've saved.
---

## What a crate is

A list of tracks that belong together, slowest first. A track is in one crate at a time. Crates are made in the **Cluster** step of a [library update](../library/updating.md), or by [crate cluster](../commands/cluster.md).

## How tracks are grouped

Crate compares tracks on [how they sound](../library/listening.md) and on their styles, from the audio and from [Discogs](../library/discogs.md) or the genre tag.

- A group needs at least 6 tracks to become a crate. A group of fewer than 12 also has to sound close together, or it's broken up.
- Similar groups are joined, however big they get. A sort from scratch keeps joining them until there are about as many crates as the [Crates](../reference/settings.md#crates) setting asks for: 40 unless you change it.
- Tracks from smaller groups join the closest crate if they're near enough to it, or go to [Unsorted](#unsorted).
- Then each track moves to the crate it sounds closest to, until no track moves.
- DJ tools, such as acapellas and loops, aren't grouped: they go to [Tools](#tools).

Tracks that couldn't be analysed aren't sorted: see [File formats](../library/formats.md).

### One copy of each recording

Duplicates of one recording are sorted once: see [Two copies of one recording](../library/formats.md#two-copies-of-one-recording).

## How a crate gets its name

```text
Fast Acid House · 124–128
```

| Part | What it is |
| --- | --- |
| `Fast Acid` | [Words that tell it apart](#words-that-tell-crates-apart) from crates like it, when it needs them |
| `House` | The crate's main style |
| `124–128` | Its [tempo](#the-tempo) in BPM, ignoring the slowest and fastest tenth |

A style goes in a name only when it's true of most of the crate's tracks:

- at least half of them carry it, from [Discogs](../library/discogs.md) or the genre tag
- or at least 65% of them sound like it, three times the share across your library, and Discogs gives it to at least one track in your library that sounds like it

The name is the crate's main style within its [folder](#folders), such as `Deep House` in **House**. A style both carried and heard comes before one only carried, and that comes before one only heard. A crate with no such style takes its folder's word, such as `House` or `Techno`, with `Breaks` for **Breakbeat**. A crate whose tracks sound only loosely alike takes a style only when its tracks both carry it and sound like it.

Names never use artists, labels or numbers, apart from an era and the tempo. Crates in a folder whose names match once the tempo is left out are numbered, as in `Deep House · 120–124 (1)` and `Deep House · 124–128 (2)`.

### Words that tell crates apart

When two crates would read the same, or one name sits inside another as `House` does inside `Deep House`, Crate adds up to three words that are true of a crate:

| Word | True when |
| --- | --- |
| Another style, such as `Acid` or `Housey` | It passes the rules above |
| An era, such as `90s` | At least half the crate's tracks have a year, two-thirds of those are from one decade, and that's at least one and a half times the decade's share across your library |
| `Fast` or `Slow` | Its middle tempo is at least 4 BPM faster or slower than the rest of its folder's, and at least 2 BPM from the whole folder's. A track from it is faster, or slower, than one from the rest of the folder at least three times in four, and at least 60% of its tracks sit on that side of halfway. Both sides need 5 tracks with a beat grid |
| `Vocal` | At least 60% of its tracks have a voice, and that's at least a quarter more than the other crates in its folder, or your library when it's alone. A crate that sounds most like electro or techno needs 75%, because vocoders can sound like voices |
| `Beatless` | At least half its tracks have no beat Crate can find. An electronic track counts when its beat grid has no kick drum |

A crate named only by its folder's word, such as `House` next to other House crates, takes a word too when one is true. Crate picks the words for all crates at once. It uses as few as it can, and prefers words that set a crate furthest apart from the rest of its folder and the four crates that sound most like it.

The words go in this order: tempo, era, `Vocal` or `Beatless`, a flavour such as `Housey` or `Techy`, then other styles. A style that's a name of its own joins with `&`, as in `Minimal & Tech House`, and Deep House with Tech House reads `Deep Tech House`.

### Look-alike crates

A sort from scratch merges two crates in the same folder when one is among the four that sound most like the other, no true word tells them apart, and the merged crate gets a name that tells it apart from the rest of its folder. It can end with fewer crates than the [Crates](../reference/settings.md#crates) setting asks for. Crates you've saved are never merged.

### The tempo

A crate's tempo comes from its tracks' [beat grids](../decks/beat-grids.md), taking each track's [tempo](tempo-and-roles.md#where-the-tempo-comes-from) as the Tempo tab does. Tracks without a grid don't count. The name has no tempo when:

- fewer than half of the crate's tracks have a beat grid
- its tempo spreads too wide to help: the fastest is more than 37% faster than the slowest, leaving out the slowest and fastest tenth

Crate finds the grids after each update, so the first crates of a new library have no tempo in their names. The next update gives new crates theirs.

Each [rebuild](#what-a-rebuild-keeps) brings the tempo in a saved crate's name up to date, or takes it off when it spreads too wide, and leaves it as it was while fewer than half of the crate's tracks have a grid. In a name Crate gave, the tempo only moves when its slowest or fastest end shifts by 3 BPM or more. A name with no tempo, such as one you typed, stays as it is.

### Folders

Each crate goes under the family most of its tracks belong to, by their styles and by how they sound, such as `House`, `Techno`, `Jazz` or `Funk & Soul`. DJ tools go under [Tools](#tools).

### The name in the app

The **Crates** tab shows the tempo beside the name, so the crate above shows as `Deep House` under **House**. A name that starts with its folder drops it, so `Deep House · Minimal` under **Deep House** shows as `Minimal`. That tempo follows your edits and the same rules, from the grids of the last rebuild. rekordbox and your decks get the full name, with its tempo from the last rebuild.

## Unsorted

Tracks that fit no group. It comes last, and only appears when it has tracks. Each update tries them again, so they can move into crates as your library grows.

## Tools

DJ tools aren't music to sort by sound, so they go to three crates of their own in a folder called `Tools`, slowest first:

| Crate | What goes in |
| --- | --- |
| `Acapellas & Vocals` | Tools with a word such as acapella, scratchapella or vocals only in the title |
| `Loops & Locked Grooves` | Tools with loop or locked groove in the title |
| `Intros, Skits & Sketches` | Every other tool |

Each appears only when it has tracks.

A track is a tool when:

- its title says it is one, such as acapella, skit, interview, snippet, locked groove or DJ tool, whatever its length
- its title has intro, outro, interlude, reprise, prologue, epilogue, segue, excerpt or loop in it, and it's shorter than 90 seconds, or shorter than 3 minutes with no beat
- it's shorter than a minute
- it sounds like speech, such as spoken word, an interview or comedy, and has no beat

No beat means Crate found no beat in the track, or heard a kick drum in fewer than half of its 4-bar stretches. Crate finds this out when it [analyses the track for a beat grid](../decks/beat-grids.md#how-tracks-get-analysed), and a track it hasn't analysed yet counts as having a beat.

Tools never join your other crates, and other tracks never join the three Tools crates. The Tempo and Role playlists treat tools like any other track.

## What a rebuild keeps

Until you first save, every rebuild sorts the whole library from scratch. Once you've saved with <kbd>F9</kbd>, a rebuild:

1. Keeps each saved crate's tracks, tools included: a tool in a saved crate stays there.
2. Keeps the names and folders you typed, and the names of [Tools](#tools) crates wherever you put them. Only the [tempo](#the-tempo) at the end of a name changes.
3. Keeps each name Crate gave while every word in it is still true of the crate's tracks and, if Crate chose the folder too, the folder is still one of their families. Otherwise the crate gets a new name, and a new folder unless you chose the folder. Names that match in a folder, leaving out the tempo, are [numbered](#how-a-crate-gets-its-name). A name that stays isn't renumbered, so next to your `Deep House` a new crate is `Deep House · 124–128 (2)`, but a number Crate gave goes once no other crate in the folder shares the name.
4. Sorts the whole library again, as finely as the sort your saved crates came from. A group where 12 or more tracks aren't in a saved crate, and make up at least half of it, becomes a crate marked **new**. If it sounds like a saved crate in the same folder and no word in its name tells the two apart, it joins that crate instead.
5. Adds the other tracks to the closest crate, if they sound close enough, and new tools to [Tools](#tools). A saved Tools crate takes the new tools of its kind, as long as it keeps its name and folder. A new crate left with fewer than 12 tracks is broken up.
6. Puts the rest in Unsorted.

Saved crates drop tracks that have left your library, and vanish when empty. The [Crates](../reference/settings.md#crates) setting doesn't apply to a rebuild. To sort at the setting again, [re-sort](#re-sort-from-scratch).

> [!WARNING]
> A rebuild uses your last save. Save before an update that includes **Cluster**. See [Editing crates](editing.md).

## Re-sort from scratch

A rebuild keeps your saved crates, so they can drift as your library grows. To start again, press <kbd>F5</kbd> on the **Crates** tab. It's dimmed until your first update has made crates, while you have unsaved changes, and while an update runs or a stick is being written or checked.

Crate sorts the whole library from scratch, as it does before your first save, aiming for the [Crates](../reference/settings.md#crates) setting. On a big library this takes a little while: **Re-sort** reads **Sorting…** and the dialog shows how long it's been going. Nothing changes until you've seen:

- how many crates and Unsorted tracks you'd have, before and after
- **Kept together**: the share of tracks in your saved crates that land in one new crate with at least half of their old crate
- which of your names stay, and which go
- the new crates

A name you typed moves to the new crate that took the most of its tracks, along with its folder if you chose that too. Two names can't share a crate: the one with more tracks in it wins. When a crate's tracks scatter, its name goes. Names Crate gave are made afresh, including those from older versions.

Press **Re-sort** to save the new crates. A stick gets them at its next write, and rekordbox after the next library update.

### Undo a re-sort

Press <kbd>F5</kbd> again and choose **Undo** to put back the crates you had before re-sorting. Crate asks first, as you can't get the re-sorted crates back afterwards: choose **Undo** again to go ahead, or **Back** to keep them. Undo lasts however often you save in between. Re-sort again without saving and Undo still goes back to before the first re-sort; re-sort after saving and it goes back to that save. If you've saved since, Crate warns that undoing loses those changes. Tracks added by an update since the re-sort wait in Unsorted until the next update.

## New tracks

[Update the library](../library/updating.md) after adding music. Save to keep any **new** crates.

## See also

- [Browsing crates](browsing.md)
- [Editing crates](editing.md)
- [Tempo and Roles](tempo-and-roles.md)
- [Updating your library](../library/updating.md)
- [crate cluster](../commands/cluster.md)
