---
title: Using Crate with an agent
summary: The repository carries a playbook that lets a coding agent, such as Claude Code, run `crate` for you.
---

## The skill file

The playbook is [`.claude/skills/crate/SKILL.md`](https://github.com/m7kvqbe1/crate/blob/main/.claude/skills/crate/SKILL.md). It tells the agent where your library lives, what each command does and prints, the steps for common jobs, and the safety rules below.

Claude Code finds it when you start it in a checkout. Point any other agent at the file. Set up the command first: [Getting the command](getting-the-command.md).

## What you can ask for

Ask in your own words, for example:

| You say | The agent |
| --- | --- |
| "I've added new music, update my library" | Runs `crate all` and reports what changed |
| "Export for rekordbox" | Runs `crate export` and tells you which file to import |
| "Put my playlists on MYSTICK" | Does a dry run, reads you the plan, and writes only when you say go |
| "What goes after this track?" | Runs `crate next` |
| "Make me a 45-minute House mix that builds" | Plans it, shows you the tracklist, then renders it |
| "Something's wrong with my library" | Reads `crate status` and tells you the fix |

[Recipes](recipes.md) has the same jobs as commands.

## What stays with you

These stay in the app:

- Choosing your **Music folders**.
- Your Discogs token. The agent never asks for, reads or prints it.
- Editing crates.
- The page `crate review` serves. The agent doesn't drive it.
- Importing into rekordbox and ejecting the stick.

## The safety rules

The playbook tells the agent:

- **Sticks need your say-so.** It writes to, ejects or restores a stick only when you have said so for that stick in this conversation, and always dry-runs first.
- **Fix refusals, don't force them.** It adds `--prune` only if you agree to the removals.
- **Your music is read-only.** It never deletes, moves, renames or retags files.
- **No hand edits.** It leaves the files in `~/.crate` alone.
- **Experiment on a copy.** It copies your library and sets `CRATE_HOME`, and uses `--stage` for sticks.
- **One update at a time.** If the app is open, it asks before it starts an update.

> [!NOTE]
> Crate doesn't enforce these rules. What it does enforce is on [crate usb](usb.md).

## How the commands report

- Output is plain text, not JSON: progress, then a line or two at the end.
- Exit status 1 is a known failure, and 2 a mistyped option.
- `crate discogs` exits with 3 when it leaves releases not looked up. `crate usb --dry-run` exits with 1 when it would refuse.
- `crate all`, `analyse`, `grids`, `prepare`, `mix` and `usb` can run for a long time. Start them in the background and report the last lines.
- `crate usb` and `crate grids` stop tidily on the first <kbd>Ctrl</kbd>+<kbd>C</kbd>, and carry on when run again.

If the skill file and these pages disagree, `crate <command> --help` is right.

## See also

- [Getting the command](getting-the-command.md)
- [Recipes](recipes.md)
- [crate usb](usb.md)
- [Where things live](../reference/files.md)
