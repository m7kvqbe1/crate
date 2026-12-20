---
title: Using Crate with an agent
summary: Crate's repository carries a playbook that teaches a coding agent, such as Claude Code, to run the `crate` command for you. With it an agent can update your library, write a stick, make a mix or work out what went wrong.
---

## The skill file

The playbook is one file in the repository: [`.claude/skills/crate/SKILL.md`](https://github.com/m7kvqbe1/crate/blob/main/.claude/skills/crate/SKILL.md). It is written for the agent to read, not for you. It tells the agent:

- where your library lives and what each file in it is for
- what every command does and what it prints
- step-by-step playbooks for a first build, new music, rekordbox, a stick, a mix and a fault
- the safety rules below

Claude Code finds the file by itself when you start it in a checkout of the repository, and uses it when you ask for something it covers. For any other agent, point it at the file and ask it to follow it.

The agent runs the same command you would, so set that up first: [Getting the command](getting-the-command.md).

## What you can ask for

Ask in your own words. These are the jobs the playbook covers:

| You say | The agent |
| --- | --- |
| "I've added new music, update my library" | Runs `crate all`, then tells you what was found, analysed and sorted |
| "Export for rekordbox" | Runs `crate export` and tells you which file to import |
| "Put my playlists on MYSTICK" | Does a dry run, reads the plan back to you, and writes only when you say go |
| "What goes after this track?" | Runs `crate next` with the words you give |
| "Make me a 45-minute House mix that builds" | Plans it with `--plan-only`, shows you the tracklist, then renders it |
| "Something's wrong with my library" | Reads `crate status` and the messages, and tells you the fix |

[Recipes](recipes.md) has the same jobs as commands, if you would like to see what the agent is doing or do it yourself.

## What stays with you

Some things the playbook leaves to you, in the app:

- **Choosing your music folders.** They are set in the Library tab, and no command changes them.
- **Your Discogs token.** You save it in the Library tab. The agent is told never to ask for it, read it or print it.
- **Editing crates.** The agent rebuilds and exports. Renaming, merging and moving tracks is yours to do in the app.
- **The interface.** The page `crate review` serves is for you. The agent is told not to drive it, and not to start another on your port.
- **rekordbox and the stick itself.** You import the file in rekordbox, and you eject the stick.

## The safety rules

The playbook gives the agent these rules:

- **Sticks need your say-so.** It never writes to, ejects or restores a stick unless you have said so for that stick in the same conversation, and it always does a dry run first.
- **Refusals get fixed, not forced.** When a dry run lists reasons under `Would refuse:`, the agent sorts out the cause. It adds `--prune` only if you agree to the removals the dry run lists.
- **Your music is read, never changed.** It doesn't delete, move, rename or retag your files.
- **No editing the library by hand.** It uses the commands, or asks you to change things in the app, and leaves the files in `~/.crate` alone.
- **Experiments happen on a copy.** To try something out it copies your library to a temporary folder and sets `CRATE_HOME` to the copy. For sticks it uses `--stage` with a temporary folder.
- **One update at a time.** If the app is open, it asks whether an update or a stick write is running before it starts `crate scan`, `crate discogs`, `crate analyse`, `crate cluster` or `crate all`.

> [!NOTE]
> These are instructions the agent reads. Crate doesn't enforce them. What Crate does enforce is on [crate usb](usb.md): it refuses a stick it shouldn't write to, stops before removing more than a tenth of a stick's tracks, and keeps a copy of the stick's old library on your Mac.

## How the commands report

Useful to know when you read what the agent did, or write a playbook of your own:

- No command prints JSON. Each prints its progress as it works and a line or two of plain text when it finishes.
- A failure Crate knows about gives one plain message and exit status 1. A mistyped option gives exit status 2.
- `crate discogs` ends with exit status 3 when it leaves releases not looked up: no token, a token Discogs turned down, or Discogs not answering. `crate usb --dry-run` ends with exit status 1 when it lists reasons under `Would refuse:`.
- `crate all`, `crate analyse`, `crate grids`, `crate prepare`, `crate mix` and `crate usb` can run for a long time. An agent should start them in the background and report the last lines.
- `crate usb` and `crate grids` stop tidily on the first <kbd>Ctrl</kbd>+<kbd>C</kbd>. Running the same command again carries on. A second press, or <kbd>Ctrl</kbd>+<kbd>C</kbd> in any other command but `crate review`, ends it with exit status 130.

If the skill file and these pages ever disagree about an option, `crate <command> --help` has the last word.

## See also

- [Getting the command](getting-the-command.md)
- [Recipes](recipes.md)
- [crate usb](usb.md)
- [Where things live](../reference/files.md)
