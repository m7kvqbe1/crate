---
title: Licence and privacy
summary: Crate is free software under the AGPL and runs on your Mac. This page lists what goes online, the models' licences and what Crate builds on.
---

## What leaves your Mac

Your music never does. Crate does all its work on your Mac. There are no accounts and no usage reports.

Crate goes online only for these:

| When | Where | What is sent |
| --- | --- | --- |
| A Discogs lookup, with a token saved and the lookup on | `api.discogs.com` | Each release's artist, title, label and catalogue number, from your tags, file names and folder names, or its Discogs number if a tag holds one. Your token goes with every request |
| Saving a Discogs token | `api.discogs.com` | The token, to check it |
| Setting up the engine, on the first launch of each version | `pypi.org`, `files.pythonhosted.org`, and `releases.astral.sh` or `github.com` for Python 3.12 | Download requests only |
| Downloading the models | `essentia.upf.edu` (analysis), `cloud.cp.jku.at` (beats) and `huggingface.co` (stems) | Download requests only |
| A missing beat or stem model is first needed, for a mix, preparing or `crate grids` | `cloud.cp.jku.at` or `huggingface.co` | Download requests only |
| Checking for a new version: once a day unless you untick **Check for a new version once a day** in Setup, and when you ask | `github.com`, served from `release-assets.githubusercontent.com` | A request for `latest.json`, naming the software as `tauri-plugin-updater`. Nothing about your version or library. GitHub sees your IP address and the time |
| **Restart to update** | `github.com`, served from `release-assets.githubusercontent.com` | A download of the new version, about 30 MB |

The [phone remote](../playing/phone-remote.md), when on, answers phones on your own network only and sends nothing over the internet.

Without a Discogs token, or with the lookup off, Crate sends nothing about your library. See [Discogs](../library/discogs.md).

Crate installs only a new version signed with its release key, and only when you choose **Restart to update**. See [Upgrading](upgrading.md#getting-a-new-version). It checks every model file against a checksum it holds, and deletes any that doesn't match.

## Crate's licence

Crate is free software under the [GNU Affero General Public License, version 3 or later](https://github.com/m7kvqbe1/crate/blob/main/LICENSE). You may use, read, change and share it. If you pass it on, or let people use a changed version over a network, you must offer them the source under the same terms. It comes with no warranty.

The source is at [github.com/m7kvqbe1/crate](https://github.com/m7kvqbe1/crate). It's under the AGPL because it builds on [Essentia](https://essentia.upf.edu/), which is too.

## The models

The models aren't part of Crate's code or releases. Crate downloads them into `~/.crate/models`, and each has its own licence.

| Model | Used for | From | Licence |
| --- | --- | --- | --- |
| discogs-effnet-bsdynamic-1, with its voice, mood and danceability heads | Styles, overall sound, moods and where the vocals are | [Essentia models](https://essentia.upf.edu/models.html), Music Technology Group, Universitat Pompeu Fabra | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): non-commercial use only |
| beat_this final0 | Beats and bars, for mixes and beat grids | [beat_this](https://github.com/CPJKU/beat_this), Institute of Computational Perception, JKU Linz | MIT |
| HTDemucs-ft | Taking a vocal out where two would clash | [Demucs](https://github.com/adefossez/demucs), Meta AI | MIT |

### What non-commercial covers

Crate's own licence allows commercial use. The Essentia models' licence doesn't: it allows only use "not primarily intended for or directed towards commercial advantage or monetary compensation". It also requires credit to the authors, as the table gives, and that changed versions be shared under the same licence. Crate doesn't change or pass on the models: each Mac downloads its own copy.

Crate can't work without these models. They sort your crates, find families and roles, and find the vocals for mixes. BPM, key and energy come from Essentia's own algorithms, not the models.

If you want to use Crate for paid work, read the [licence](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode) and decide whether your use fits. The Music Technology Group's [models page](https://essentia.upf.edu/models.html) says a proprietary licence is available on request. [Listening](../library/listening.md) says what each model measures.

## What Crate builds on

[THIRD_PARTY_NOTICES.md](https://github.com/m7kvqbe1/crate/blob/main/THIRD_PARTY_NOTICES.md) has the full list with versions and licences. The main parts:

| Part | Used for | Licence |
| --- | --- | --- |
| [Essentia](https://essentia.upf.edu/) | Analysing audio | AGPL-3.0-only |
| [Demucs](https://github.com/adefossez/demucs), [beat_this](https://github.com/CPJKU/beat_this), ONNX Runtime and PyTorch | Running the models | MIT, and for PyTorch the permissive licences the notices list |
| NumPy, SciPy and scikit-learn | The arithmetic, and sorting tracks into crates | BSD-3-Clause |
| mutagen | Reading tags | GPL-2.0-or-later |
| pedalboard | Audio processing in mixes | GPL-3.0-only |
| [FFmpeg](https://ffmpeg.org/) 8.1.4 with [LAME](https://lame.sourceforge.io/) 3.100, inside the Mac app | Decoding, converting and MP3 encoding | LGPL-2.1-or-later, and LGPL-2.0-or-later for LAME |
| [baken](https://github.com/M-Igashi/baken) 4.20.0, inside the Mac app | Writing USB sticks | MIT |
| [uv](https://github.com/astral-sh/uv), inside the Mac app, and the Python 3.12 it downloads | Setting up the engine | MIT or Apache-2.0, and PSF-2.0 for Python |
| [Tauri](https://tauri.app/) and [Svelte](https://svelte.dev/) | The app and its window | MIT or Apache-2.0, and MIT |
| The IBM VGA font, "WebPlus IBM VGA 8x16" from VileR's [Ultimate Oldschool PC Font Pack](https://int10h.org/oldschool-pc-fonts/) | The text on screen | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |

The Python libraries aren't in the app. It downloads them into `~/Library/Application Support/Crate` on the first launch.

### FFmpeg and LAME source

The app runs FFmpeg and LAME as separate programs, built without any GPL or non-free part of FFmpeg. Each [release on GitHub](https://github.com/m7kvqbe1/crate/releases) carries their exact source beside the DMG. The notices file says how they're built and how to use your own build.

### The licence texts

The full texts are in `Crate.app/Contents/Resources/engine/licences`: Crate's licence, the notices file, and the licences of FFmpeg, LAME, uv, baken and the code built into baken.

## See also

- [What Crate is](../start/what-crate-is.md)
- [Discogs](../library/discogs.md)
- [Listening](../library/listening.md)
- [Uninstalling](uninstalling.md)
