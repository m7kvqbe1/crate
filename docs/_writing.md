# Writing the docs

The pages in `docs/` are the source of the docs website. `scripts/site-docs.py` renders them; `docs/nav.json` sets their order. Files whose names start with `_`, and `development.md`, aren't published.

## A page

```markdown
---
title: Make a mix
summary: One or two sentences that say what the page is for. They become the opening paragraph, so the page doesn't repeat them.
---

## First section

Text.

## See also

- [Energy arcs](energy-arcs.md)
```

- The title comes from the front matter: don't write a `#` heading. Use `##` for sections and `###` under them.
- One paragraph is one line. Don't wrap lines by hand.
- Link to other pages with relative `.md` paths, such as `[Runs](../playing/runs.md)`. The build fails on a link to a page or heading that doesn't exist. Give anything outside `docs/` its full URL.
- End with a `## See also` list when other pages carry on from this one.

## What renders specially

| Write | Get |
| --- | --- |
| `<kbd>F5</kbd>` | A key cap. One `<kbd>` per key: `<kbd>Shift</kbd>+<kbd>S</kbd>` |
| `**Make the mix**` | The name of a button, tab, field or menu item, spelled exactly as the app spells it |
| `` `crate mix` `` | Commands, options, paths, file names and anything typed |
| `> [!NOTE]`, `> [!TIP]`, `> [!WARNING]` | A framed note. `WARNING` is headed "Careful": keep it for things that lose music, edits or a stick's contents |
| ```` ```console ```` | A terminal block. Lines that start with `$ ` are commands and get a Copy button; other lines are output |
| ```` ```text ```` | Plain output, file trees and anything else in fixed columns |
| `![What it shows](../img/name.png "Caption")` alone in a paragraph | A figure with a caption |
| `<!-- shot: name \| what the capture should show -->` | Nothing yet: a request for a capture of the app. Add a scene of that name to `scripts/docs-shots.py`, run it, then put the picture in its place |
| `<!-- crate:usage -->`, `<!-- crate:options -->` | A command's usage and options, from `docs/_data/commands.json`. The page needs `command: name` in its front matter |
| `<!-- crate:keys -->` | Every key, from `ui/src/lib/help.json` |

## How it reads

- British English. Say "you". Short, plain sentences in the present tense.
- Start with what the reader does or gets. Leave out how the code works unless it explains something they will see.
- Call things what the app calls them: crates, runs, families, arcs, the Library tab, **Make the mix**.
- Numbers, limits, defaults and file names come from the code, never from memory. If the code doesn't settle it, leave it out.
- No sales talk, no "simply" or "just", no asides in dashes, and no exclamation marks.
- Examples use neutral names: `/Volumes/MYSTICK`, `~/Music`, "your library". Nobody's real name or home folder.
- Say a thing once, on the page it belongs to, and link to it from the others.

## Checking

```sh
uv run scripts/site-docs.py --check            # every link, heading and picture
uv run scripts/site-docs.py && python3 -m http.server --directory _site   # read it at http://localhost:8000/docs/
uv run python scripts/docs-data.py             # after the commands or the energy arcs change
```
