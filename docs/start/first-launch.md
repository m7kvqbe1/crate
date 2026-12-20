---
title: First launch
summary: The first time Crate opens it shows a Welcome screen with three things to set up, then builds your crates. This page goes through it step by step.
---

## The Welcome screen

Once the engine is set up (see [Install](install.md)), Crate opens on **Welcome to Crate**. It has four numbered parts, in this order:

1. **Music folders**
2. **Discogs**
3. **Models**
4. **Build your crates**

You can do the first three in any order. The build waits until you have a music folder and the analysis models.

A copy of Crate that can install new versions checks for one once a day, but never while Welcome is open: the first check comes after you leave it. To turn it off, untick **Check for a new version once a day** in Setup (<kbd>F2</kbd>). [Getting a new version](../help/upgrading.md#getting-a-new-version) explains it.

While Welcome is showing, the Deck is hidden and the function-key bar only has **Help**, **Setup** and **Quit**. The letter keys on this screen (<kbd>A</kbd>, <kbd>D</kbd>, <kbd>B</kbd> and <kbd>O</kbd>) don't act while you're typing in the token field.

![Welcome to Crate, with its four numbered parts: Music folders, Discogs, Models and Build your crates. Nothing is set up yet: Look up styles on Discogs is dimmed until a token is saved, and the build is waiting for a music folder and the models](../img/welcome-first-launch.png "Welcome on a brand-new library")

## 1. Music folders

The list starts empty, with the line "Add the folders your music lives in."

1. Press <kbd>A</kbd>, or choose **Add a folder…**.
2. Pick a folder in the macOS chooser, headed "Choose a music folder".
3. Do the same again for each other place your music lives.

Each folder you add is listed with **not scanned yet** beside it. After the build, that becomes the number of tracks Crate found there. A folder Crate can't find, such as one on a drive that isn't plugged in, is marked **missing**.

To take a folder off the list, click the **✕** at the end of its line. Crate always keeps one folder, so the **✕** is dimmed when there is only one.

[Music folders](../library/music-folders.md) has the rules and what happens to tracks when a folder goes.

## 2. Discogs

This part is optional. With a token, Crate can read each release's styles from Discogs. That's slow, since Discogs allows about one request a second, and it helps most when your files have no genre tags.

1. Get a free personal token from `discogs.com/settings/developers`.
2. Paste it into the field that says **Paste your token**.
3. Press <kbd>Enter</kbd>, or choose **Save**.

Crate checks the token with Discogs before it saves it.

| It says | What happened |
| --- | --- |
| Discogs accepted the token. | The token is saved. The line now shows **Token** with its last four characters, and a **Change** link. |
| Couldn't reach Discogs to check the token, so it was saved unchecked. | The token is saved, but Crate couldn't confirm it. |
| Discogs didn't accept that token | Nothing was saved. Check you copied all of it. |
| That doesn't look like a Discogs token | Nothing was saved. A token is letters, numbers and symbols with no spaces in it. |

Saving a token also ticks **Look up styles on Discogs**, which turns the lookup on. Untick it to build without Discogs. With no token saved, you can't tick it.

You can leave this empty and add a token later on the **Library** tab. [Discogs](../library/discogs.md) explains what the token is used for and where it is kept.

## 3. Models

Crate listens to each track and makes mixes with a set of models, which it downloads once. Until they're there, this part says how many of them are missing, such as `10 of 10 models missing`.

1. Press <kbd>D</kbd>, or choose **Download the models**.
2. Wait while the line counts through them, such as `Downloading 1 of 10`, with the name of the one it's on and a bar underneath.

When the line reads **√ Ready**, the models are in place. The two mixing models come last, and the build doesn't need them, so you can start it while they're still downloading. If it says "The download failed", with a reason, choose **Download the models** again: files that already arrived aren't fetched twice.

[How Crate listens](../library/listening.md) says what the models are and where they're kept.

## 4. Build your crates

Until you have a music folder and the analysis models, a line says what the build is waiting for, such as "Waiting for a music folder that exists and the models." A Discogs token is never on that list.

Press <kbd>B</kbd>, or choose **Build my crates**. The build runs these steps:

| Step | What it does |
| --- | --- |
| **Scan** | Finds new, changed and removed music files |
| **Discogs** | Looks up each release's styles on Discogs, when **Look up styles on Discogs** is ticked |
| **Analyse** | Measures tempo, key, energy and sound |
| **Cluster** | Sorts tracks into crates, keeping your changes |
| **Export** | Writes the rekordbox library |

Scan goes first. Discogs and Analyse then run side by side, and Cluster and Export follow. While the lookup is off, the Discogs step isn't listed and the build leaves it out.

![Welcome to Crate part-way through the first build with the Discogs lookup off: Scan is done, Analyse is running with a bar, and Cluster and Export are waiting](../img/welcome-building.png "The first build, part-way through")

### What each step shows

Under each step's name is a line with a mark, what the step is doing and how long it has taken.

| Mark | Meaning |
| --- | --- |
| `·` | Waiting for its turn |
| `►` | Running, with a bar, a percentage and the latest message |
| `√` | Done, with a one-line summary of what it did |
| `!` | Failed |
| `■` | Stopped by you |
| `-` | Skipped, because the build stopped or failed before it |

An **Output** box under the steps collects the lines the build prints.

The first build analyses every track, so it can take a while. Later updates only look at what's new.

### Stopping

**Stop** ends the build. Start it again with **Build my crates**, and Crate carries on with the tracks it hasn't done.

If you quit while the build is running, Crate asks first and tells you the next update picks up where this one stopped. See [Quitting](the-screen.md#quitting).

## When it's done

The panel says "Your crates are ready." Press <kbd>O</kbd>, or choose **Open my crates**, to go to the **Crates** tab. [The screen](the-screen.md) shows you round.

Two other endings are possible:

| It says | What to do |
| --- | --- |
| Crate didn't find any music in your folders. Add the folder your music is in, then build again. | Check the folders in part 1 hold audio files Crate can read. See [Audio formats](../library/formats.md). |
| Too few of your tracks sound alike to make crates yet. Add more music, then build again. | Add more music, then build again. |

If a step fails, the steps after it are skipped and a line under the buttons says which step failed. [Troubleshooting](../help/troubleshooting.md) can help.

## Skipping setup

**Skip setup for now**, at the bottom right, closes Welcome and opens the **Crates** tab. Choosing a tab in the menu bar closes Welcome too, and opens that tab.

Nothing is lost by skipping. The same three settings and the update are on the **Library** tab, <kbd>Alt</kbd>+<kbd>L</kbd>, and the empty **Crates** tab tells you to go there. See [Update your library](../library/updating.md).

Welcome comes back each time you open Crate until a build has found your music and sorted it.

## See also

- [The screen](the-screen.md)
- [Music folders](../library/music-folders.md)
- [Discogs](../library/discogs.md)
- [Update your library](../library/updating.md)
- [Browsing crates](../crates/browsing.md)
