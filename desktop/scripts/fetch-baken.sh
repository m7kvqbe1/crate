#!/bin/sh
set -eu

baken_version=4.20.0
baken_sha256=d96dbcebfea5c061f809bb9d91fd33eed9c9c0c029e00c1e3b0b1a6d04a9c19d

repo=$(cd "$(dirname "$0")/../.." && pwd)
out=${1:-$repo/desktop/build/baken}
key=$(shasum -a 256 "$0" | cut -c1-16)

if [ -x "$out/baken" ] && [ "$(cat "$out/key" 2> /dev/null)" = "$key" ]; then
  exit 0
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
asset="baken-v$baken_version-macos-universal.tar.gz"

curl --fail --silent --show-error --location --retry 3 --output "$work/$asset" \
  "https://github.com/M-Igashi/baken/releases/download/v$baken_version/$asset"
if ! echo "$baken_sha256  $work/$asset" | shasum -a 256 --check --status; then
  echo "$asset doesn't match its pinned checksum" >&2
  exit 1
fi
mkdir "$work/baken"
tar -xzf "$work/$asset" -C "$work/baken"

rm -rf "$out"
mkdir -p "$out"
lipo -thin arm64 "$work/baken/baken" -output "$out/baken"
chmod 0755 "$out/baken"
install -m 0644 "$work/baken/LICENSE" "$work/baken/THIRD_PARTY_LICENSES.md" "$out/"
echo "$key" > "$out/key"
