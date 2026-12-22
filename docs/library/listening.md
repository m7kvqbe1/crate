---
title: How Crate listens
summary: The Analyse step measures each track on your Mac. Those measurements drive your crates, playlists, suggestions and mixes.
---

## What it measures

| Measure | What it is |
| --- | --- |
| Tempo | BPM |
| Key | In Camelot notation: `8A` is A minor, `8B` is C major |
| Energy | Loudness, danceability and busyness, ranked against the rest of your library, so it shifts a little as your library grows |
| Styles | How strongly the track sounds like each Discogs style |
| Sound | A fingerprint of the overall sound, used to group crates and spot duplicates |
| Mood | Party, aggressive, relaxed, happy, sad and danceable. Drives the [Roles](../crates/tempo-and-roles.md) playlists |
| Vocals | Voice or instrumental |
| Length | How long it runs |

## Where you see it

The track list shows BPM, Camelot key, an eight-block energy meter and style tags. Hold the pointer over a tag to see where it came from: `From Discogs`, `From the genre tag` or `Heard in the audio`.

![A crate's tracks, with columns for artist, title, BPM, key, an energy meter and styles](../img/track-list-analysis.png "What Crate measured, in the track list")

## How a track is analysed

- Once, and again only when the file changes.
- The first 20 minutes at most.
- Not at all under 10 seconds, and given up after 10 minutes.
- Several at once, on all your Mac's cores but two.

Analysis only reads your files, and no audio leaves your Mac. Failed tracks aren't retried: see [File formats](formats.md#try-failed-tracks-again).

## The analysis models

Styles, sound, mood and vocals come from eight Essentia models by the Music Technology Group at Universitat Pompeu Fabra. Crate downloads them from `essentia.upf.edu` into `~/.crate/models`. Tempo, key, loudness and length need no model.

### Download them

On the **Library** tab, under **Models**, press <kbd>D</kbd> or choose **Download the models**.

| The line reads | Meaning |
| --- | --- |
| `10 of 10 models missing` | Not downloaded yet |
| `Downloading 1 of 10: discogs-effnet-bsdynamic-1` | Downloading |
| `√ Ready` | All there |
| `The download failed:` and a reason | Choose **Download the models** again. It carries on from the last whole model |

You only need to do this once. An update without them fetches what it needs as it goes.

### Other models

**Download the models** also fetches the two models for [mixes](../mixes/how-mixing-works.md) and [beat grids](../decks/beat-grids.md), so you can make mixes offline once it reads **√ Ready**.

## Licence

The analysis models are CC BY-NC-SA 4.0: non-commercial use only. See [Licence and privacy](../help/licence.md).

## See also

- [Update your library](updating.md)
- [File formats](formats.md)
- [Discogs](discogs.md)
- [Tempo and roles](../crates/tempo-and-roles.md)
- [What goes next](../playing/what-goes-next.md)
