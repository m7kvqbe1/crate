---
title: crate status
summary: Show what has been scanned, looked up and analysed.
command: status
---

## Usage

<!-- crate:usage -->

## Options

<!-- crate:options -->

## What it does

It counts what's in your library. It's quick, so run it first when something looks wrong. With no library yet, it makes an empty one and shows zeros.

## Examples

```console
$ crate status
$ CRATE_HOME=~/crate-test crate status
```

## What it prints

```text
                tracks: 4565
              releases: 2210
  releases with styles: 1904
              analysed: 4551
       analysis errors: 14
```

| Count | Changed by |
| --- | --- |
| `tracks`, `releases` | [crate scan](scan.md) |
| `releases with styles` | [crate discogs](discogs.md) |
| `analysed`, `analysis errors` | [crate analyse](analyse.md) |

`tracks` includes tracks in a music folder that isn't there right now.

| If | Run |
| --- | --- |
| `analysed` plus `analysis errors` is below `tracks` | `crate analyse` |
| `analysis errors` is above zero | `crate analyse --retry-errors` |
| `releases with styles` is well below `releases` | Check your Discogs token, then `crate discogs --retry-missing` |

Without ffmpeg or ffprobe on your PATH, it adds `Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg`.

## See also

- [Recipes](recipes.md)
- [Troubleshooting](../help/troubleshooting.md)
- [Getting the command](getting-the-command.md)
