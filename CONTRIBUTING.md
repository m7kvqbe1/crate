# Contributing

Thanks for wanting to help. Crate is made by one person in their spare time, so small, focused changes are the easiest to take.

## Before you start

- **A bug, or a stick on a player:** open an issue with the matching form, even if you plan to fix it yourself. Player reports help most: [Players](https://cratemix.app/docs/decks/players.html) only lists what has really been tried.
- **A new feature or a bigger change:** open an [idea](https://github.com/m7kvqbe1/crate/issues/new?template=idea.yml) first, so we can agree on it before you spend time on code.
- **A security problem:** don't open an issue; see [SECURITY.md](SECURITY.md).

## Setting up

[docs/development.md](docs/development.md) covers the tools you need, building the interface and the Mac app, and running the tests. Use a copy of a library for anything that writes to it: `cp -cR ~/.crate /tmp/crate-copy`, then set `CRATE_HOME=/tmp/crate-copy`. The tests already keep away from `~/.crate` by themselves.

## Making a change

- **Bugs get a test first.** Write one that fails because of the bug, then make it pass.
- **Keep pull requests small**, under about 1,000 changed lines including tests. Split a bigger change into pull requests that each build and pass on their own.
- **Run the checks** in [docs/development.md](docs/development.md#development) before you push. CI runs the same ones.
- **Change the docs with the code.** If you change what a command, a key or a screen does, update the page in `docs/` that describes it. [docs/_writing.md](docs/_writing.md) says how a page is written; `uv run scripts/site-docs.py --check` catches broken links.
- **No private data.** Test fixtures, screenshots and examples use made-up artists, tracks and folders, never a real library.
- **New dependencies** need a licence that fits AGPL-3.0, and a line in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Commits

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/), as one line in the imperative, such as `fix: check a stick has room before a write starts`. The type decides the release: `feat:` and `fix:` cut one, while `docs:`, `test:`, `refactor:`, `ci:` and `chore:` don't. Releases go out on Mondays.

## Pull requests

Fill in the template: what changed, why, and how to try it by hand. Add a screenshot for anything you can see in the app.

## Licence

Crate is [AGPL-3.0-or-later](LICENSE). By sending a pull request you agree that your change is released under the same licence.
