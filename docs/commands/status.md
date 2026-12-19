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

It counts what is in your library and prints five numbers. It is quick, and it is the first thing to run when you want to know where a build has got to or whether something went wrong.

If there is no library yet, it makes an empty one and shows all zeros. If you set `CRATE_HOME` and see zeros you didn't expect, check the path.

## Examples

See where the library stands:

```console
$ crate status
```

Look at another library:

```console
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

| Count | What it is | Changed by |
| --- | --- | --- |
| `tracks` | Tracks in the library, including ones in a music folder that isn't there right now | [crate scan](scan.md) |
| `releases` | The releases those tracks were grouped into | [crate scan](scan.md) |
| `releases with styles` | Releases that Discogs gave at least one style for | [crate discogs](discogs.md) |
| `analysed` | Tracks that have been analysed | [crate analyse](analyse.md) |
| `analysis errors` | Tracks whose analysis failed | [crate analyse](analyse.md) |

What the numbers tell you:

- `analysed` and `analysis errors` together fall short of `tracks`: some tracks haven't been analysed yet. Run `crate analyse`.
- `analysis errors` is above zero: run `crate analyse --retry-errors` to try those tracks again.
- `releases with styles` is well below `releases`: check your Discogs token is saved, then run `crate discogs --retry-missing`. Releases that Discogs doesn't have, or has no styles for, keep the two apart.

When ffmpeg or ffprobe isn't on your PATH, one more line follows the counts:

```text
Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg
```

## See also

- [Recipes](recipes.md)
- [Troubleshooting](../help/troubleshooting.md)
- [Getting the command](getting-the-command.md)
