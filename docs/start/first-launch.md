---
title: First launch
summary: The Welcome screen sets up three things, then builds your crates.
---

## The Welcome screen

Once the engine is set up (see [Install](install.md)), Crate opens on **Welcome to Crate**:

1. **Music folders**
2. **Discogs**
3. **Models**
4. **Build your crates**

Do the first three in any order. The build needs a music folder and the analysis models.

While Welcome is open the Deck is hidden, the function-key bar has only **Help**, **Setup** and **Quit**, and Crate doesn't check for a new version. The letter keys don't act while you're typing in the token field.

![Welcome to Crate, with its four numbered parts: Music folders, Discogs, Models and Build your crates. Nothing is set up yet](../img/welcome-first-launch.png "Welcome on a brand-new library")

## 1. Music folders

1. Press <kbd>A</kbd>, or choose **Add a folder…**.
2. Pick a folder.
3. Repeat for each place your music lives.

A folder shows **not scanned yet** until the build counts its tracks, and **missing** if Crate can't find it, such as on an unplugged drive. Click **✕** to remove one. Crate always keeps at least one folder. See [Music folders](../library/music-folders.md).

## 2. Discogs

Optional. A token lets Crate read each release's styles from Discogs. It's slow, about one request a second, and helps most when your files have no genre tags.

1. Get a free personal token from `discogs.com/settings/developers`.
2. Paste it into **Paste your token**.
3. Press <kbd>Enter</kbd>, or choose **Save**.

Crate checks the token with Discogs before saving it. If it isn't accepted, see [Troubleshooting](../help/troubleshooting.md#discogs).

Saving a token ticks **Look up styles on Discogs**. Untick it to build without Discogs. You can add a token later on the **Library** tab. See [Discogs](../library/discogs.md).

## 3. Models

Crate listens and mixes with a set of models it downloads once.

1. Press <kbd>D</kbd>, or choose **Download the models**.
2. Wait for **√ Ready**.

The build doesn't need the two mixing models, which come last, so you can start it while they download. If the download fails, choose **Download the models** again. Files that arrived are kept. See [How Crate listens](../library/listening.md).

## 4. Build your crates

Press <kbd>B</kbd>, or choose **Build my crates**. Until it can start, a line says what the build is waiting for.

| Step | What it does |
| --- | --- |
| **Scan** | Finds new, changed and removed music files |
| **Discogs** | Looks up styles, when **Look up styles on Discogs** is ticked |
| **Analyse** | Measures tempo, key, energy and sound |
| **Cluster** | Sorts tracks into crates, keeping your changes |
| **Export** | Writes the rekordbox library |

Scan runs first, then Discogs and Analyse side by side, then Cluster and Export. The first build analyses every track, so it can take a while. Later updates only do what's new.

![Welcome to Crate part-way through the first build with the Discogs lookup off: Scan is done, Analyse is running with a bar, and Cluster and Export are waiting](../img/welcome-building.png "The first build, part-way through")

### What each step shows

Each step has a mark, its progress and how long it has taken. **Output** collects what the build prints.

| Mark | Meaning |
| --- | --- |
| `·` | Waiting |
| `►` | Running |
| `√` | Done |
| `!` | Failed |
| `■` | Stopped by you |
| `-` | Skipped |

### Stopping

**Stop** ends the build. **Build my crates** carries on with the tracks not yet done. If you quit mid-build, Crate asks first: see [Quitting](the-screen.md#quitting).

## When it's done

The panel says "Your crates are ready." Press <kbd>O</kbd>, or choose **Open my crates**, to go to the **Crates** tab. [The screen](the-screen.md) shows you round.

A **Get started** line above the Deck then lists three first steps and ticks each one as you do it: play a crate, rename a crate or move a track, and write a USB stick or open **Library**. It goes once all three are done, or when you choose **Hide**.

- **No music found:** check your folders hold [files Crate reads](../library/formats.md), then build again.
- **Too few tracks sound alike:** add more music, then build again.
- **A step failed:** the steps after it are skipped. See [Troubleshooting](../help/troubleshooting.md).

## Skipping setup

**Skip setup for now**, or any tab in the menu bar, closes Welcome. Nothing is lost: the same settings and the build are on the **Library** tab (<kbd>Alt</kbd>+<kbd>L</kbd>). Welcome comes back at each launch until a build has sorted your music. See [Update your library](../library/updating.md).

## See also

- [The screen](the-screen.md)
- [Music folders](../library/music-folders.md)
- [Discogs](../library/discogs.md)
- [Update your library](../library/updating.md)
- [Browsing crates](../crates/browsing.md)
