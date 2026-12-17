<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
    <img src="docs/logo-light.svg" alt="Crate Dig" width="712">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/m7kvqbe1/cratedig/actions/workflows/release.yml"><img src="https://github.com/m7kvqbe1/cratedig/actions/workflows/release.yml/badge.svg?branch=main" alt="Release"></a>
  <img src="https://github.com/m7kvqbe1/cratedig/raw/badges/coverage-engine.svg" alt="Engine coverage">
  <img src="https://github.com/m7kvqbe1/cratedig/raw/badges/coverage-ui.svg" alt="UI coverage">
</p>

Crate Dig listens to your library using neural networks and sorts it into crates of tracks that sound alike. It also mixes them for you: real DJ mixes, beatmatched, key-matched and mastered. Take your crates to rekordbox or straight onto a USB stick for your CDJs.

<p align="center"><img src="docs/demo.gif" alt="Crate Dig: browsing crates, playing a track, what goes next, roles and a planned mix" width="880"></p>

- **Crates**: grouped by sound, style and mood, and yours to edit
- **Roles**: warm-up, peak-time and closing playlists for each style you own
- **Mixes**: pick a style, length and energy arc; vocals never clash
- **What goes next**: tracks that mix well after any track
- **To the decks**: rekordbox, or a USB stick CDJs and XDJs read directly

A keyboard-driven Mac app with a text-mode look, plus a `crate` command line. Everything runs on your Mac: your music never leaves it, and the only service it talks to is Discogs, with your own token.

## How it works

1. **Listen**: [Essentia](https://essentia.upf.edu/) models tag every track's styles, mood, energy and danceability
2. **Look up**: Discogs adds each release's styles and label (optional, but it sharpens the crates)
3. **Sort**: tracks that sound alike are clustered into crates and named from their styles
4. **Mix**: [beat_this](https://github.com/CPJKU/beat_this) finds every beat and bar, [Demucs](https://github.com/adefossez/demucs) finds the vocals, and tracks are ordered by key, tempo and energy, then beatmatched, gain-matched and limited

## Keys

| Key | |
|---|---|
| Space | Play or pause |
| n / p | Next or previous track |
| Shift+S | Shuffle |
| F3 | What goes next |
| F5 | Make a mix, from the Mixes tab |
| Highlighted letter | Switch tab |
| ? | All the keys |

## Install

Download the DMG from the [latest release](https://github.com/m7kvqbe1/cratedig/releases/latest) and drag Crate Dig into Applications. You need an Apple silicon Mac on macOS 15+. The app comes with its own ffmpeg.

It isn't notarised yet, so the first time click **Open Anyway** in System Settings › Privacy & Security. The first launch downloads the engine (about 1 GB), then asks for your music folders and builds your crates. More in [docs/install.md](docs/install.md).

## Docs

- [Install and your library](docs/install.md): first launch, where things live, backups, upgrades
- [rekordbox](docs/rekordbox.md): importing your crates
- [USB sticks](docs/usb.md): supported players, writing, backups and restoring
- [Development](docs/development.md): building, testing, the command line and releases

Crate Dig used to be called Crate: the command is still `crate`, and libraries in `~/.crate` carry on working. `uv run crate --help` lists the commands. Agents can use [.claude/skills/crate-dig/SKILL.md](.claude/skills/crate-dig/SKILL.md).

## Licence

[AGPL-3.0-or-later](LICENSE), because Crate Dig builds on [Essentia](https://essentia.upf.edu/). The Essentia models it downloads are non-commercial only. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) lists everything else, including the IBM VGA font (CC BY-SA 4.0) and [baken](https://github.com/M-Igashi/baken) (MIT).
