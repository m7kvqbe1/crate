---
title: Discogs
summary: With a free Discogs token, Crate can look up the styles of each release in your library and use them to sort your crates. The lookup is off until you turn it on, and everything else works without it.
---

## What Discogs adds

For each release it finds, Crate stores the Discogs release number, its genres and its styles. The styles then:

- show as tags beside every track from that release, next to the styles Crate hears for itself
- count towards which crate each track lands in

The **With Discogs styles** line on the **Library** tab says how many of your releases have them.

## Get a token and save it

1. Sign in at discogs.com and open `https://www.discogs.com/settings/developers`.
2. Generate a personal access token there and copy it.
3. In Crate, open the **Library** tab (<kbd>Alt</kbd>+<kbd>L</kbd>) and find **Discogs** in the left-hand window.
4. Paste the token into the **Paste your token** field and choose **Save**.
5. [Update the library](updating.md). Crate looks up every release it hasn't looked up yet.

Saving a token also turns the lookup on.

Crate checks the token with Discogs as it saves it, then says how that went.

| Crate says | What happened |
| --- | --- |
| `Discogs accepted the token.` | The token works and is saved |
| `Discogs didn't accept that token` | Discogs turned it down. Nothing is saved |
| `That doesn't look like a Discogs token` | It has a space or a character a token can't have. Nothing is saved |
| `Couldn't reach Discogs to check the token, so it was saved unchecked.` | Crate got no clear answer from Discogs. The token is saved, and the next update shows whether it works |

Once a token is saved, Crate shows only its last four characters, such as `Token ••••x7Qa`. Choose **Change** to paste another. **Cancel** then keeps the one you have.

![The Discogs part of the Library tab, showing Token, four dots and the token's last four characters, with a Change link beside it, and an unticked Look up styles on Discogs box with a hint that the lookup is slower](../img/library-discogs-token.png "A saved token shows only its last four characters")

## Turn the lookup on and off

The lookup is off until you turn it on. Tick **Look up styles on Discogs** under **Discogs** on the **Library** tab or the Welcome screen to turn it on, and untick it to turn it off. Saving a token ticks it for you. With no token saved, you can't tick it.

The lookup is slow. Discogs allows about one request a second, and a release can take several, so a large library takes a while the first time. It helps most when your files have no genre tags. When they have them, Crate sorts by those tags instead and the crates come out much the same.

While the lookup is off:

- An update on the **Library** tab starts with the **Discogs** step unticked. You can still tick it yourself, and it stays ticked until you reopen Crate or change **Look up styles on Discogs**.
- The first build on the Welcome screen leaves the Discogs step out.
- `crate all` skips it and says `Discogs lookup is off: turn it on in the Library tab, or run crate discogs`.
- [crate discogs](../commands/discogs.md) looks releases up all the same.

## Where the token is kept

The token is a line of text in `~/.config/discogs/token`. Crate sets the file so that only your user account can read it. The app and the `crate` command both read it from there.

To stop using Discogs, untick **Look up styles on Discogs**. To remove the token too, delete that file. The styles Crate already has stay in your library.

## What Crate sends

Lookups go to `api.discogs.com`. Each request carries your token and details of one release, taken from your files' tags:

- the artist and the release title
- the label and the catalogue number, when the tags have them

When a file has no tags, the artist and title come from its file name. Crate never sends audio.

For each release Crate tries up to five searches, most exact first, and stops at the first good match:

1. catalogue number and artist
2. catalogue number and label
3. artist and release title
4. artist and track title
5. artist and title as plain words

A result counts as a match when its catalogue number is the same as yours, or when its artist and title are close enough to yours. Anything less is turned away, so a release that isn't on Discogs gets `no match` and no styles. When Discogs turns one search down, other than over the token or because it is busy or not answering, Crate moves on to the next search. A release whose searches are all turned down gets `no match` too.

## How Crate works out releases

Crate looks up releases, not tracks. It groups tracks into releases while it scans:

- Tracks with the same artist and album tags are one release.
- Tracks with no album tag, in a folder named like `Artist - Title`, take that folder as their release.
- Any other track is a release on its own, under its artist and title.

A catalogue number comes from the tags if there is one. Failing that, Crate takes one written in square brackets in the album tag, in the release folder's name or at the start of the file name, such as `[ABC001]`.

## Release numbers already in your tags

Some taggers write the Discogs release into each file. The scan reads it from a `DISCOGS_RELEASE_ID` tag, or from a link to the release's page on discogs.com in the file's web-link tags.

When the tagged tracks of a release all give the same number, Crate links the release to it and the scan says so: `Found 12 tracks; 1 release linked to Discogs by their tags`. The next lookup fetches that release by its number, with no searching. If the tracks disagree, Crate searches as usual.

When a search has already matched the release to something else, the tags win only if every track of the release carries the number.

## What the Discogs step says

In the **Output** pane each release gets a line with the styles found, or `no match`. The step ends with one of these.

| The step ends with | What it means | What to do |
| --- | --- | --- |
| `Looked up 48 releases: 40 found on Discogs` | It finished. Eight releases had no match | Nothing |
| `No new releases to look up` | Every release has been looked up already | Nothing |
| `No Discogs token yet, so 48 releases weren't looked up` | There's no token saved | Save one, then update again |
| `Couldn't reach Discogs, so 48 releases weren't looked up` | Discogs didn't answer | Check your connection, then update again |
| `Discogs turned down your token, so 48 releases weren't looked up` | The saved token no longer works | Choose **Change**, save a new token, then update again |
| `Looked up 12 of 48 releases before Discogs stopped answering: 10 found` | Discogs stopped answering part-way | Update again later. The 12 are kept |
| `Looked up 1 of 2 releases before Discogs turned down your token: 0 found` | The token stopped working part-way | Save a new token, then update again |

None of these fails the update. The step is still marked done, the other steps carry on, and your crates are built from what Crate hears plus whatever styles it already has.

## Without Discogs

Everything else still works. For a release with no Discogs styles, Crate uses the genre tag in your files, split at commas and slashes, along with the styles it hears in the audio. Files with no genre tag lose the most. In the track list, styles taken from a genre tag are shown the same way as Discogs ones, and read `From the genre tag` when you hold the pointer over them.

Releases skipped for want of a token aren't marked as looked up. Save a token later and the next update looks all of them up.

## How fast it goes

Discogs limits how many requests an account can make each minute, and tells Crate how many it has left. Crate spaces its requests to stay inside the limit: with the usual limit of 60 a minute, it makes about 48. A release can take several requests, so a big library takes a while the first time.

When Discogs is slow or busy, Crate waits and tries again, and says so in **Output**:

```text
Discogs asked Crate to slow down, so waiting 15 s
Discogs isn't answering, so trying again in 5 s
```

The waits get longer each time. After five failed tries at one request, Crate stops looking up for this update and leaves the rest for the next one.

## Releases with no match

A release that Discogs has no match for is marked as looked up, so later updates don't ask again. The app has no way to retry them. From the command line:

```console
$ crate discogs --retry-missing
```

This looks up every release that has no Discogs match again. It's worth doing after you've fixed tags, since a catalogue number or a corrected artist is often enough to find the release. See [crate discogs](../commands/discogs.md).

## See also

- [Update your library](updating.md)
- [How Crate listens](listening.md)
- [How crates are made](../crates/how-crates-are-made.md)
- [Licence and privacy](../help/licence.md)
