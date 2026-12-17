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

Crate Dig listens to your music, sorts it into crates of tracks that sound alike, and gets them into rekordbox or straight onto a USB stick for Pioneer CDJ and XDJ players. It's a keyboard-driven Mac app with a blue, text-mode look (F1 lists the keys), plus a `crate` command line.

- **Crates** of tracks that sound alike, which you can rename, merge and edit
- **Tempo and roles**: tempo bands in key order, plus warm-up, peak-time and closing playlists
- **What goes next**: tracks that mix well after any track, saved as runs
- **Mixes**: beatmatched, key-matched DJ mixes from your library
- **rekordbox** export, or **USB sticks** written directly, no rekordbox needed

## Install

Download the DMG from the [latest release](https://github.com/m7kvqbe1/cratedig/releases/latest) and drag Crate Dig into Applications. You need an Apple silicon Mac on macOS 15+ and `brew install ffmpeg`.

It isn't notarised yet, so the first time click **Open Anyway** in System Settings › Privacy & Security. The first launch downloads the engine (about 1 GB), then asks for your music folders and builds your crates. More in [docs/install.md](docs/install.md).

## Docs

- [Install and your library](docs/install.md): first launch, where things live, backups, upgrades
- [rekordbox](docs/rekordbox.md): importing your crates
- [USB sticks](docs/usb.md): supported players, writing, backups and restoring
- [Development](docs/development.md): building, testing, the command line and releases

Crate Dig used to be called Crate: the command is still `crate`, and libraries in `~/.crate` carry on working. `uv run crate --help` lists the commands. Agents can use [.claude/skills/crate-dig/SKILL.md](.claude/skills/crate-dig/SKILL.md).

## Licence

[AGPL-3.0-or-later](LICENSE), because Crate Dig builds on [Essentia](https://essentia.upf.edu/). The Essentia models it downloads are non-commercial only. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) lists everything else, including the IBM VGA font (CC BY-SA 4.0) and [baken](https://github.com/M-Igashi/baken) (MIT).
