#!/bin/sh
set -eu

repo=$(cd "$(dirname "$0")/../.." && pwd)
built="${CARGO_TARGET_DIR:-$repo/desktop/src-tauri/target}/release/bundle/macos/Crate Dig.app"
installed="/Applications/Crate Dig.app"
version=$(git -C "$repo" describe --tags --abbrev=0 2> /dev/null | sed 's/^v//' || true)

quit() {
  pattern="$1\.app/Contents/MacOS/$2"
  pgrep -f "$pattern" > /dev/null || return 0
  echo "Quitting $1"
  osascript -e "tell application id \"$3\" to quit" > /dev/null 2>&1 || true
  waited=0
  while pgrep -f "$pattern" > /dev/null; do
    if [ "$waited" -ge 40 ]; then
      echo "$1 is still running: it may be asking about unsaved changes. Quit it, then run this script again." >&2
      exit 1
    fi
    sleep 0.5
    waited=$((waited + 1))
  done
}

sh "$repo/desktop/scripts/bundle.sh" "${version:-0.0.0}"

quit "Crate Dig" "crate-desktop" "uk.co.crate.desktop"
quit "Crate" "crate-desktop" "uk.co.crate.desktop"
quit "Crate Sort" "crate-sort-desktop" "uk.co.cratesort.desktop"
rm -rf "$installed" "/Applications/Crate.app" "/Applications/Crate Sort.app"
ditto "$built" "$installed"
echo "Installed $installed"
