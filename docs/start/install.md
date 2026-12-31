---
title: Install
summary: Download the DMG, drag Crate into Applications and open it.
---

## What you need

- An Apple silicon Mac on macOS 15 or later.
- Internet for the first launch, which downloads about 1 GB.

Crate brings its own ffmpeg and baken.

## Download and install

1. Download [Crate for Mac](https://github.com/m7kvqbe1/crate/releases/latest/download/Crate_aarch64.dmg). The link always gets the newest version.
2. Open the DMG.
3. Drag Crate into Applications.

Every version, what changed in it and the source of its ffmpeg are on the [releases page](https://github.com/m7kvqbe1/crate/releases). The DMG is labelled **Crate … for Apple silicon Macs (DMG)**.

## With Homebrew

Crate is in its own [Homebrew](https://brew.sh) tap. Homebrew needs you to trust the tap first:

```console
$ brew tap m7kvqbe1/tap
$ brew trust --cask m7kvqbe1/tap/crate
$ brew install --cask m7kvqbe1/tap/crate
```

Crate installs its own new versions, so `brew upgrade` leaves it alone. Open it the first time as below.

## Open it the first time

Crate isn't notarised by Apple yet, so macOS blocks it the first time.

1. Open Crate from Applications. macOS says `Apple could not verify “Crate” is free of malware…`. Click **Done**.
2. In System Settings › Privacy & Security, scroll to Security, click **Open Anyway** and confirm. The button only appears after step 1.
3. Open Crate again. If macOS asks once more, click **Open Anyway**.

A new version installed from a DMG may need this again. A version Crate installs itself shouldn't.

If macOS still refuses, or blocks part of Crate during setup, run this and try again:

```console
$ xattr -dr com.apple.quarantine "/Applications/Crate.app"
```

## What the first launch downloads

The first launch downloads Crate's engine, about 1 GB, into `~/Library/Application Support/Crate`. It takes a few minutes. The window shows **Starting…** and counts the megabytes every five seconds. Then it says `Starting Crate` while the engine loads for the first time, which can take a minute.

![A box titled Crate that says Starting, with the line Setting up Crate: 412 MB downloaded so far](../img/boot-setting-up.png "The first launch, while the engine downloads")

If setup stops, the window says why and shows the end of the log. **Try again** (<kbd>T</kbd>) carries on from what already downloaded, and **Open log** (<kbd>O</kbd>) opens the log. See [Troubleshooting](../help/troubleshooting.md).

Next, the Welcome screen opens: see [First launch](first-launch.md). Later launches start straight away.

## Getting a new version

If the **Crate** menu has **Check for New Version…**, Crate checks once a day and installs a new version when you ask. See [Upgrading](../help/upgrading.md#from-inside-crate). Otherwise, [What's new](../help/whats-new.md) lists the releases and **Help** (<kbd>F1</kbd>) shows your version.

To install one by hand:

1. Quit Crate.
2. Download [Crate for Mac](https://github.com/m7kvqbe1/crate/releases/latest/download/Crate_aarch64.dmg) again.
3. Drag Crate into Applications, replacing the old one.
4. Open Crate. macOS may ask for **Open Anyway** again.

The first launch then sets the engine up again, downloading only what changed. Your library isn't in the app, so it stays as it is. [Upgrading](../help/upgrading.md) says what a new version changes.

## Where things are kept

Your library is in `~/.crate` and the engine in `~/Library/Application Support/Crate`. See [Where things live](../reference/files.md) and [Uninstalling](../help/uninstalling.md).

## See also

- [First launch](first-launch.md)
- [Troubleshooting](../help/troubleshooting.md)
- [Upgrading](../help/upgrading.md)
- [Where things live](../reference/files.md)
