#!/bin/sh
set -eu

here=$(cd "$(dirname "$0")" && pwd)
support="$HOME/Library/Application Support/Crate"
engine="$support/engine"
stamp=$(cat "$here/stamp")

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

ready() {
  [ "$(cat "$engine/.ready" 2> /dev/null)" = "$stamp" ]
}

upgrading() {
  for marker in "$engine/.ready" "$engine"/*/.ready; do
    if [ -f "$marker" ]; then
      return 0
    fi
  done
  return 1
}

usable() {
  [ -f "$engine/pyvenv.cfg" ] && "$engine/bin/python" -c "" 2> /dev/null
}

install() {
  if upgrading; then
    echo "Setting up the new version. It downloads only what changed."
  else
    echo "Setting up Crate. The first time downloads about 1 GB."
  fi
  mkdir -p "$support"
  report "$(megabytes)" &
  reporter=$!
  trap 'kill "$reporter" 2> /dev/null || true' EXIT
  if ! usable; then
    rm -rf "$engine"
    uv venv --quiet --python 3.12 "$engine"
  fi
  uv pip sync --python "$engine/bin/python" --require-hashes "$here/requirements.txt"
  uv pip install --python "$engine/bin/python" --no-deps "$here"/crate-*.whl
  echo "$stamp" > "$engine/.ready"
  trap - EXIT
  kill "$reporter" 2> /dev/null || true
  wait "$reporter" 2> /dev/null || true
  echo "Crate is set up"
  echo "Starting Crate. The first start after setting up can take a minute."
}

if ! ready; then
  install
fi
exec "$engine/bin/crate" review --port 0 --stop-with-stdin
