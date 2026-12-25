---
title: Finding tracks
summary: The Tracks tab lists every track in your library by artist, and shows the crate each one is in.
---

## The Tracks tab

Open it with <kbd>Alt</kbd>+<kbd>A</kbd>. The left pane lists **All tracks**, then every artist from A to Z with their track counts. The right pane shows the tracks of the one you open. It works like [browsing crates](browsing.md).

<!-- shot: tracks-tab | The Tracks tab with All tracks open: All tracks and the artists on the left, every track on the right with the Crate column -->

**All tracks** has every track in your library, one artist after another. Tracks with no artist tag come last, and only there. Tracks that Crate [couldn't analyse](../library/formats.md#tracks-crate-couldn-t-analyse) aren't listed, and [two copies of one recording](../library/formats.md#two-copies-of-one-recording) show once.

When you come back to the tab, the artist you had open and the highlighted track are as you left them.

## How artists are listed

- Spellings that differ only in capitals, accents, apostrophes or full stops are one artist, shown with the most common spelling. `Søren Holm`, `Soren Holm` and `SØREN HOLM` are one artist. Other punctuation counts as a space, so `Kiko-Ra` and `Kiko Ra` are one artist too.
- Joint credits are listed as tagged. `Kiri Vale & Ocelot` and `Kiri Vale feat. Ocelot` each have an entry of their own, separate from `Kiri Vale`.
- Numbers sort by value, so `2 Wrens` comes before `10 Wrens`.

## The tracks

An artist's tracks are in folder order: by folder, then by file path, so each folder's tracks stay together. <kbd>O</kbd> and the column headings [order them](browsing.md#order-the-tracks) as they do on the Crates tab. Ordering is only a view: it isn't saved.

Above the tracks is a line such as `31 tracks · 126–131 BPM`. The columns are a crate's, with **Crate** in place of **Styles**. It names the crate the track is in, and hovering shows the crate's folder too, such as `Deep House › Soulful, Jazzy`. **Crate** can't be ordered. The **#** column widens to fit: from `0001` with a thousand tracks or more, and `00001` with ten thousand.

## Filter the artists

Press <kbd>/</kbd> and type. Artists whose name contains every word stay, whatever the capitals, accents or punctuation. **All tracks** always stays. <kbd>Esc</kbd> leaves the box, and <kbd>Esc</kbd> again clears the filter.

## Play a track

<kbd>Enter</kbd> or a double-click plays the highlighted track, then the rest of the list in the order showing. <kbd>A</kbd> auditions the list from the top, <kbd>F3</kbd> or <kbd>→</kbd> opens [What goes next](../playing/what-goes-next.md), <kbd>U</kbd> adds the highlighted track to a [run](../playing/runs.md) and <kbd>F</kbd> shows it in Finder. See [Listen](browsing.md#listen) for the rest.

## Open a track's crate

Under the tracks, the line starts with the highlighted track's **Crate**, such as `Deep House › Soulful, Jazzy`. Press <kbd>G</kbd> or <kbd>F4</kbd>, or click the crate, to open it on the **Crates** tab with the track highlighted. <kbd>F4</kbd> is dimmed when the track is in no crate.

It works the same on the **Tempo**, **Roles** and **Runs** tabs, but on Runs <kbd>F4</kbd> stays **Rename**. It follows moves you haven't saved yet.

## Tracks is read-only

You can't mark, move or take out tracks here. To move a track, press <kbd>G</kbd> to open its crate, then [move it from there](editing.md#move-tracks-to-another-crate).

## See also

- [Browsing crates](browsing.md)
- [Editing crates](editing.md)
- [What goes next](../playing/what-goes-next.md)
- [Keys and mouse](../reference/keys.md)
