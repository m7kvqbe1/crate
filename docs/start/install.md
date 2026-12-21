---
title: Install
summary: Download the DMG, drag Crate into Applications and open it. You need an Apple silicon Mac on macOS 15 or later.
---

## What you need

- A Mac with Apple silicon.
- macOS 15 or later.
- An internet connection for the first launch, which downloads about 1 GB.

Crate comes with its own ffmpeg and baken, so there's nothing else to install.

## Download and install

1. Download [Crate for Mac](https://github.com/m7kvqbe1/crate/releases/latest/download/Crate_aarch64.dmg). The link always gets the newest version.
2. Open the DMG.
3. Drag Crate into Applications.

Every version is on the [releases page](https://github.com/m7kvqbe1/crate/releases), with what changed in it and the source of the ffmpeg Crate includes. Its DMG is the file labelled **Crate … for Apple silicon Macs (DMG)**.

## With Homebrew

If you use [Homebrew](https://brew.sh), Crate is in its own tap. Homebrew loads a cask from a tap outside its own only once you trust it, so there are three steps:

```console
$ brew tap m7kvqbe1/tap
$ brew trust --cask m7kvqbe1/tap/crate
$ brew install --cask m7kvqbe1/tap/crate
```

Crate installs its own new versions, so `brew upgrade` leaves it alone. Then open it the first time as below.

## Open it the first time

Crate isn't notarised by Apple yet, so macOS won't open it the first time.

1. Open Crate from Applications. macOS says `Apple could not verify “Crate” is free of malware that may harm your Mac or compromise your privacy.` Click **Done**.
2. Open System Settings › Privacy & Security, scroll down to Security and click **Open Anyway**, then confirm. The button only appears after you've tried to open Crate.
3. Open Crate again. If macOS asks once more, click **Open Anyway**.

macOS may ask for **Open Anyway** again when you install a new version from a DMG, but it shouldn't for a version Crate installs itself. See [Getting a new version](#getting-a-new-version).

If macOS still refuses, or blocks part of Crate while it sets up, run this in Terminal and try again:

```console
$ xattr -dr com.apple.quarantine "/Applications/Crate.app"
```

## What the first launch downloads

The first launch downloads Crate's engine: Python and the audio analysis libraries, about 1 GB. It goes into `~/Library/Application Support/Crate` and takes a few minutes.

While it works, the window shows **Starting…** with a line underneath that says what is happening:

```text
Setting up Crate for the first time. It downloads about 1 GB, so this takes a few minutes.
```

The line changes as setup goes on. Every five seconds it says how many megabytes this setup has downloaded so far, and when the engine is in place it says `Crate is set up`. With a new library, the Welcome screen opens next. [First launch](first-launch.md) takes you through it: your music folders, a Discogs token, the models and building your crates.

![A box titled Crate that says Starting, with the line Setting up Crate: 412 MB downloaded so far](../img/boot-setting-up.png "The first launch, while the engine downloads")

If setup stops, the window says what went wrong and shows the last lines of the log, with two buttons: **Try again** (<kbd>T</kbd>) and **Open log** (<kbd>O</kbd>). Crate keeps what it has already downloaded, so trying again doesn't start from nothing. [Troubleshooting](../help/troubleshooting.md) covers the messages you might see.

## Later launches

Once the engine is set up, Crate starts straight away. It doesn't download the engine again until you install a new version.

## Getting a new version

If the **Crate** menu has **Check for New Version…**, Crate looks for a new version once a day, unless you turn that off in Setup, and installs it when you ask it to, and macOS shouldn't ask for **Open Anyway** again. [Upgrading](../help/upgrading.md#from-inside-crate) explains it. Otherwise Crate doesn't look for new versions: [What's new](../help/whats-new.md) lists the releases, and **Help** (<kbd>F1</kbd>) names the version you have.

To install a new version by hand:

1. Quit Crate.
2. Download [Crate for Mac](https://github.com/m7kvqbe1/crate/releases/latest/download/Crate_aarch64.dmg) again.
3. Open it and drag Crate into Applications, replacing the one that's there.
4. Open Crate. macOS may ask you to click **Open Anyway** again.

The first launch of a new version sets the engine up again. It only downloads what changed, and it removes the old engine once the new one is ready. While it works the window says:

```text
Setting up the new version of Crate. It only downloads what changed, so this is quicker than the first time.
```

Your music folders, crates, runs, mixes and settings aren't part of the app, so replacing it leaves them alone. [Upgrading](../help/upgrading.md) says what a new version does to your library and why you shouldn't go back to an older one afterwards.

## Where things are kept

Crate keeps your library in `~/.crate` and its engine in `~/Library/Application Support/Crate`. [Where things live](../reference/files.md) lists everything in both, and [Uninstalling](../help/uninstalling.md) says how to remove them.

## See also

- [First launch](first-launch.md)
- [Troubleshooting](../help/troubleshooting.md)
- [Upgrading](../help/upgrading.md)
- [Where things live](../reference/files.md)
