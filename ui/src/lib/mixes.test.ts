import { describe as group, expect, it } from "vitest";
import { mixDocument } from "../test/fixtures";
import {
  adjustments,
  clampMinutes,
  defaultName,
  jobLine,
  mixLength,
  mixPath,
  optionsFrom,
  type MixForm,
} from "./mixes.svelte";
import type { MixJob } from "./types";

function form(overrides: Partial<MixForm> = {}): MixForm {
  return {
    family: "Techno",
    minutes: 60,
    arc: "peak",
    start: null,
    seed: 0,
    name: "",
    preview: false,
    ...overrides,
  };
}

function job(overrides: Partial<MixJob>): MixJob {
  return { state: "running", stage: "", share: 0, mix: null, error: null, ...overrides };
}

group("making mixes", () => {
  it.each([
    [60, 60],
    [64, 60],
    [65, 70],
    [5, 20],
    [500, 120],
    [0, 60],
    [Number.NaN, 60],
  ])("rounds %s minutes to %s", (minutes, expected) => {
    expect(clampMinutes(minutes)).toBe(expected);
  });

  it("names a mix after its family and arc", () => {
    expect(defaultName(form())).toBe("Techno peak");
  });

  it("sends tidy options", () => {
    expect(
      optionsFrom(form({ minutes: 73, seed: -2.5, name: "  ", start: "/music/a.mp3", preview: true })),
    ).toEqual({
      family: "Techno",
      minutes: 70,
      arc: "peak",
      start: "/music/a.mp3",
      seed: 0,
      preview: true,
      name: null,
    });
    expect(optionsFrom(form({ seed: 7.9, name: " Sunday " }))).toMatchObject({ seed: 7, name: "Sunday" });
  });

  it.each([
    [job({ stage: "rendering", share: 0.424 }), "Techno peak", "Making Techno peak · Rendering · 42%"],
    [job({ stage: "planning" }), "", "Planning · 0%"],
    [job({}), "", "Starting · 0%"],
    [
      job({ state: "failed", stage: "rendering", error: "disk full" }),
      "",
      "The last mix failed while rendering: disk full",
    ],
    [job({ state: "failed" }), "", "The last mix failed while starting: unknown error"],
    [job({ state: "done" }), "Techno peak", ""],
    [job({ state: "idle" }), "", ""],
  ])("describes %j", (state, making, expected) => {
    expect(jobLine(state, making)).toBe(expected);
  });

  it.each([
    [{ stretch: 3.24, shift: 0 }, [{ label: "Stretch", value: "+3.2%" }]],
    [{ stretch: -0.02, shift: 0 }, []],
    [
      { stretch: -1.6, shift: -1 },
      [
        { label: "Stretch", value: "−1.6%" },
        { label: "Pitch", value: "−1 semitone" },
      ],
    ],
    [{ stretch: 0, shift: 2 }, [{ label: "Pitch", value: "+2 semitones" }]],
  ])("explains the adjustments in %j", (track, expected) => {
    expect(adjustments(track)).toEqual(expected);
  });

  it.each([
    [{ seconds: 480 }, 480],
    [{ seconds: null }, 480],
    [{ seconds: null, tracks: [] }, 1],
  ])("measures a mix with %j as %s seconds", (overrides, expected) => {
    expect(mixLength({ ...mixDocument(), ...overrides })).toBe(expected);
  });
});

group("finding a mix on disk", () => {
  it.each([
    ["mix.mp3", "/mixes/20261215-house/mix.mp3"],
    [null, "/mixes/20261215-house"],
  ])("points %s at %s", (file, expected) => {
    expect(mixPath({ file, folder: "/mixes/20261215-house" })).toBe(expected);
  });
});
