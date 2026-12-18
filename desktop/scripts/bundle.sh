#!/bin/sh
set -eu

version=${1:?Usage: bundle.sh VERSION}
repo=$(cd "$(dirname "$0")/../.." && pwd)
build="$repo/desktop/build"
engine="$build/engine"
staging="$build/python"
target="${CARGO_TARGET_DIR:-$repo/desktop/src-tauri/target}"

export PATH="$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

rm -rf "$engine" "$staging" "$target/release/engine" "$target/release/bundle"
mkdir -p "$engine/bin" "$engine/lib" "$engine/licences/baken" "$staging"

npm --prefix "$repo/ui" ci
npm --prefix "$repo/ui" run build

cp -R "$repo/src" "$repo/README.md" "$repo/pyproject.toml" "$staging/"
sed -i '' "s/^version = \".*\"/version = \"$version\"/" "$staging/pyproject.toml"
uv build --quiet --wheel --out-dir "$engine" "$staging"
rm -f "$engine/.gitignore"
uv export --quiet --frozen --no-dev --no-emit-project --format requirements.txt --project "$repo" --output-file "$engine/requirements.txt"
cp "$repo/desktop/engine/start.sh" "$engine/start.sh"
install -m 0755 "$(command -v uv)" "$engine/bin/uv"
sh "$repo/desktop/scripts/build-ffmpeg.sh" "$build/ffmpeg"
install -m 0755 "$build/ffmpeg/ffmpeg" "$build/ffmpeg/ffprobe" "$engine/bin/"
install -m 0755 "$build/ffmpeg/libmp3lame.0.dylib" "$engine/lib/"
sh "$repo/desktop/scripts/fetch-baken.sh" "$build/baken"
install -m 0755 "$build/baken/baken" "$engine/bin/"
install -m 0644 "$build/baken/LICENSE" "$build/baken/THIRD_PARTY_LICENSES.md" "$engine/licences/baken/"
cat "$engine"/crate-*.whl "$engine/requirements.txt" | shasum -a 256 | cut -c1-16 > "$engine/stamp"

npm --prefix "$repo/desktop" ci
CI=true npm --prefix "$repo/desktop" run build -- --bundles app,dmg \
  --config "{\"version\":\"$version\",\"bundle\":{\"resources\":{\"../build/engine/\":\"engine/\"}}}"
