---
title: crate review
summary: Serve the app's interface in your browser.
command: review
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

- `--port 0` takes any free port, and prints which.
- `--stop-with-stdin` is for the Mac app. You don't need it.

## What it does

It serves the app's interface at `http://127.0.0.1:8765/` until you stop it. Open that address on the same Mac; nothing else can reach it. It works on the same library as the other commands.

In a checkout, build the interface once first. This needs Node 24.15 or later:

```console
$ npm --prefix ui ci && npm --prefix ui run build
```

Until then the page reads `Crate's review page hasn't been built yet`.

> [!NOTE]
> The Mac app serves its own copy. If both are open, nothing stops them updating the library at once.

## Examples

```console
$ crate review
$ crate review --port 8900
```

## What it prints

```text
Review page: http://127.0.0.1:8765/  (Ctrl+C to stop)
```

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops the server, and any update, mix or stick write running in the page.

> [!WARNING]
> Stopping a stick write can leave a track half written. Write the stick again before you play from it.

## Errors

- `Port 8765 is in use: choose another with --port`
- `This library was made by a newer Crate. Update Crate to open it.`

## See also

- [The screen](../start/the-screen.md)
- [Getting the command](getting-the-command.md)
- [Updating your library](../library/updating.md)
