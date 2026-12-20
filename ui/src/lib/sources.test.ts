import { describe as group, expect, it } from "vitest";
import { setupStatus } from "../test/fixtures";
import { ApiError } from "./api";
import { modelLine, problemText, shortPath } from "./sources.svelte";

const models = setupStatus().models;
const twoModels = [
  { name: "discogs-effnet-bsdynamic-1.onnx", present: true, bytes: 18_000_000 },
  { name: "discogs-effnet-bsdynamic-1.json", present: false, bytes: null },
  { name: "mood_party-discogs-effnet-1.onnx", present: true, bytes: 500_000 },
  { name: "mood_party-discogs-effnet-1.json", present: true, bytes: 3_000 },
];

group("setup", () => {
  it.each([
    ["/Users/dj/Music", 20, "/Users/dj/Music"],
    ["/Users/dj/Music/Tunes/House", 12, "…Tunes/House"],
  ])("shortens %s to %s", (path, width, expected) => {
    expect(shortPath(path, width)).toBe(expected);
  });

  it.each([
    [models, "Ready"],
    [{ ...models, ready: false, files: twoModels }, "1 of 2 models missing"],
    [
      {
        ...models,
        ready: false,
        files: twoModels.map((file) => ({ ...file, present: false, bytes: null })),
      },
      "2 of 2 models missing",
    ],
    [
      {
        ...models,
        ready: false,
        job: {
          state: "running" as const,
          done: 2,
          total: 8,
          current: "mood_party-discogs-effnet-1",
          error: null,
        },
      },
      "Downloading 3 of 8: mood_party-discogs-effnet-1",
    ],
    [
      {
        ...models,
        ready: false,
        job: { state: "failed" as const, done: 2, total: 8, current: null, error: "stalled" },
      },
      "The download failed: stalled",
    ],
  ])("describes the models as %j", (status, expected) => {
    expect(modelLine(status)).toBe(expected);
  });

  it.each([
    [new ApiError(400, "can't find the folder /nope"), "Can't find the folder /nope"],
    [new ApiError(0, "The crate server isn't answering"), "Crate isn't answering. Is it still running?"],
    [new Error("boom"), "Crate isn't answering. Is it still running?"],
  ])("explains %s", (error, expected) => {
    expect(problemText(error)).toBe(expected);
  });
});
