---
title: crate discogs
summary: Look up Discogs genres and styles for each release.
command: discogs
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

Without `--retry-missing`, a release is looked up once and not again, whether or not Discogs had it. With it, the releases that had no match are tried again, along with any new ones.

## What it does

It takes each release that [crate scan](scan.md) found and hasn't been looked up yet, searches Discogs for it, and saves the genres and styles that come back. Each release is saved as soon as it is answered.

It runs whether or not the Discogs lookup is turned on in the app. It needs your Discogs token, which it reads from `~/.config/discogs/token`. Without one it looks nothing up and says so. The crates are still built, from what Crate hears in the audio. [Discogs](../library/discogs.md) explains how to get a token and what the styles add.

Crate spaces its requests to stay inside the limit Discogs sets, and waits when Discogs asks it to.

## Examples

Look up the releases added since last time:

```console
$ crate discogs
```

Try again for the releases Discogs didn't have, for instance after fixing their tags:

```console
$ crate discogs --retry-missing
```

## What it prints

A line for each release as it is answered, with the styles Discogs gave or `no match`:

```text
[1/48] Example Artist - Example EP: Deep House, Tech House
[2/48] Another Artist - Another Record: no match
```

When Discogs is busy or doesn't answer, Crate says how long it is waiting. It tries each request five times, waiting longer each time:

```text
Discogs asked Crate to slow down, so waiting 15 s
Discogs isn't answering, so trying again in 5 s
```

Then one line that sums it up:

| Line | When |
| --- | --- |
| `Looked up 48 releases: 40 found on Discogs` | It went through every waiting release |
| `No new releases to look up` | Every release has been looked up already |
| `No Discogs token yet, so 48 releases weren't looked up` | There is no token saved |
| `Discogs turned down your token, so 48 releases weren't looked up` | Discogs refused the token before any release was looked up |
| `Couldn't reach Discogs, so 48 releases weren't looked up` | Discogs didn't answer, after five tries, before any release was looked up |
| `Looked up 12 of 48 releases before Discogs turned down your token: 10 found` | Discogs refused the token part way through |
| `Looked up 12 of 48 releases before Discogs stopped answering: 10 found` | Discogs stopped answering part way through |

The first two end with exit status 0. The others leave releases that weren't looked up, and end with exit status 3. An update in the app carries on past all of them. After a refusal or an outage, the releases already looked up are kept, and running it again carries on with the rest.

## Stopping it

<kbd>Ctrl</kbd>+<kbd>C</kbd> stops it at once. Every release answered so far is saved. Run it again to carry on.

## See also

- [Discogs](../library/discogs.md)
- [crate scan](scan.md)
- [crate status](status.md)
- [crate cluster](cluster.md)
