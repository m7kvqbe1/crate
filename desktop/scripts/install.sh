#!/bin/sh
set -eu

repo=$(cd "$(dirname "$0")/../.." && pwd)
built="$repo/desktop/src-tauri/target/release/bundle/macos/Crate.app"
installed="/Applications/Crate.app"
identifier="uk.co.crate.desktop"
running_copy="Crate\.app/Contents/MacOS/crate-desktop"

export PATH="$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

running() {
  pgrep -f "$running_copy" > /dev/null
}

quit_running_copies() {
  running || return 0
  echo "Quitting Crate"
  osascript -e "tell application id \"$identifier\" to quit" > /dev/null 2>&1 || pkill -TERM -f "$running_copy" || true
  waited=0
  while running; do
    if [ "$waited" -ge 40 ]; then
      echo "Crate is still running. Quit it, then run this script again." >&2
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
