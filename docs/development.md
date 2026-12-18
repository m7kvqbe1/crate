# Development

## Command line

The `crate` command runs from a checkout with [uv](https://docs.astral.sh/uv/). `uv run crate --help` lists the commands with a line on each, and `uv run crate <command> --help` shows its options. Set `CRATE_HOME` to use a library other than `~/.crate`.

`.claude/skills/crate/SKILL.md` is the playbook for an agent using the `crate` command: where the library lives, what each command does, building and updating crates, exporting to rekordbox or a USB stick, making mixes and keeping the user's music and sticks safe.

## Development

`src/crate` holds the engine and the `crate` command (Python 3.12), `ui` the interface (Svelte 5 and TypeScript) and `desktop` the Mac app shell (Tauri 2). You need uv, Node 24.15 or later and ffmpeg (`brew install uv node ffmpeg`), and Rust from [rustup](https://rustup.rs). The `crate` command and the tests use the ffmpeg on your PATH. The Mac app comes with its own: `desktop/scripts/build-ffmpeg.sh` builds an audio-only, LGPL ffmpeg and ffprobe from pinned FFmpeg and LAME source (about a minute, with Xcode's command line tools), and `install.sh` and releases reuse that build from `desktop/build/ffmpeg` until the script changes. `desktop/scripts/fetch-baken.sh` downloads a pinned baken release, checks it against its SHA-256 and keeps it in `desktop/build/baken`; the `crate` command uses the baken on your PATH (`brew install M-Igashi/tap/baken`).

```sh
npm --prefix ui ci && npm --prefix ui run build           # build the interface into src/crate/web
uv run crate review                                       # serve it at http://127.0.0.1:8765
npm --prefix ui run dev                                   # alongside it, a hot-reloading interface at http://localhost:5173
npm --prefix desktop ci && npm --prefix desktop run dev   # the app shell, running crate review from this checkout
sh desktop/scripts/install.sh                             # build the app and replace /Applications/Crate.app
```

Tests and lint:

```sh
uv run pytest && uvx ruff check --select F,I --line-length 140 src tests
npm --prefix ui run lint && npm --prefix ui test
(cd desktop/src-tauri && cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test)
```

## Releases

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/). Every merge to `main` runs CI, then [semantic-release](https://semantic-release.gitbook.io/) works out the next version from the commits (`fix:` and `perf:` bump the patch, `feat:` the minor, `!` the major) and, when there is one, builds the DMG and publishes a GitHub release with it attached, along with the FFmpeg and LAME source the app's ffmpeg was built from.

## Website

The website lives in `site/` and deploys to GitHub Pages whenever it changes on `main`. Preview it with `python3 -m http.server --directory site`. Its tracks, crates, mix and suggestions come from a real library: `uv run python scripts/site-data.py` rewrites `site/data/` from the library at `~/.crate`, or at `CRATE_HOME` if set.
