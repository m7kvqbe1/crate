---
title: Getting the command
summary: The `crate` command is the app's engine in Terminal. It needs a checkout of the repository and uv.
---

## What you need

The Mac app doesn't add a `crate` command to Terminal. You need:

- A Mac with Apple silicon.
- A checkout of the [Crate repository](https://github.com/m7kvqbe1/crate).
- [uv](https://docs.astral.sh/uv/), which fetches Python 3.12 and Crate's libraries.
- ffmpeg on your PATH.
- baken, for [crate usb](usb.md) only.
- Node, for [crate review](review.md) only.

```console
$ brew install uv ffmpeg
$ brew install M-Igashi/tap/baken
$ git clone https://github.com/m7kvqbe1/crate
$ cd crate
$ uv run crate --help
```

The first `uv run` sets things up, so it is slower.

## Run a command

In the checkout:

```console
$ uv run crate status
```

From any other folder:

```console
$ uv run --project ~/crate crate status
```

These pages write `crate` for short.

> [!TIP]
> Add `alias crate='uv run --project ~/crate crate'` to your shell's start-up file to type `crate` on its own.

## The commands

`crate --help` lists them. `crate <command> --help` shows one command's options.

| Command | What it does |
| --- | --- |
| [crate all](all.md) | Scan, look up, analyse, cluster and export in one go |
| [crate scan](scan.md) | Find the tracks in your music folders |
| [crate discogs](discogs.md) | Look up Discogs genres and styles for each release |
| [crate analyse](analyse.md) | Analyse BPM, key, energy, styles and embeddings |
| [crate cluster](cluster.md) | Build the crates, tempo and role playlists |
| [crate review](review.md) | Serve Crate's interface in the browser |
| [crate export](export.md) | Write the playlists to `rekordbox.xml` |
| [crate usb](usb.md) | Write the playlists and audio to a USB stick |
| [crate next](next.md) | Suggest tracks to mix into after a given track |
| [crate mix](mix.md) | Make a DJ mix from a dance family or a saved run |
| [crate mixes](mixes.md) | List the mixes made so far |
| [crate prepare](prepare.md) | Analyse a family's beat grids and structure ahead of mixing |
| [crate grids](grids.md) | Find the beat grid of every track in your playlists |
| [crate status](status.md) | Show what has been scanned, looked up and analysed |

## One library, shared with the app

The command and the app share the library in `~/.crate`. Crate edits, mixes and sticks show up in both.

Two things are set only in the app's Library tab:

- **Music folders**, which `crate scan` reads.
- **The Discogs token**, saved to `~/.config/discogs/token`. See [Discogs](../library/discogs.md).

> [!NOTE]
> Don't run `crate scan`, `discogs`, `analyse`, `cluster` or `all` while the app is updating, or the other way round. Nothing stops both changing the library at once.

## Use another library

```console
$ CRATE_HOME=~/crate-test crate status
```

Crate makes the folder if it's missing, so a typo gives you a new, empty library. The Discogs token stays where it is. See [Environment variables](../reference/environment.md).

## An older library in ~/.crate-sort

If `~/.crate-sort` exists, `~/.crate` doesn't, and `CRATE_HOME` isn't set, the next command moves it:

```text
Moved your library from ~/.crate-sort to /Users/you/.crate
```

`CRATE_SORT_HOME` is no longer read. While it is set and `CRATE_HOME` isn't, every command stops and tells you to unset it, or to set `CRATE_HOME` to that folder instead.

## When a command fails

| What happens | Exit status |
| --- | --- |
| A problem Crate knows about: a plain message, such as `Couldn't export:` and each reason | 1 |
| A mistyped option: the usage and what was wrong | 2 |
| <kbd>Ctrl</kbd>+<kbd>C</kbd> | 130 |

Anything else ends in a Python error trace. Its last line says what went wrong.

`crate review`, `crate usb` and `crate grids` stop more gently on <kbd>Ctrl</kbd>+<kbd>C</kbd>: see their pages.

`This library was made by a newer Crate. Update Crate to open it.` means you need to `git pull` in the checkout.

## See also

- [Recipes](recipes.md)
- [Using Crate with an agent](agents.md)
- [Environment variables](../reference/environment.md)
- [Where things live](../reference/files.md)
- [Install](../start/install.md)
