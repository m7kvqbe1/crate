---
title: crate discogs
summary: Look up Discogs genres and styles for each release.
command: discogs
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

Each release is looked up once. `--retry-missing` tries the misses again.

## What it does

It searches Discogs for each new release [crate scan](scan.md) found, and saves the genres and styles as each answer comes in.

It runs even when the lookup is off in the app. It reads your token from `~/.config/discogs/token`; without one it looks nothing up, and crates are still built from the audio. See [Discogs](../library/discogs.md).

It keeps within Discogs' rate limit and waits when asked.

## Examples

```console
$ crate discogs
$ crate discogs --retry-missing
```

## What it prints

A line for each release, then a summary:

```text
[1/48] Example Artist - Example EP: Deep House, Tech House
[2/48] Another Artist - Another Record: no match
…
Looked up 48 releases: 40 found on Discogs
```

When Discogs is busy it says how long it's waiting, and tries each request five times.

| Summary starts | Exit status |
| --- | --- |
| `Looked up 48 releases` | 0 |
| `No new releases to look up` | 0 |
| `No Discogs token yet` | 3 |
| `Discogs turned down your token` | 3 |
| `Couldn't reach Discogs` | 3 |
| `Looked up 12 of 48 releases before Discogs turned down your token` | 3 |
| `Looked up 12 of 48 releases before Discogs stopped answering` | 3 |

Status 3 means some releases weren't looked up. Answers so far are kept; run it again to carry on. An update in the app carries on past all of these.

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once. Run it again to carry on.

## See also

- [Discogs](../library/discogs.md)
- [crate scan](scan.md)
- [crate status](status.md)
- [crate cluster](cluster.md)
