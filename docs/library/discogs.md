---
title: Discogs
summary: With a free Discogs token, Crate looks up each release's styles and uses them to sort your crates. It's optional and off until you turn it on.
---

## What Discogs adds

Each release it finds gets Discogs styles. They show as tags beside its tracks and help decide which crate each track lands in. **With Discogs styles** on the **Library** tab counts how many releases have them.

## Get a token and save it

1. Sign in at discogs.com and open `https://www.discogs.com/settings/developers`.
2. Generate a personal access token and copy it.
3. On the **Library** tab (<kbd>Alt</kbd>+<kbd>L</kbd>), under **Discogs**, paste it into **Paste your token** and choose **Save**.
4. [Update the library](updating.md).

Saving turns the lookup on. Crate checks the token with Discogs as it saves:

| Crate says | Meaning |
| --- | --- |
| `Discogs accepted the token.` | Saved |
| `Discogs didn't accept that token` | Not saved |
| `That doesn't look like a Discogs token` | Not saved |
| `Couldn't reach Discogs to check the token, so it was saved unchecked.` | Saved. The next update shows whether it works |

To replace a saved token, choose **Change**.

![The Discogs part of the Library tab, showing Token, four dots and the token's last four characters, with a Change link beside it, and an unticked Look up styles on Discogs box with a hint that the lookup is slower](../img/library-discogs-token.png "A saved token shows only its last four characters")

## Turn the lookup on and off

Tick or untick **Look up styles on Discogs** on the **Library** tab or the Welcome screen. You need a saved token to tick it.

The first lookup is slow: about one request a second, and several per release. It helps most when your files have no genre tags. Otherwise the crates come out much the same.

While it's off, updates start with **Discogs** unticked and `crate all` skips it. [crate discogs](../commands/discogs.md) still looks up.

## Where the token is kept

In `~/.config/discogs/token`, readable only by your account. Delete the file to remove it. Styles already fetched stay.

## What Crate sends

Lookups go to `api.discogs.com` with your token and, for each release, the artist, release title, label and catalogue number from your tags or file names. Never audio.

Crate matches on catalogue number, or on a close enough artist and title. Anything less gets `no match`.

## How Crate works out releases

- Tracks with the same artist and album tags are one release.
- Tracks with no album tag take their folder as the release when it's named like `Artist - Title`.
- Any other track is a release on its own.

A catalogue number comes from the tags, or from `[ABC001]` in the album tag, folder name or file name.

## Release numbers already in your tags

If a tagger wrote a `DISCOGS_RELEASE_ID` tag or a discogs.com release link, Crate uses it with no searching, as long as the release's tracks agree. The scan says `1 release linked to Discogs by their tags`.

## What the Discogs step says

Each release gets a line in **Output**. The step ends with one of these, and none of them fails the update.

| The step ends with | What to do |
| --- | --- |
| `Looked up 48 releases: 40 found on Discogs` | Nothing |
| `No new releases to look up` | Nothing |
| `No Discogs token yet, so 48 releases weren't looked up` | Save a token, then update |
| `Couldn't reach Discogs, so 48 releases weren't looked up` | Check your connection, then update |
| `Discogs turned down your token, so 48 releases weren't looked up` | Choose **Change**, save a new token, then update |
| `Looked up 12 of 48 releases before Discogs stopped answering: 10 found` | Update later. The 12 are kept |
| `Looked up 1 of 2 releases before Discogs turned down your token: 0 found` | Save a new token, then update |

## Without Discogs

Crate uses your files' genre tags plus the styles it hears. Files with no genre tag lose the most. Releases skipped for want of a token are looked up once you save one.

## How fast it goes

Crate stays inside Discogs' rate limit, about 48 requests a minute. When Discogs is busy it waits and retries, and says so in **Output**. After five failed tries it leaves the rest for the next update.

## Releases with no match

These aren't looked up again. After fixing their tags, run:

```console
$ crate discogs --retry-missing
```

See [crate discogs](../commands/discogs.md).

## See also

- [Update your library](updating.md)
- [How Crate listens](listening.md)
- [How crates are made](../crates/how-crates-are-made.md)
- [Licence and privacy](../help/licence.md)
