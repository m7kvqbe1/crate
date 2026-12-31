---
name: crate
description: Drive Crate from its `crate` command line - build and update crates from a music library, export them to rekordbox or a Pioneer USB stick, make DJ mixes and work out what's wrong when something fails. Use when asked to sort music into crates, refresh the library after new music, write a rekordbox XML or a USB stick, suggest what to play next, make a mix, or diagnose Crate.
---

# Crate

Crate listens to a music library and sorts it into crates of tracks that sound alike, plus Tempo and Roles playlists, then takes them to rekordbox or straight onto a USB stick for Pioneer CDJ and XDJ players. It can also make beatmatched DJ mixes from the library. It's a Mac app, and the same engine is the `crate` command (run as `uv run crate` from a checkout of this repo).

## Where things live

Everything is in the library folder, `~/.crate`, unless `CRATE_HOME` points somewhere else.

| What | Where |
| --- | --- |
| Database | `state.db` (SQLite): tracks, releases, Discogs styles, analysis |
| Settings | `settings.json`: the music folders (`roots`) and the app's preferences |
| Playlists | `playlists.json`: crates, Tempo and Roles playlists from the last `crate cluster` |
| The user's crate edits | `curated.json`: renamed, merged and reshuffled crates, kept when clustering again |
| Runs | `runs.json`: saved runs (tracklists built from "what goes next" or marked tracks, saved from a mix, or `crate mix --save-run`) |
| Backups | `backups/`: the last 10 saves of `curated.json` and `runs.json`, put back automatically if either is damaged |
| rekordbox library | `rekordbox.xml` |
| Mixes | `mixes/<date>-<time>-<name>/`: `mix.json`, `tracklist.txt`, and once rendered `mix.mp3` and `mix.cue` |
| USB sticks | `device/<volume id>/`: what Crate wrote to that stick (`sent.json`), the library handed to baken for the last write (`collection.xml`) and for the last check (`preview.xml`), working space emptied as a write goes (`aiff/` for converted tracks, `analysis/` for reused waveforms), `lock`, which stops two writes to one stick at once, and `backups/` with the newest 10 libraries it replaced there, plus the newest that holds rekordbox's own copy. A stick an older Crate wrote may also have `manifest.json`, which Crate reads but no longer writes. `device/last.json` records the last write. A stick with no volume ID, or a `--stage` folder, gets `device/folder-<hash>/` |
| Models | `models/`: the analysis and mixing models. The app's Download the models fetches them all; a step downloads any that's missing when it needs it |
| Audition clips | `snippets/` (a cache) |
| Log | `app.log` (then `app.log.1`), written by the Mac app. The command line prints to the terminal instead |
| Discogs token | `~/.config/discogs/token`, saved by the app's Library tab or Welcome screen (under Discogs) or written there by the user. Never read or print it |
| The Mac app's engine | `~/Library/Application Support/Crate` (its own Python and `crate`, which the app runs as `crate review`) |
| New versions | Only a Mac app built with Crate's release key can check GitHub for a new version and install it. It checks when the user chooses **Crate › Check for New Version…**, and once a day by itself unless the user turns that off in Setup (`"newVersions": false` in `settings.json`; a missing key means on, and `newVersionChecked` is the last time). It installs only after **Restart to update**, never during a stick write, mix or library update. The `crate` command never checks. Leave the setting to the user |
| Review page | `crate review` serves the interface at `http://127.0.0.1:8765`. It's the user's; the Mac app runs its own on another port |

## Commands

None of the commands print JSON. Each prints a line or two of plain text when it finishes; read that, then `crate status` to check. Progress goes to the terminal as it works.

| Command | Does |
| --- | --- |
| `crate status` | Counts: tracks, releases, releases with styles, analysed, analysis errors. Quick. Creates an empty library if the folder doesn't exist |
| `crate scan` | Finds tracks in the music folders and notices removed ones. Reads every file's tags each run |
| `crate discogs [--retry-missing]` | Looks up genres and styles per release; needs the token. Crate spaces its requests to stay inside the limit Discogs reports: about 48 a minute at the usual 60, and a release can take several |
| `crate analyse [--workers N] [--limit N] [--retry-errors]` | BPM, key, energy, style and embeddings for new or changed tracks. The long step: it prints `~N min left` every ten tracks (about half an hour for 4,000 tracks on a 10-core Mac) |
| `crate cluster` | Rebuilds crates, Tempo and Roles playlists, keeping the user's crate edits |
| `crate export` | Writes `rekordbox.xml` |
| `crate all` | `scan`, `discogs`, `analyse`, `cluster`, `export` in turn, printing `== <step>` before each; skips `discogs` unless the lookup is on (`"discogs": true` in `settings.json`) |
| `crate usb TARGET` / `crate usb --stage DIR` | Writes the playlists and audio to a stick, or the same layout into a plain folder. Flags: `--dry-run`, `--format aiff\|mp3`, `--workers N`, `--prune`. `--backups` lists the libraries kept for that stick; `--restore [TIME]` puts the newest (or the one at TIME) back |
| `crate next WORDS… [--count N]` | Tracks that mix well after the best match for the words, with score, key move, tempo shift and energy |
| `crate mix [options]` | Makes a mix (below). Long-running |
| `crate mixes` | Lists mixes: date, name, length, tracks, whether it may clip, and id |
| `crate prepare [--family F] [--limit N]` | Analyses beat grids and structure ahead of mixing; also gives USB exports their beat grids |
| `crate grids [--workers N]` | Finds the beat grid of every playlisted track that has none, so every track on a stick or in rekordbox.xml gets one. Hours for a big library: on an M1 Pro, with the default of a third of the cores (3 workers), it estimated 3 hours for 5,500 tracks, and it prints its pace every ten tracks. Ctrl-C finishes the tracks in progress; run it again to carry on |
| `crate review [--port N]` | Serves the interface until stopped. Interactive and for the user |

`crate mix` options: `--family F` (one the library has at least 40 tracks of: House, Techno, "Electro & Breaks", "Drum & Bass", Trance, "Hard Dance", "Funk & Soul" or "Hip-Hop & R&B"; default the start track's, else House, else the biggest), `--minutes N` (60), `--arc journey|rise|peak|warm-up|closing|flat`, `--start WORDS…` or `--run NAME` (not both), `--seed N`, `--name NAME`, `--plan-only`, `--preview`, `--no-stems`, `--loudness LUFS` (-14), `--save-run`.

## How it fits together

`scan` → `discogs` (optional, off unless turned on) → `analyse` → `cluster` → `export` for rekordbox, or `usb` for a stick. The app runs the same five steps when it builds or updates the library, and nothing stops two runs at once: if the Mac app is open, ask whether an Update or stick write is in progress before running `scan`, `discogs`, `analyse`, `cluster` or `all`, and don't run them alongside it.

- Every step is incremental: scan only picks up changes, discogs and analyse only do new releases and tracks, and new tracks join the closest crate without undoing the user's edits. Running `crate all` again is cheap when nothing changed.
- Clustering makes the crates and two kinds of playlist: Tempo (a playlist for each tempo band, in key order; Crate › Tempo in rekordbox) and Roles (warm-up, peak time and closing for each dance family with at least 40 tracks).
- `usb` reads `playlists.json` and `runs.json`, so cluster first. It's incremental too: unchanged files are kept, and a stopped export carries on when run again.
- `mix` analyses the tracks it picks (beat grids, structure, vocals), then plans and renders. `prepare` does that analysis ahead of time.

## Playbooks

**First run**
1. `crate status`. All zeros means a new library, but if `CRATE_HOME` is set, check the path first: a mistyped one makes a new empty library.
2. The music folders are chosen on the app's Library tab (Welcome to Crate on first launch), under Music folders; there's no command-line flag. If `crate scan` says `Found 0 tracks`, ask the user to choose them there.
3. If the user wants Discogs styles, they add the token in the same place, under Discogs; saving it ticks **Look up styles on Discogs**, which the app's updates and `crate all` follow. Without it `discogs` says `No Discogs token yet` and the rest still works.
4. `crate all` in a background shell. Tell the user it may take a while and report the final lines.

**After new music**: `crate all`, then report what changed (new tracks found, analysed, crates). If they use a stick, offer to update it.

**rekordbox**: `crate export` (or `crate all`), then the user imports `<library folder>/rekordbox.xml` in rekordbox; https://cratemix.app/docs/decks/rekordbox.html has the steps. They import again after each export.

**Writing a USB stick**
1. Ask which stick, and get the user's go-ahead for that one. Sticks are mounted at `/Volumes/<NAME>`, for example `/Volumes/MYSTICK`; the target must be the root of the volume.
2. `crate usb /Volumes/MYSTICK --dry-run`. It writes nothing and shows how much will be copied, transcoded, kept and removed, the space needed, warnings, and a `Would refuse:` section. It ends with exit status 1 when there is anything to refuse. Read it back to the user.
3. Fix refusals rather than forcing them: rekordbox running (quit it; it rewrites any library it can see), not the root of the volume, a file system other than FAT32 or FAT16 (HFS+ and exFAT are refused), read-only, not enough space, or removing more than a tenth of the tracks (only add `--prune` if the user agrees to the removals it lists). A partition that isn't MBR FAT32 (type 0x0C) only gets a warning.
4. When they say go, `crate usb /Volumes/MYSTICK` (same flags as the dry run). Ctrl-C stops the write once the tracks already converting finish; run the same command again before playing from the stick.
5. Check the last lines: `Exported N tracks …` and any `Warnings:`. Crate checks the library it built before writing it. Then run the same dry run again: it should show copy 0, convert 0, remove 0 and no `Would refuse:`. Remind the user to eject the stick in the Finder. If they need an earlier library back, `crate usb /Volumes/MYSTICK --backups` lists the copies and `--restore [TIME]` puts one back, only with their go-ahead for that stick. A restore backs up the current library first and leaves rekordbox's OneLibrary copy on the Mac.

**Making a mix**
1. `crate mixes` to see what exists. To open on a track, `crate next <words>` confirms what the words match.
2. Try `crate mix --plan-only …` first: it prints the tracklist and transitions without rendering. It's quick once the tracks are prepared (`crate prepare --family …`); otherwise it analyses each new pick first. Each plan is saved and listed in `crate mixes` as `plan only`. For example `crate mix --family Techno --minutes 45 --arc rise --start example artist example track --plan-only`.
3. Run it again without `--plan-only` to render. It prints the tracklist, the check's notes on each transition and the folder it saved to. Another `--seed` gives a different mix from the same settings.

**Something's wrong**
- `crate status`: `analysis errors` above zero → `crate analyse --retry-errors`; `releases with styles` well below `releases` → `crate discogs --retry-missing` (after checking the token is set, without reading it).
- Commands exit with a plain reason, for example `Couldn't export:` followed by each problem, or `Couldn't make the mix: …`. Report it as it is.
- `crate discogs` ends with exit status 3 when it left releases not looked up (no token, token turned down, Discogs not answering); its last line says which.
- For the app, read the end of `app.log`: `shell` lines are the app, `server` lines the engine.
- ffmpeg is needed for auditioning, analysis and USB transcoding. The app comes with its own; the `crate` command uses the one on PATH, and `crate status` says if it's missing (`brew install ffmpeg`). baken writes USB sticks: the app comes with its own too; the `crate` command needs `brew install M-Igashi/tap/baken`.

## Safety

- Never write to, eject or restore a USB stick unless the user has said so for that stick in this conversation. A dry run first, every time.
- Never delete, move, rename or retag the user's music. Crate only reads it.
- Never edit files in the library folder by hand. Use the commands, or ask the user to change things in the app.
- When experimenting, work on a fresh clone each time: `home="$(mktemp -d)/home"; cp -cR ~/.crate "$home"` (a real copy, not a symlink), then `CRATE_HOME="$home" uv run crate …`. The clone still shares the token and the music folders, so `discogs` still goes online. For USB, use `--stage` with a temporary folder.
- Don't ask for the Discogs token or print it. The user enters it on the app's Library tab, under Discogs.
- The review page is the user's interface. Don't drive it or start a second one on their port; stick to the command line.
