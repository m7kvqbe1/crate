---
title: What Crate is
summary: Crate listens to your music library and sorts it into crates of tracks that sound alike. It makes DJ mixes from them, suggests what to play next, and takes your crates to rekordbox or onto a USB stick for the decks.
---

## What you get

| | What it is | Read more |
| --- | --- | --- |
| **Crates** | Your library sorted into groups of tracks that sound alike. They're yours to edit, and Crate keeps your changes when it sorts again. | [How crates are made](../crates/how-crates-are-made.md), [Editing crates](../crates/editing.md) |
| **Roles** | Warm-up, peak time and closing playlists for each dance family you have at least 40 tracks of. Tempo playlists come with them, built from BPM, energy and key. | [Tempo and Roles](../crates/tempo-and-roles.md) |
| **Mixes** | Pick a family, a length and an energy arc. Crate chooses the tracks, beatmatches them and renders one MP3. | [Make a mix](../mixes/make-a-mix.md) |
| **What goes next** | Press <kbd>F3</kbd> on a track to see what mixes well after it, then chain your picks into a run. | [What goes next](../playing/what-goes-next.md), [Runs](../playing/runs.md) |
| **To the decks** | A rekordbox library of your crates, or a USB stick for Pioneer CDJ and XDJ players. | [rekordbox](../decks/rekordbox.md), [Writing a stick](../decks/writing-a-stick.md) |

Crate is a Mac app with a text-mode look that you can drive from the keyboard. The same engine is also a `crate` command for the terminal. See [Getting the command](../commands/getting-the-command.md).

## How it works

1. **Listen.** Crate measures each track's tempo, key and energy, and tags its styles, mood and danceability. [How Crate listens](../library/listening.md) says what it measures and with what.
2. **Look up.** If you save a Discogs token, Crate looks up each release's styles on Discogs. This is optional and helps most when your files have no genre tags. See [Discogs](../library/discogs.md).
3. **Sort.** Tracks that sound alike are clustered into crates, and the Tempo and Roles playlists are built.
4. **Mix.** When you ask for a mix, Crate finds the beats and bars of the tracks, orders them by key, tempo and energy, and beatmatches one into the next. [How mixing works](../mixes/how-mixing-works.md) goes through it.

In the app the first three happen together when you build your crates, and again each time you update the library after adding music. Each track is looked up and analysed once, so later updates only do what's new. See [Update your library](../library/updating.md).

## What it needs

- A Mac with Apple silicon, on macOS 15 or later.
- An internet connection the first time you open it. Crate downloads its engine, about 1 GB, and then the models it listens and mixes with.
- Your music as files in folders on your Mac or a drive plugged into it: FLAC, MP3, AIFF, WAV or M4A. See [Audio formats](../library/formats.md).

The app comes with everything else it uses. A Discogs token is optional.

## What stays on your Mac

Everything runs on your Mac. Crate reads your music where it is and never uploads it.

The only service Crate tells anything about your library is Discogs. To look up a release's styles it sends details such as the artist, title, label and catalogue number, with your own token. Without a token, or with the lookup turned off, it sends nothing.

Crate also downloads its own parts: the engine on the first launch, the models it listens and mixes with, and a new version of Crate when you ask for one. A copy that can install new versions also asks GitHub once a day whether there is one, unless you turn that off in Setup.

[Licence and privacy](../help/licence.md) has the detail, including the licences of the models.

## See also

- [Install](install.md)
- [First launch](first-launch.md)
- [The screen](the-screen.md)
- [Questions](../help/faq.md)
