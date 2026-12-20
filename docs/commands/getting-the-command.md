---
title: Getting the command
summary: The `crate` command is the engine the Mac app runs, typed in Terminal. Today it needs a checkout of the repository and uv, and you run it as `uv run crate`.
---

## What you need

The Mac app doesn't add a `crate` command to Terminal. It keeps its own copy of the engine in `~/Library/Application Support/Crate` and runs that itself. To type commands you need:

- A Mac with Apple silicon.
- A checkout of the [Crate repository](https://github.com/m7kvqbe1/crate).
- [uv](https://docs.astral.sh/uv/), which runs the command and fetches Python 3.12 and the libraries it needs.
- ffmpeg, which Crate uses to read and convert audio. The app comes with its own; the command uses the one on your PATH.
- baken, which writes USB sticks. You only need it for [crate usb](usb.md). The app comes with its own here too.

```console
$ brew install uv ffmpeg
$ brew install M-Igashi/tap/baken
$ git clone https://github.com/m7kvqbe1/crate
$ cd crate
$ uv run crate --help
```

The first `uv run` sets up Python and Crate's libraries inside the checkout, so it is slower than later runs.

[crate review](review.md) also needs Node, to build the interface it serves.

## Run a command

From the checkout, put `uv run` in front:

```console
$ uv run crate status
```

From any other folder, tell uv where the checkout is:

```console
$ uv run --project ~/crate crate status
```

The other pages in this section write `crate` for short. Type `uv run crate` in its place.

> [!TIP]
> To type `crate` as these pages show it, add an alias to your shell's start-up file, such as `alias crate='uv run --project ~/crate crate'`.

## The commands

`crate --help` lists every command with a line on each. `crate <command> --help` shows one command's options.

| Command | What it does |
| --- | --- |
| [crate all](all.md) | Scan, look up, analyse, cluster and export in one go |
| [crate scan](scan.md) | Find the tracks in your music folders |
| [crate discogs](discogs.md) | Look up Discogs genres and styles for each release |
| [crate analyse](analyse.md) | Analyse BPM, key, energy, style predictions and embeddings |
| [crate cluster](cluster.md) | Build the crates, and the tempo and role playlists |
| [crate review](review.md) | Serve Crate's interface in the browser |
| [crate export](export.md) | Write the playlists to `rekordbox.xml` |
| [crate usb](usb.md) | Export the playlists and their audio to a USB stick for Pioneer CDJ and XDJ players |
| [crate next](next.md) | Suggest tracks to mix into after a given track |
| [crate mix](mix.md) | Make a DJ mix from one dance family or a saved run |
| [crate mixes](mixes.md) | List the mixes made so far |
| [crate prepare](prepare.md) | Analyse a family's beat grids and structure ahead of mixing |
| [crate grids](grids.md) | Find the beat grid of every track in your playlists, for the decks |
| [crate status](status.md) | Show what has been scanned, looked up and analysed |

## One library, shared with the app

The command and the app work on the same library, in `~/.crate`. Crates you edit in the app are kept when `crate cluster` runs, a mix made with `crate mix` shows up in the Mixes tab, and a stick written with `crate usb` is remembered by the USB tab.

Two things are set in the app, not on the command line:

- **Music folders.** `crate scan` looks in the folders chosen in the Library tab, under **Music folders**. There is no option to name them.
- **The Discogs token.** `crate discogs` reads it from `~/.config/discogs/token`, where the app saves it. [Discogs](../library/discogs.md) has more.

> [!NOTE]
> Nothing stops the app and the command from changing the library at the same moment. Don't run `crate scan`, `crate discogs`, `crate analyse`, `crate cluster` or `crate all` while the app is updating, and don't start an update in the app while one of them runs. Writing a stick is guarded: a second write to the same stick is turned down with `another export to this stick is already running`.

## Use another library

Set `CRATE_HOME` to keep a library somewhere other than `~/.crate`:

```console
$ CRATE_HOME=~/crate-test crate status
```

Crate makes the folder if it isn't there, so a mistyped path gives you a new, empty library. If `crate status` shows all zeros when you expected tracks, check the path. The Discogs token stays in `~/.config/discogs/token` whichever library you use. [Environment variables](../reference/environment.md) lists the rest.

## An older library in ~/.crate-sort

Crate used to keep its library in `~/.crate-sort`. If that folder is there, `~/.crate` isn't, and `CRATE_HOME` isn't set, the next command renames it and says so before it does anything else:

```text
Moved your library from ~/.crate-sort to /Users/you/.crate
```

The old `CRATE_SORT_HOME` variable is no longer read. While it is set and `CRATE_HOME` isn't, every command stops with one of these:

```text
CRATE_SORT_HOME is set to /Users/you/.crate-sort, the old default, but Crate now keeps its library in ~/.crate and moves ~/.crate-sort there itself: unset CRATE_SORT_HOME
CRATE_SORT_HOME is set to /Volumes/Music/crate, but Crate now reads its library folder from CRATE_HOME: set CRATE_HOME instead
```

The first means the variable only named the old default, so removing it is enough. The second means it named a folder of your own: set `CRATE_HOME` to that folder.

## When a command fails

- A problem Crate knows about ends the command with a plain message and exit status 1, such as `Couldn't export:` followed by each reason, or `Couldn't make the mix:` and why. Each command's page lists its own.
- A mistyped option prints the command's usage and what was wrong, with exit status 2.
- Once a command has started, <kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once, with exit status 130 and no error trace. `crate review` stops its server cleanly instead, and `crate usb` and `crate grids` first finish what they are part way through, as their pages say.
- Anything Crate didn't expect ends in a Python error trace. Its last line says what went wrong.

A command that opens your library stops with this line when a newer version of Crate has upgraded it. Bring the checkout up to date with `git pull` and run the command again:

```text
This library was made by a newer Crate. Update Crate to open it.
```

`crate status` tells you when ffmpeg is missing, and `crate usb` when baken is:

```text
Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg
Crate needs baken to write USB sticks. Install it with Homebrew: brew install M-Igashi/tap/baken
```

## See also

- [Recipes](recipes.md)
- [Using Crate with an agent](agents.md)
- [Environment variables](../reference/environment.md)
- [Where things live](../reference/files.md)
- [Install](../start/install.md)
