---
title: What Crate is
summary: Crate sorts your music into crates of tracks that sound alike, makes DJ mixes from them and takes them to rekordbox or a USB stick.
---

## What you get

| | What it is | Read more |
| --- | --- | --- |
| **Crates** | Groups of tracks that sound alike. Your edits survive the next sort. | [How crates are made](../crates/how-crates-are-made.md), [Editing crates](../crates/editing.md) |
| **Tracks** | Every track by artist, searchable, with the crate it's in. | [Finding tracks](../crates/finding-tracks.md) |
| **Roles** | Warm-up, peak time and closing playlists for each dance family with 40 or more tracks, plus tempo playlists. | [Tempo and Roles](../crates/tempo-and-roles.md) |
| **Mixes** | Pick a family, a length and an energy arc, and get one beatmatched MP3. | [Make a mix](../mixes/make-a-mix.md) |
| **What goes next** | Press <kbd>F3</kbd> on a track to see what mixes well after it, and chain your picks into a run. | [What goes next](../playing/what-goes-next.md), [Runs](../playing/runs.md) |
| **To the decks** | A rekordbox library, or a USB stick for Pioneer CDJ and XDJ players. | [rekordbox](../decks/rekordbox.md), [Writing a stick](../decks/writing-a-stick.md) |

Crate is a keyboard-driven Mac app. The same engine is also the [`crate` command](../commands/getting-the-command.md).

## How it works

1. **Listen.** Crate measures each track's tempo, key and energy, and tags its styles, mood and danceability. See [How Crate listens](../library/listening.md).
2. **Look up.** With a Discogs token, it can read each release's styles from Discogs. See [Discogs](../library/discogs.md).
3. **Sort.** It clusters tracks into crates and builds the Tempo and Roles playlists.
4. **Mix.** It finds beats and bars, orders tracks by key, tempo and energy, and beatmatches them. See [How mixing works](../mixes/how-mixing-works.md).

The first three run when you [update your library](../library/updating.md), and only for new music.

## What it needs

An Apple silicon Mac on macOS 15 or later, internet for the first launch, and your music as [files Crate reads](../library/formats.md). See [Install](install.md).

## What stays on your Mac

Everything runs on your Mac, and Crate never uploads your music.

- With a token and the lookup on, Crate sends Discogs each release's artist, title, label and catalogue number.
- It downloads its engine, its models and, when you ask, a new version.
- A copy that can install new versions asks GitHub once a day whether there is one. Turn that off in Setup.

[Licence and privacy](../help/licence.md) has the detail.

## Beta

Crate is in beta. Every version's number ends in `-beta`, such as `0.30.1-beta`, and **Help** shows the one you have.

- Screens, keys and commands can change from one version to the next. [What's new](../help/whats-new.md) lists the changes.
- You may find bugs. Report one on [GitHub](https://github.com/m7kvqbe1/crate/issues) with the lines from [Crate's log](../help/troubleshooting.md#the-log) around it.
- New versions come out often. See [Upgrading](../help/upgrading.md).

## See also

- [Install](install.md)
- [First launch](first-launch.md)
- [The screen](the-screen.md)
- [Questions](../help/faq.md)
