#!/bin/sh
set -eu

repo=$(cd "$(dirname "$0")/../.." && pwd)
built="$repo/desktop/src-tauri/target/release/bundle/macos/Crate Sort.app"
installed="/Applications/Crate Sort.app"
identifier="uk.co.cratesort.desktop"
running_copy="Crate Sort\.app/Contents/MacOS/crate-sort-desktop"

export PATH="$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

running() {
  pgrep -f "$running_copy" > /dev/null
}

quit_running_copies() {
  running || return 0
  echo "Quitting Crate Sort"
  osascript -e "tell application id \"$identifier\" to quit" > /dev/null 2>&1 || pkill -TERM -f "$running_copy" || true
  waited=0
  while running; do
    if [ "$waited" -ge 40 ]; then
      echo "Crate Sort is still running. Quit it, then run this script again." >&2
      exit 1
    fi
    sleep 0.5
    waited=$((waited + 1))
  done
}

if [ -f "$repo/ui/package.json" ]; then
  npm --prefix "$repo/ui" ci
  npm --prefix "$repo/ui" run build
fi

npm --prefix "$repo/desktop" ci
npm --prefix "$repo/desktop" run build

quit_running_copies
rm -rf "$installed"
ditto "$built" "$installed"
echo "Installed $installed"
