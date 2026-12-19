---
title: crate review
summary: Serve Crate's interface, the one the Mac app shows, so you can review and edit playlists in the browser.
command: review
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

- `--port 0` takes any free port. The address the command prints shows which.
- `--stop-with-stdin` is there for the Mac app, which starts its own `crate review --port 0 --stop-with-stdin` and stops it by quitting. You don't need it in Terminal.

## What it does

It serves Crate's interface at `http://127.0.0.1:8765/` and keeps running until you stop it. Open that address in a browser on the same Mac. Nothing outside your Mac can reach it, and the command doesn't open the browser for you.

The page is the app's interface: the same tabs and player, and the same windows for updating the library, making mixes and writing sticks. It works on the same library as the other commands.

In a checkout, build the interface once before you use it. This needs Node 24.15 or later (`brew install node`):

```console
$ npm --prefix ui ci && npm --prefix ui run build
```

Until then the page reads `Crate's review page hasn't been built yet` and shows that same line to run.

> [!NOTE]
> The Mac app serves its own copy of the interface on another port. If both are open, they share one library, and nothing stops them from updating it at the same moment.

## Examples

Serve the interface, then open `http://127.0.0.1:8765/`:

```console
$ crate review
```

Use another port when 8765 is taken:

```console
$ crate review --port 8900
```

## What it prints

One line when it is ready:

```text
Review page: http://127.0.0.1:8765/  (Ctrl+C to stop)
```

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops the server cleanly. If an update, a mix or a stick write is running in the page at the time, it is stopped too, and the command says which:

```text
Stopping the pipeline…
Stopping the mix being made…
Stopping the stick being written, once the tracks already converting finish…
```

> [!WARNING]
> Stopping while a stick is being written can leave a track on it half written. Write the stick again before you play from it.

## Errors

- If the port is in use, the command ends with a Python error trace whose last line says `Address already in use`. Choose another with `--port`.
- If the library was made by a newer Crate, it stops before serving anything, with `This library was made by a newer Crate. Update Crate to open it.`

## See also

- [The screen](../start/the-screen.md)
- [Getting the command](getting-the-command.md)
- [Updating your library](../library/updating.md)
