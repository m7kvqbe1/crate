---
title: How Crate listens
summary: The Analyse step plays each track through a set of measurements and models, on your Mac. What it hears decides the crates, the tempo and role playlists, what goes next and how mixes are built.
---

## What it measures

| Measure | What it is | What Crate does with it |
| --- | --- | --- |
| Tempo | The track's BPM | The BPM column, the Tempo playlists, what goes next, mixes |
| Key | The key and whether it's major or minor, shown in Camelot notation: `8A` is A minor, `8B` is C major | The key column, key order in the Tempo playlists, what goes next, mixes |
| Energy | Loudness, danceability and how often new notes and hits start, each ranked against the rest of your library and averaged | The energy meter, the order within each key in the Tempo playlists, what goes next |
| Styles | How strongly the track sounds like each Discogs style | The style tags Crate hears, the dance family, crates |
| Sound | A fingerprint of how the track sounds overall, often called an embedding | Sorting crates, what goes next, spotting two copies of one recording |
| Mood | How party, aggressive, relaxed, happy and sad the track sounds, and how danceable | The Roles playlists, and how hard Crate reckons a track drives when it shapes a mix |
| Vocals | Whether there's a voice or the track is instrumental | The notes Crate writes for the decks, and mixes |
| Length | How long the track runs | Clips and mixes |

Energy is a ranking, not a fixed reading. A track's energy says where it sits among your own tracks, so it can shift a little as your library grows.

Mood and vocals are worked out from the sound fingerprint when they're needed, in the Cluster and Export steps, not during Analyse.

## Where you see it

In the track list each track shows its BPM to one decimal place, its Camelot key, an energy meter of eight blocks and its style tags. Hold the pointer over a tag and it says `From Discogs`, `From the genre tag` or `Heard in the audio`. Crate shows up to three heard styles, leaving out any that Discogs or the genre tag already gave.

![A crate's tracks, with columns for artist, title, BPM, key, an energy meter and styles](../img/track-list-analysis.png "What Crate measured, in the track list")

## How a track is analysed

- Each track is analysed once. Crate analyses it again only when the file changes.
- Crate listens to the first 20 minutes of a track and no further.
- A track shorter than 10 seconds can't be analysed.
- Several tracks are analysed at once. Crate uses all of your Mac's processor cores but two.
- A track that takes longer than 10 minutes is given up on.

While the step runs, its line reads like `analysing 30/54, ~2 min left`. Tracks that fail are counted, not retried: [File formats](formats.md) explains why a track fails and how to try it again.

Analysis only reads your music files. It never changes them, and no audio leaves your Mac.

## The analysis models

The styles, the sound fingerprint, the moods and the vocals come from eight Essentia models, published by the Music Technology Group at Universitat Pompeu Fabra. Crate doesn't come with them: it downloads them from `essentia.upf.edu` into `~/.crate/models`. Each model is two files, one ending `.onnx` and one ending `.json`, so there are 16 files in all.

| Model | What it gives Crate |
| --- | --- |
| `discogs-effnet-bsdynamic-1` | Styles and the sound fingerprint |
| `mood_party-discogs-effnet-1` | Mood: party |
| `mood_aggressive-discogs-effnet-1` | Mood: aggressive |
| `mood_relaxed-discogs-effnet-1` | Mood: relaxed |
| `mood_happy-discogs-effnet-1` | Mood: happy |
| `mood_sad-discogs-effnet-1` | Mood: sad |
| `danceability-discogs-effnet-1` | How danceable |
| `voice_instrumental-discogs-effnet-1` | Voice or instrumental |

Tempo, key, loudness and length need no model.

### Download them

1. Open the **Library** tab (<kbd>Alt</kbd>+<kbd>L</kbd>) and find **Models** in the left-hand window.
2. Press <kbd>D</kbd>, or choose **Download the models**.

The line under the heading says where things stand.

| The line reads | What it means |
| --- | --- |
| `10 of 10 models missing` | Nothing is downloaded yet. The first number is lower when some models are already there. An analysis model counts as missing until both its files are there |
| `Downloading 1 of 10: discogs-effnet-bsdynamic-1` | A download is running, with a bar under it |
| `√ Ready` | Every file is there |
| `The download failed:` and a reason | A file didn't arrive or didn't pass its check. Choose **Download the models** again |

Crate only fetches the models that are missing, so a second try carries on from the last whole model. It checks every file against the checksum it expects and throws away one that doesn't match. A file that stalls is tried three times before the download fails with a line such as `discogs-effnet-bsdynamic-1.onnx didn't arrive (timed out). Try again later.`

The models download once. If you update the library without them, the steps that need a model fetch it themselves as they go.

### Other models

Mixes and beat grids use two more models, one that finds beats and one that takes vocals out. **Download the models** fetches them too, after the analysis models, so you can make mixes offline once it reads **√ Ready**. If one is missing when a mix, a prepare or `crate grids` needs it, Crate downloads it into the same folder then. [How mixing works](../mixes/how-mixing-works.md) and [Beat grids](../decks/beat-grids.md) cover them.

## Licence

The eight analysis models are under CC BY-NC-SA 4.0, which allows non-commercial use only. [Licence and privacy](../help/licence.md) has the full list of what Crate builds on.

## See also

- [Update your library](updating.md)
- [File formats](formats.md)
- [Discogs](discogs.md)
- [Tempo and roles](../crates/tempo-and-roles.md)
- [What goes next](../playing/what-goes-next.md)
