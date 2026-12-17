# Development

## Command line

The `crate` command runs from a checkout with [uv](https://docs.astral.sh/uv/). `uv run crate --help` lists the commands with a line on each, and `uv run crate <command> --help` shows its options. Set `CRATE_HOME` to use a library other than `~/.crate`.

`crate retag --out DIR` matches each file of a release found on Discogs to a track on that release and plans tags for it (artist, title, album, label, catalogue number, year, track number, styles as the genre and the release id). It only reads the music: it writes `plan.json`, `summary.txt` and `report.html` to the folder, with every file's confidence, reasons and the fields that would change. `crate retag --write DIR/plan.json [--min-confidence high|medium|low]` then writes exactly that plan's tags, never renaming or moving a file, keeping each file's modified and accessed times and refusing files changed since the plan. It saves the old tags in an `undo-*.jsonl` record beside the plan, which `crate retag --undo RECORD` puts back.

`.claude/skills/crate-dig/SKILL.md` is the playbook for an agent using the `crate` command: where the library lives, what each command does, building and updating crates, exporting to rekordbox or a USB stick, making mixes and keeping the user's music and sticks safe.

## Development

`src/crate` holds the engine and the `crate` command (Python 3.12), `ui` the interface (Svelte 5 and TypeScript) and `desktop` the Mac app shell (Tauri 2). You need uv, Node 24.15 or later and ffmpeg (`brew install uv node ffmpeg`), and Rust from [rustup](https://rustup.rs).

```sh
npm --prefix ui ci && npm --prefix ui run build           # build the interface into src/crate/web
uv run crate review                                       # serve it at http://127.0.0.1:8765
npm --prefix ui run dev                                   # alongside it, a hot-reloading interface at http://localhost:5173
npm --prefix desktop ci && npm --prefix desktop run dev   # the app shell, running crate review from this checkout
sh desktop/scripts/install.sh                             # build the app and replace /Applications/Crate Dig.app
```

Tests and lint:

```sh
uv run pytest && uvx ruff check --select F,I --line-length 140 src tests
npm --prefix ui run lint && npm --prefix ui test
(cd desktop/src-tauri && cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test)
```

## Releases

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/). Every merge to `main` runs CI, then [semantic-release](https://semantic-release.gitbook.io/) works out the next version from the commits (`fix:` and `perf:` bump the patch, `feat:` the minor, `!` the major) and, when there is one, builds the DMG and publishes a GitHub release with it attached.
