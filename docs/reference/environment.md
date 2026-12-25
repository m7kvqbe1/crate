---
title: Environment variables
summary: CRATE_HOME and CRATE_REMOTE_PORT are the only ones you might set. The rest are for Crate's own use or for development.
---

## CRATE_HOME

The library folder. Default: `~/.crate`.

```console
$ CRATE_HOME=/Volumes/Work/crate-library uv run crate status
```

Everything in [the library folder](files.md) moves with it. The Discogs token and the Mac app's engine stay put.

> [!NOTE]
> A mistyped path gets a new, empty library. If `crate status` shows all zeros, check the path.

The Mac app reads it only if started from an environment that sets it. Opened from Finder or the Dock, it uses `~/.crate`.

Don't run an update or a stick write in the app and the command at once.

## CRATE_REMOTE_PORT

The port the [phone remote](../playing/phone-remote.md) listens on. Default: `7275`. Set it if another app already uses that port.

```console
$ CRATE_REMOTE_PORT=7276 uv run crate review
```

As with `CRATE_HOME`, the Mac app reads it only if started from an environment that sets it.

## CRATE_SORT_HOME

The old name for `CRATE_HOME`, no longer used. If it's set without `CRATE_HOME`, the `crate` command and the Mac app's engine refuse to start, ending their message with one of:

- `unset CRATE_SORT_HOME`: it pointed at `~/.crate-sort`. Unset it, and Crate moves that library to `~/.crate` if there's none there yet.
- `set CRATE_HOME instead`: set `CRATE_HOME` to that folder and unset the old name.

The app still logs to `~/.crate/app.log`, or to `~/.crate-sort/app.log` if the library hasn't moved yet. **Open log** opens it.

## Set by the Mac app

The app sets these for its engine on every start, replacing your own values.

| Variable | Set to | Effect |
| --- | --- | --- |
| `CRATE_BUNDLED_FFMPEG` | `1` | Missing ffmpeg or baken means reinstall Crate, not Homebrew |
| `CRATE_LIBRARIES` | The app's `lib` folder | Put first in `DYLD_FALLBACK_LIBRARY_PATH` for baken |
| `PATH` | The app's `bin`, then `/opt/homebrew/bin`, `/usr/local/bin`, `/usr/bin`, `/bin`, `/usr/sbin`, `/sbin` | The app's own ffmpeg, ffprobe, baken and uv come first |
| `UV_CACHE_DIR` | `~/Library/Application Support/Crate/cache` | Keeps set-up downloads in the app's folder |
| `UV_PYTHON_INSTALL_DIR` | `~/Library/Application Support/Crate/python` | Keeps the engine's Python there |
| `UV_PYTHON_PREFERENCE` | `only-managed` | Uses only that Python |
| `UV_NO_CONFIG` | `1` | Ignores your uv configuration |
| `PYTHONUNBUFFERED` | `1` | Shows progress as it happens |
| `PYTHONIOENCODING` | `utf-8` | Keeps non-Latin track names readable |

## Set during a library update

Set for each step the interface runs. No use on the command line.

| Variable | Set to | Effect |
| --- | --- | --- |
| `CRATE_PROGRESS` | `1` | Prints `@progress` lines for the progress bars |
| `CRATE_STOP_WITH_STDIN` | `1` | Stops the step when the interface goes away |

## For development and testing

| Variable | Effect |
| --- | --- |
| `CRATE_BAKEN` | Path to baken, in place of the one on `PATH`. Not a file: treated as not installed |
| `CRATE_BATCH_BYTES` | Batch size in bytes for converting tracks during a stick write. Default: worked out from free space |
| `CRATE_PROJECT` | For an app built from a checkout without an engine: the checkout to run. Default: the one it was built in |
| `CRATE_UV` | For the same build: the uv to try first |
| `CRATE_SERVER` | The `crate review` server the development interface uses. Default: `http://127.0.0.1:8765` |

Tests set `CRATE_HOME` to a temporary folder.

## See also

- [Where things live](files.md)
- [Getting the command](../commands/getting-the-command.md)
- [crate status](../commands/status.md)
