---
title: Update your library
summary: Run an update after your music changes. Crate scans, looks up, listens, sorts your crates and rewrites the rekordbox library.
---

## Run an update

1. Open the **Library** tab (<kbd>Alt</kbd>+<kbd>L</kbd>).
2. Press <kbd>F5</kbd> or <kbd>U</kbd>, or choose **Update the library**.
3. Wait for `Library updated`.

Untick any steps you don't want first. At least one must stay ticked. **Discogs** starts ticked only while [the lookup is on](discogs.md#turn-the-lookup-on-and-off).

![The Library tab during an update: Scan is done, Discogs is unticked, Analyse is running with a bar, Cluster and Export are waiting, and the Output box shows the latest lines](../img/library-update-running.png "An update part-way through")

## The five steps

| Step | Does | Each time |
| --- | --- | --- |
| **Scan** | Finds new, changed and removed files in your [music folders](music-folders.md) | Every file |
| **Discogs** | Looks up styles on [Discogs](discogs.md) | New releases only |
| **Analyse** | Measures tempo, key, energy and sound. See [How Crate listens](listening.md) | New or changed tracks only |
| **Cluster** | Sorts tracks into crates, keeping your saved ones | Every track |
| **Export** | Writes `rekordbox.xml` | All of it |

Discogs and Analyse run side by side after Scan. The first update analyses everything, so it takes a while.

When an update finishes, Crate finds any missing [beat grids](../decks/beat-grids.md) in the background. You can use your crates and write a stick meanwhile; the **USB** tab shows the progress.

## Watch it run

Each step shows its progress, such as `analysing 30/54, ~2 min left`, then its result, such as `Found 4,565 tracks` or `Analysed 54 tracks`. [crate scan](../commands/scan.md#what-it-prints) lists the scan's results in full.

| Marker | Step |
| --- | --- |
| `·` | Waiting |
| `►` | Running |
| `√` | Done |
| `!` | Failed |
| `-` | Skipped |
| `■` | Stopped |

**Output** shows the last 400 lines the steps print.

## The numbers on the left

| Line | Counts |
| --- | --- |
| **Tracks** | Music files found |
| **Analysed** | Tracks Crate has listened to |
| **Couldn't analyse** | Failed tracks, when there are some. See [Try failed tracks again](formats.md#try-failed-tracks-again) |
| **Releases** | Releases your tracks belong to |
| **With Discogs styles** | Releases with styles from Discogs |
| **Crates** | `Built` or `Not built yet` |
| **rekordbox library** | When `rekordbox.xml` was last written |

## Stop an update

Press <kbd>F8</kbd>, or choose **Stop**. Quitting stops it too, after asking.

| Stopped during | Kept |
| --- | --- |
| Scan | Nothing from this scan |
| Discogs, Analyse | Everything done so far |
| Cluster | Your crates as they were |
| Export | Nothing reliable: run Export again before importing into rekordbox |

Run the update again to carry on.

## If a step fails

It's marked `!`, later steps are skipped, and **Output** says why. See [Troubleshooting](../help/troubleshooting.md). A missing token or Discogs not answering doesn't fail the update.

## What an update keeps

- **Saved crates** (<kbd>F9</kbd>) keep their names, folders and tracks. New tracks join the closest one or form new crates, and new DJ tools go to [Tools](../crates/how-crates-are-made.md#tools). See [How crates are made](../crates/how-crates-are-made.md).
- **Unsaved crate changes**: with **Cluster** ticked, Crate offers **Save and update** first.
- **Tempo and Roles playlists** are rebuilt every time.
- **Runs** aren't touched.

If you edit crates while an update runs, it ends with `Library updated, but your unsaved crate changes are still showing`. Save with <kbd>F9</kbd>, then update again with only **Cluster** and **Export** ticked.

## When you can't update

**Update the library** is greyed out while a stick is being written or checked, or while another update runs. Don't run `crate` commands while the app is updating: see [Getting the command](../commands/getting-the-command.md).

## See also

- [Music folders](music-folders.md)
- [Discogs](discogs.md)
- [How Crate listens](listening.md)
- [rekordbox](../decks/rekordbox.md)
- [crate all](../commands/all.md)
