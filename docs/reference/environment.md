---
title: Environment variables
summary: Crate reads one environment variable you might set yourself, CRATE_HOME. The rest are set by Crate for its own use, or exist for development and testing.
---

## CRATE_HOME

`CRATE_HOME` names the library folder. Without it, Crate uses `~/.crate`.

```console
$ CRATE_HOME=/Volumes/Work/crate-library uv run crate status
```

Everything in [the library folder](files.md) moves with it: the database, settings, crates, runs, mixes, models, each stick's folder and the Mac app's log. Two things stay where they are: your Discogs token in `~/.config/discogs/token`, and the Mac app's engine in `~/Library/Application Support/Crate`.

> [!NOTE]
> Crate doesn't check that the folder is the one you meant. If the path is mistyped or the folder doesn't exist, Crate makes it and starts a new, empty library there. If `crate status` shows all zeros, check the path before you do anything else.

The Mac app reads `CRATE_HOME` too, and passes it on to its engine. It only sees the variable if it's in the environment the app was started with. An app opened from Finder or the Dock doesn't get the variables you set in your shell, so the app uses `~/.crate` unless you start it from an environment that has `CRATE_HOME` set.

The app and the `crate` command share whichever library folder they're pointed at. Don't run an update or a stick write in both at once.

## CRATE_SORT_HOME

This is the old name for `CRATE_HOME`, from when the library lived in `~/.crate-sort`. Crate no longer takes its library folder from it.

If `CRATE_SORT_HOME` is set and `CRATE_HOME` isn't, the `crate` command stops before doing anything, with a message that ends one of two ways:

- `unset CRATE_SORT_HOME` means it pointed at the old default, `~/.crate-sort`. Unset it. If that folder still holds your library and there's no `~/.crate` yet, Crate moves it to `~/.crate` the next time it runs.
- `set CRATE_HOME instead` means it points at a folder Crate won't move for you. Set `CRATE_HOME` to that folder and unset the old name.

The Mac app's engine stops the same way, so the app can't start while the old name is set on its own. The app still writes its log to `~/.crate/app.log`, and **Open log** on the start-up screen opens it. If your library is still in `~/.crate-sort` waiting to be moved, the log goes in there instead, and moves to `~/.crate` with the rest of the library.

## Set by the Mac app

The Mac app sets these for its engine each time it starts. Anything you set under the same names is replaced, so there's nothing to gain from setting them yourself.

| Variable | Set to | What it does |
| --- | --- | --- |
| `CRATE_BUNDLED_FFMPEG` | `1` | Tells the engine that ffmpeg and baken came with the app. If one goes missing, the message tells you to reinstall Crate, not to install the tool with Homebrew |
| `CRATE_LIBRARIES` | The app's own `lib` folder | Where the engine tells baken to look for the libraries it needs. The engine puts this folder at the front of `DYLD_FALLBACK_LIBRARY_PATH` when it runs baken |
| `PATH` | The app's own `bin` folder, then `/opt/homebrew/bin`, `/usr/local/bin`, `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin` | Makes the engine find the ffmpeg, ffprobe, baken and uv that came with the app before any others |
| `UV_CACHE_DIR` | `~/Library/Application Support/Crate/cache` | Keeps what the engine's set-up downloads inside the app's own folder |
| `UV_PYTHON_INSTALL_DIR` | `~/Library/Application Support/Crate/python` | Keeps the engine's Python there too |
| `UV_PYTHON_PREFERENCE` | `only-managed` | Makes the engine use that Python and no other on your Mac |
| `UV_NO_CONFIG` | `1` | Makes the set-up ignore any uv configuration of your own |
| `PYTHONUNBUFFERED` | `1` | Sends the engine's output to the app line by line, so progress shows as it happens |
| `PYTHONIOENCODING` | `utf-8` | Keeps accented and non-Latin track names readable in that output |

## Set during a library update

When you update the library from the interface, Crate runs each step as a `crate` command of its own and sets two variables for it. They have no use on the command line.

| Variable | Set to | What it does |
| --- | --- | --- |
| `CRATE_PROGRESS` | `1` | Makes the step print lines that start `@progress`, which the interface turns into its progress bars |
| `CRATE_STOP_WITH_STDIN` | `1` | Makes the step stop when the interface that started it goes away, so quitting Crate doesn't leave a step running |

## For development and testing

You don't need any of these to use Crate.

| Variable | What it does |
| --- | --- |
| `CRATE_BAKEN` | The path of the baken program to use, in place of the one found on your `PATH`. If the path isn't a file, Crate carries on as if baken weren't installed |
| `CRATE_BATCH_BYTES` | A whole number of bytes. When a stick write converts tracks in batches, this sets the size of a batch, in place of the size Crate works out from the free space on your Mac |
| `CRATE_PROJECT` | For a Mac app built from a checkout without its own engine: the checkout to run the engine from. Without it, the app uses the checkout it was built in |
| `CRATE_UV` | For the same kind of build: the uv to run the engine with, tried before the usual places |
| `CRATE_SERVER` | For work on the interface: the address of the `crate review` server that the development interface passes its requests to. Without it, `http://127.0.0.1:8765` |

The tests set `CRATE_HOME` to a temporary folder, so they never touch your library.

## See also

- [Where things live](files.md)
- [Getting the command](../commands/getting-the-command.md)
- [crate status](../commands/status.md)
