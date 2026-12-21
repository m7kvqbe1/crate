# Security

## Reporting a problem

Please report it privately rather than in a public issue: use [Report a vulnerability](https://github.com/m7kvqbe1/crate/security/advisories/new) on the Security tab, or email **hello@cratemix.app**. Say what you found, which version of Crate it affects (Help shows it, as `This is Crate 1.20.0.`), and how to make it happen. A proof of concept helps but isn't needed.

You'll get a reply within a week. Crate is made by one person in their spare time, so a fix can take longer, but you'll hear what's happening, and you'll be credited in the release notes unless you'd rather not be.

## Versions

Only the latest release gets fixes. Copies that can install new versions pick them up by themselves; any other copy needs the [newest DMG](https://github.com/m7kvqbe1/crate/releases/latest).

## What counts

Anything that lets someone other than you read or change your library, your music or your USB sticks, or run code on your Mac. For example:

- the review server, which listens only on `127.0.0.1`, answering or acting on a request from a web page or another machine
- a new version installing without a valid signature from Crate's release key
- a track, tag, playlist or stick that makes Crate run code or write outside the folders it should
- the Discogs token leaking to anywhere but Discogs

Problems in Essentia, ffmpeg, baken or the other tools Crate bundles are welcome too; they may also need reporting upstream.
