# Third-party notices

Crate Dig is under the [GNU Affero General Public License v3.0 or later](LICENSE). It builds on the work below, each under its own licence.

## Models

Crate Dig downloads these the first time it needs them. They aren't part of Crate Dig's code or its releases. Crate Dig checks every download against the checksum it expects and throws away any file that doesn't match.

| Model | What Crate Dig uses it for | From | Licence |
| --- | --- | --- | --- |
| discogs-effnet-bsdynamic-1, with the voice_instrumental, mood_party, mood_aggressive, mood_relaxed, mood_happy, mood_sad and danceability heads | Styles, moods and vocals | [Essentia models](https://essentia.upf.edu/models.html), Music Technology Group, Universitat Pompeu Fabra | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): non-commercial use only |
| HTDemucs-ft | Splitting tracks into stems for mixes | [Demucs](https://github.com/adefossez/demucs), Meta AI | MIT |
| beat_this final0 | Beats and downbeats | [beat_this](https://github.com/CPJKU/beat_this), Institute of Computational Perception, JKU Linz | MIT |

## Python libraries

The Mac app downloads these into `~/Library/Application Support/Crate` on its first launch; the command line installs them with uv. Essentia's AGPL-3.0 is why Crate Dig is AGPL too.

| Package | Version | Licence |
| --- | --- | --- |
| anyio | 4.16.0 | MIT |
| beat-this | 1.1.0 | MIT |
| click | 8.5.1 | BSD-3-Clause |
| cloudpickle | 3.1.3 | BSD-3-Clause |
| demucs | 4.1.0 | MIT |
| einops | 0.8.2 | MIT |
| essentia | 2.1b6.dev1389 | AGPL-3.0-only |
| filelock | 4.6.0 | MIT |
| flatbuffers | 26.12.11 | Apache-2.0 |
| fsspec | 2026.9.0 | BSD-3-Clause |
| h11 | 0.16.0 | MIT |
| hf-xet | 1.8.2 | Apache-2.0 |
| httpcore2 | 2.18.1 | BSD-3-Clause |
| httpx2 | 2.18.1 | BSD-3-Clause |
| huggingface_hub | 2.7.0 | Apache-2.0 |
| idna | 3.22 | BSD-3-Clause |
| Jinja2 | 3.1.6 | BSD-3-Clause |
| joblib | 1.6.0 | BSD-3-Clause |
| julius | 0.2.8 | MIT |
| lameenc | 1.9.0 | LGPL-3.0-or-later |
| MarkupSafe | 3.0.4 | BSD-3-Clause |
| mpmath | 1.3.0 | BSD-3-Clause |
| mutagen | 1.48.1 | GPL-2.0-or-later |
| narwhals | 2.31.0 | MIT |
| networkx | 3.7 | BSD-3-Clause |
| numpy | 1.26.4 | BSD-3-Clause |
| onnxruntime | 1.32.0 | MIT |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| Pebble | 5.2.3 | LGPL-3.0-only |
| pedalboard | 0.9.26 | GPL-3.0-only |
| protobuf | 7.37.0 | BSD-3-Clause |
| pyloudnorm | 0.2.0 | MIT |
| PyYAML | 6.0.4 | MIT |
| rotary-embedding-torch | 0.8.9 | MIT |
| safetensors | 0.8.0 | Apache-2.0 |
| scikit-learn | 1.10.0 | BSD-3-Clause |
| scipy | 1.17.1 | BSD-3-Clause |
| setuptools | 84.2.1 | MIT |
| six | 1.17.0 | MIT |
| soxr | 1.2.0 | LGPL-2.1-or-later |
| sphn | 0.2.1 | Apache-2.0 |
| sympy | 1.14.0 | BSD-3-Clause |
| threadpoolctl | 3.8.0 | BSD-3-Clause |
| torch | 2.15.0 | Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND Zlib |
| torchaudio | 2.11.1 | BSD-2-Clause |
| tqdm | 4.70.1 | MPL-2.0 AND MIT |
| truststore | 0.10.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |

## Fonts and formats

- The IBM VGA font (`ui/src/fonts`, `desktop/boot`) is "WebPlus IBM VGA 8x16" from VileR's [Ultimate Oldschool PC Font Pack](https://int10h.org/oldschool-pc-fonts/), under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- The waveforms Crate Dig writes to USB sticks follow [baken](https://github.com/M-Igashi/baken), MIT, Copyright (c) 2025 Jesse Pinkman (JPHFA).

## Tools Crate Dig runs but doesn't ship

- [uv](https://github.com/astral-sh/uv) (MIT OR Apache-2.0), which the Mac app installs on its first launch, and the Python 3.12 it installs (PSF-2.0).
- [ffmpeg](https://ffmpeg.org/legal.html) for the command line, which you install yourself (`brew install ffmpeg`). Crate Dig runs it as a separate program.

## FFmpeg in the Mac app

The Mac app includes `ffmpeg` and `ffprobe` from [FFmpeg](https://ffmpeg.org/) 8.1.4, built with [LAME](https://lame.sourceforge.io/) 3.100 linked in for MP3 encoding. Crate Dig runs them as separate programs; it doesn't link to them.

- FFmpeg is under the [GNU Lesser General Public License v2.1 or later](https://ffmpeg.org/legal.html). The app's build leaves out every GPL and non-free part, so the binaries are LGPL-2.1-or-later.
- LAME is under the [GNU Library General Public License v2 or later](https://lame.sourceforge.io/license.txt).
- Source: every release on GitHub carries the exact FFmpeg and LAME source tarballs the app was built from, next to the DMG. They're also at [ffmpeg.org/releases](https://ffmpeg.org/releases/ffmpeg-8.1.4.tar.xz) and [SourceForge](https://sourceforge.net/projects/lame/files/lame/3.100/lame-3.100.tar.gz).
- How it's built: [`desktop/scripts/build-ffmpeg.sh`](desktop/scripts/build-ffmpeg.sh) downloads both, checks them against pinned SHA-256 checksums and builds static arm64 binaries for macOS 15 or later. LAME is configured with `--disable-shared --enable-static --disable-frontend --disable-decoder`. FFmpeg is configured with:

  ```
  --cc=clang --disable-gpl --disable-nonfree --disable-version3 --disable-shared --enable-static
  --disable-everything --disable-autodetect --disable-network --disable-doc --disable-debug --disable-ffplay
  --enable-libmp3lame --enable-protocol=fd,file,pipe --enable-indev=lavfi
  --enable-demuxer=aac,aiff,caf,flac,image2,mov,mp3,ogg,pcm_f32le,wav
  --enable-decoder=aac,alac,flac,mjpeg,mp3,mp3float,opus,vorbis,wrapped_avframe,pcm_*
  --enable-parser=aac,flac,mjpeg,mpegaudio,opus,vorbis
  --enable-encoder=aac,alac,flac,libmp3lame,mjpeg,pcm_*
  --enable-muxer=aiff,flac,image2,ipod,mp3,null,pcm_f32le,pcm_s16le,wav
  --enable-filter=aevalsrc,aformat,anull,anullsrc,aresample,atrim,color,format,null,scale,trim
  ```

- Using your own: the binaries live in `Crate Dig.app/Contents/Resources/engine/bin`. Replace `ffmpeg` and `ffprobe` there with your own build (or a modified one built with the script), then re-sign the app with `codesign --force --deep --sign - "/Applications/Crate Dig.app"`. The engine uses whatever it finds there first.

## The Mac app

The app's page uses the [Svelte](https://svelte.dev/) 5.61.1 runtime (MIT). The app itself is built with [Tauri](https://tauri.app/) and these Rust crates:

| Licence | Crates | Names |
| --- | --- | --- |
| Apache-2.0 OR MIT | 134 | anyhow, base64, bit-set, bit-vec, bitflags, block-buffer, camino, cargo-platform, cfg-if, chrono, const-oid, cookie, core-foundation, core-foundation-sys, core-graphics, core-graphics-types, crc32fast, crossbeam-channel, crossbeam-utils, crypto-common, ctor, deranged, digest, dirs, dirs-sys, displaydoc, dtoa, dyn-clone, embed_plist, equivalent, erased-serde, errno, fastrand, fdeflate, flate2, fnv, foreign-types, foreign-types-macros, foreign-types-shared, form_urlencoded, futures-core, futures-io, futures-macro, futures-sink, futures-task, futures-util, getrandom, glob, hashbrown, heck, html5ever, http, hybrid-array, iana-time-zone, ident_case, idna, idna_adapter, indexmap, itoa, json-patch, jsonptr, keyboard-types, libc, lock_api, log, markup5ever, mime, muda, num-conv, num-traits, parking_lot, parking_lot_core, percent-encoding, pin-project-lite, png, powerfmt, proc-macro2, quote, regex, regex-automata, regex-syntax, reqwest, rustc-hash, scopeguard, semver, serde, serde-untagged, serde_core, serde_derive, serde_derive_internals, serde_json, serde_repr, serde_spanned, serde_with, serde_with_macros, serialize-to-javascript, serialize-to-javascript-impl, servo_arc, sha2, signal-hook, signal-hook-registry, siphasher, smallvec, stable_deref_trait, string_cache, swift-rs, syn, tauri, tauri-codegen, tauri-macros, tauri-runtime, tauri-runtime-wry, tauri-utils, tendril, thiserror, thiserror-impl, time, time-core, time-macros, toml, toml_datetime, toml_parser, toml_writer, tray-icon, typeid, typenum, url, utf8_iter, utf_types, uuid, web-time, web_atoms, window-vibrancy, wry |
| MIT | 34 | block2, bytes, cargo_metadata, cfb, darling, darling_core, darling_macro, derive_more, derive_more-impl, dom_query, ico, infer, mio, new_debug_unreachable, objc2, objc2-encode, objc2-foundation, phf, phf_generator, phf_macros, phf_shared, plist, precomputed-hash, quick-xml, schemars, schemars_derive, simd-adler32, slab, strsim, synstructure, tokio, urlpattern, winnow, zmij |
| Unicode-3.0 | 18 | icu_collections, icu_locale_core, icu_normalizer, icu_normalizer_data, icu_properties, icu_properties_data, icu_provider, litemap, potential_utf, tinystr, writeable, yoke, yoke-derive, zerofrom, zerofrom-derive, zerotrie, zerovec, zerovec-derive |
| Apache-2.0 OR MIT OR Zlib | 15 | dispatch2, miniz_oxide, objc2-app-kit, objc2-cloud-kit, objc2-core-data, objc2-core-foundation, objc2-core-graphics, objc2-core-location, objc2-core-text, objc2-exception-helper, objc2-quartz-core, objc2-ui-kit, objc2-user-notifications, objc2-web-kit, raw-window-handle |
| MPL-2.0 | 5 | cssparser, cssparser-macros, dtoa-short, option-ext, selectors |
| MIT OR Unlicense | 5 | aho-corasick, byteorder, memchr, same-file, walkdir |
| Apache-2.0 | 2 | sync_wrapper, tao |
| BSD-3-Clause | 2 | alloc-no-stdlib, alloc-stdlib |
| Zlib | 2 | foldhash, zlib-rs |
| 0BSD OR Apache-2.0 OR MIT | 1 | adler2 |
| (MIT OR Apache-2.0) AND Unicode-3.0 | 1 | unicode-ident |
| Apache-2.0 AND MIT | 1 | dpi |
| BSD-3-Clause OR MIT | 1 | brotli-decompressor |
| Apache-2.0 OR CC0-1.0 OR MIT-0 | 1 | dunce |
| BSD-3-Clause AND MIT | 1 | brotli |
