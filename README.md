<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
    <img src="docs/logo-light.svg" alt="Crate beta" width="391">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/m7kvqbe1/crate/actions/workflows/release.yml"><img src="https://github.com/m7kvqbe1/crate/actions/workflows/release.yml/badge.svg?branch=main" alt="Release"></a>
  <img src="https://github.com/m7kvqbe1/crate/raw/badges/coverage-engine.svg" alt="Engine coverage">
  <img src="https://github.com/m7kvqbe1/crate/raw/badges/coverage-ui.svg" alt="UI coverage">
</p>

Crate listens to your music with neural networks and sorts it into crates of tracks that sound alike. Then it mixes them: real DJ mixes, beatmatched, key-matched and mastered. Take your crates to rekordbox or straight onto a USB stick for your CDJs.

- **Crates**: grouped by sound, style and mood, and yours to edit
- **Tracks**: every track in your library by artist, searchable, with the crate it's in
- **Roles**: warm-up, peak-time and closing playlists for each dance family with 40 or more tracks
- **Mixes**: pick a family, length and energy arc; where two vocals would clash, one is taken out
- **What goes next**: tracks that mix well after any track
- **To the decks**: rekordbox, or a USB stick CDJs and XDJs read directly

A keyboard-driven Mac app with a text-mode look, plus a `crate` command line. Your music never leaves your Mac. Only Discogs is told anything about your library, with your own token, and only if you turn it on.

## How it works

1. **Listen**: [Essentia](https://essentia.upf.edu/) models tag each track's styles, mood, energy and danceability
2. **Look up**: Discogs adds each release's styles (optional, off by default; helps most with untagged files)
3. **Sort**: tracks that sound alike are clustered into crates named after their styles
4. **Mix**: [beat_this](https://github.com/CPJKU/beat_this) finds the beats and bars, [Demucs](https://github.com/adefossez/demucs) the vocals; tracks are ordered by key, tempo and energy, then beatmatched, gain-matched and limited

## Keys

| Key | |
|---|---|
| Space | Play or pause |
| n / p | Next or previous track |
| Shift+S | Shuffle |
| F3 | What goes next |
| F5 | Make a mix, from the Mixes tab |
| Alt+letter | Switch tab |
| ⌘F | Search every track |
| ? | All the keys |

## Install

Download [Crate for Mac](https://github.com/m7kvqbe1/crate/releases/latest/download/Crate_aarch64.dmg), open the DMG and drag Crate into Applications. It needs an Apple silicon Mac on macOS 15+, and comes with its own ffmpeg and baken. Every version is on the [releases page](https://github.com/m7kvqbe1/crate/releases).

Or with [Homebrew](https://brew.sh):

```sh
brew tap m7kvqbe1/tap
brew trust --cask m7kvqbe1/tap/crate
brew install --cask m7kvqbe1/tap/crate
```

Crate isn't notarised yet, so the first time macOS says it can't verify it: click **Done**, then **Open Anyway** in System Settings › Privacy & Security. The first launch downloads the engine (about 1 GB), asks for your music folders and builds your crates. See [Install](https://cratemix.app/docs/start/install.html) and [Upgrading](https://cratemix.app/docs/help/upgrading.html).

## Docs

The manual is at **[cratemix.app/docs](https://cratemix.app/docs/)**:

- [Start here](https://cratemix.app/docs/start/install.html)
- [Crates](https://cratemix.app/docs/crates/how-crates-are-made.html) and [mixes](https://cratemix.app/docs/mixes/make-a-mix.html)
- [To the decks](https://cratemix.app/docs/decks/rekordbox.html)
- [Command line](https://cratemix.app/docs/commands/getting-the-command.html)
- [Help](https://cratemix.app/docs/help/troubleshooting.html)

The pages are Markdown in [docs/](docs). [Development](docs/development.md) covers building, testing, releases and the website. Agents can use [.claude/skills/crate/SKILL.md](.claude/skills/crate/SKILL.md).

## Licence

[AGPL-3.0-or-later](LICENSE), because Crate builds on [Essentia](https://essentia.upf.edu/). The Essentia models it downloads are non-commercial only. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) lists everything else, including the IBM VGA font (CC BY-SA 4.0) and [baken](https://github.com/M-Igashi/baken) (MIT).
