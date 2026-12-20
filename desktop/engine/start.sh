#!/bin/sh
set -eu

here=$(cd "$(dirname "$0")" && pwd)
support="$HOME/Library/Application Support/Crate"
engine="$support/engine/$(cat "$here/stamp")"

export PATH="$here/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export CRATE_LIBRARIES="$here/lib"
export CRATE_BUNDLED_FFMPEG=1
export UV_CACHE_DIR="$support/cache"
export UV_PYTHON_INSTALL_DIR="$support/python"
export UV_PYTHON_PREFERENCE=only-managed
export UV_NO_CONFIG=1

megabytes() {
  du -sm "$UV_CACHE_DIR" "$UV_PYTHON_INSTALL_DIR" 2>/dev/null | awk '{ total += $1 } END { print total + 0 }'
}

report() {
  while :; do
    sleep 5
    echo "Setting up Crate: $(($(megabytes) - $1)) MB downloaded so far"
  done
}

upgrading() {
  for other in "$support/engine"/*; do
    if [ "$other" != "$engine" ] && [ -f "$other/.ready" ]; then
      return 0
    fi
  done
  return 1
}

install() {
  if upgrading; then
    echo "Setting up the new version of Crate. It only downloads what changed, so this is quicker than the first time."
  else
    echo "Setting up Crate for the first time. It downloads about 1 GB, so this takes a few minutes."
  fi
  rm -rf "$engine"
  mkdir -p "$support/engine"
  report "$(megabytes)" &
  reporter=$!
  trap 'kill "$reporter" 2> /dev/null || true' EXIT
  uv venv --quiet --python 3.12 "$engine"
  uv pip install --python "$engine/bin/python" --require-hashes --requirement "$here/requirements.txt"
  uv pip install --python "$engine/bin/python" --no-deps "$here"/crate-*.whl
  touch "$engine/.ready"
  trap - EXIT
  kill "$reporter" 2> /dev/null || true
  wait "$reporter" 2> /dev/null || true
  for other in "$support/engine"/*; do
    if [ "$other" != "$engine" ]; then
      rm -rf "$other"
    fi
  done
  echo "Crate is set up"
}

if [ ! -f "$engine/.ready" ]; then
  install
fi
exec "$engine/bin/crate" review --port 0 --stop-with-stdin
