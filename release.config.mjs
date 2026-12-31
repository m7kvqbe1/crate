export default {
  branches: ["main"],
  tagFormat: "v${version}-beta",
  plugins: [
    [
      "@semantic-release/commit-analyzer",
      {
        preset: "conventionalcommits",
        releaseRules: [{ breaking: true, release: "minor" }],
      },
    ],
    [
      "@semantic-release/release-notes-generator",
      {
        preset: "conventionalcommits",
        writerOpts: {
          finalizeContext: (context) => ({
            ...context,
            version: `${context.version}-beta`,
          }),
        },
      },
    ],
    [
      "@semantic-release/exec",
      {
        prepareCmd: "sh desktop/scripts/bundle.sh ${nextRelease.version}-beta",
      },
    ],
    [
      "@semantic-release/github",
      {
        assets: [
          {
            path: "desktop/src-tauri/target/release/bundle/dmg/Crate_*.dmg",
            name: "Crate_aarch64.dmg",
            label:
              "Crate ${nextRelease.version}-beta for Apple silicon Macs (DMG)",
          },
          {
            path: "desktop/src-tauri/target/release/bundle/macos/Crate.app.tar.gz",
            label:
              "Crate ${nextRelease.version}-beta for the app to install as a new version",
          },
          {
            path: "desktop/src-tauri/target/release/bundle/macos/Crate.app.tar.gz.sig",
            label: "Signature of Crate.app.tar.gz",
          },
          {
            path: "desktop/build/latest.json",
            label: "Where the app looks for a new version",
          },
          {
            path: "desktop/build/ffmpeg/ffmpeg-*.tar.xz",
            label: "Source of the FFmpeg the app includes (LGPL-2.1-or-later)",
          },
          {
            path: "desktop/build/ffmpeg/lame-*.tar.gz",
            label: "Source of the LAME the app includes (LGPL-2.0-or-later)",
          },
        ],
        successComment: false,
        failComment: false,
        releasedLabels: false,
      },
    ],
  ],
};
