# Install and your library

Download the Crate DMG from the [latest release](https://github.com/m7kvqbe1/crate/releases/latest), open it and drag Crate into Applications. You need a Mac with Apple silicon and macOS 15 or later. Crate comes with its own ffmpeg and baken, so there's nothing else to install.

Crate isn't notarised by Apple, so macOS won't open it the first time: click **Open Anyway** in System Settings › Privacy & Security, then open Crate again. If macOS still refuses, or blocks part of Crate while it sets up, run `xattr -dr com.apple.quarantine "/Applications/Crate.app"` in Terminal and try again.

The first launch downloads Crate's engine (Python and the audio analysis libraries, about 1 GB) into `~/Library/Application Support/Crate`, which takes a few minutes. Crate then asks for your music folders, a Discogs token (optional, but the crates come out sharper with it) and the analysis models, and builds your crates. Later launches start straight away, and a new version only downloads what changed.

Your library (the database, playlists, settings, mixes, models and the app's log) lives in `~/.crate`. Crate keeps your last 10 saves of crate edits and runs in `~/.crate/backups`, and puts the newest good one back if either file is ever damaged. Before a new version of Crate changes the database, it saves a copy next to it as `state.db.bak-v1` (numbered by the version it came from). Once a newer Crate has upgraded the database, older versions won't open it, so update Crate rather than going back.
