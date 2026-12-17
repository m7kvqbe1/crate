import { describe as group, expect, it } from "vitest";
import { usbPlan } from "../test/fixtures";
import type { UsbJob, Volume } from "./types";
import { estimate, fits, needs, outcome, progressLine, size, volumeLine } from "./usb.svelte";

const stick: Volume = {
  id: "6E5F-1A2B",
  path: "/Volumes/TOMDJ",
  name: "TOMDJ",
  filesystem: "FAT32",
  size: 250_000_000_000,
  free: 41_200_000_000,
  usable: true,
  reason: null,
  warnings: [],
  needed: { aiff: 38_000_000_000, mp3: 14_200_000_000 },
};

function job(overrides: Partial<UsbJob> = {}): UsbJob {
  return {
    state: "running",
    check: false,
    target: "/Volumes/TOMDJ",
    format: "aiff",
    stick: null,
    step: null,
    done: 0,
    total: 0,
    current: null,
    started: "2026-12-15T21:00:00",
    finished: null,
    error: null,
    dropping: 0,
    plan: null,
    warnings: [],
    left_off: 0,
    log: [],
    ...overrides,
  };
}

group("usb sticks", () => {
  it.each([
    [0, "0 bytes"],
    [999, "999 bytes"],
    [1_500, "1.5 KB"],
    [820_000_000, "820 MB"],
    [41_200_000_000, "41 GB"],
    [9_400_000_000, "9.4 GB"],
    [206_000_000_000, "206 GB"],
    [2_000_000_000_000, "2.0 TB"],
  ])("sizes %d bytes as %s", (bytes, expected) => {
    expect(size(bytes)).toBe(expected);
  });

  it.each([
    [38_000_000_000, false, "Needs about 38 GB"],
    [37_400_000_000, true, "Needs 37 GB"],
    [0, false, "No new music to copy (writing still updates the playlists)"],
    [0, true, "No new music to copy (writing still updates the playlists)"],
  ])("says a write of %d bytes (checked: %s) as %s", (bytes, checked, expected) => {
    expect(needs(bytes, checked)).toBe(expected);
  });

  it.each([
    [109_000_000, "about 109 MB"],
    [0, "no new music"],
  ])("estimates %d bytes as %s", (bytes, expected) => {
    expect(estimate(bytes)).toBe(expected);
  });

  it("describes a stick", () => {
    expect(volumeLine(stick)).toBe("FAT32 · 250 GB · 41 GB free");
  });

  it.each([
    [41_200_000_000, true],
    [41_200_000_001, false],
  ])("knows whether %d bytes fit", (needed, expected) => {
    expect(fits(needed, stick)).toBe(expected);
  });

  it.each([
    [job(), "Starting…"],
    [job({ check: true }), "Checking…"],
    [job({ step: "Copying music", done: 1204, total: 4565 }), "Copying music · 1,204 of 4,565"],
    [job({ step: "Writing the library" }), "Writing the library"],
  ])("describes progress as %#", (running, expected) => {
    expect(progressLine(running)).toBe(expected);
  });

  it.each([
    [job({ state: "done" }), { text: "Written to TOMDJ. Eject it before you unplug it.", tone: "ok" }],
    [
      job({ state: "done", warnings: ["/music/a.flac is missing"], left_off: 1 }),
      { text: "Written to TOMDJ, but 1 track was left off: see USB", tone: "error" },
    ],
    [
      job({ state: "done", warnings: ["/music/a.flac is missing", "/music/b.flac is missing"], left_off: 2 }),
      { text: "Written to TOMDJ, but 2 tracks were left off: see USB", tone: "error" },
    ],
    [
      job({ state: "done", check: true, plan: usbPlan() }),
      { text: "Checked TOMDJ: see USB for what a write would do", tone: "ok" },
    ],
    [
      job({
        state: "done",
        check: true,
        plan: usbPlan({ problems: ["TOMDJ needs 52 GB but has 41 GB free"] }),
      }),
      { text: "TOMDJ can't be written yet: see USB", tone: "error" },
    ],
    [job({ state: "failed", error: "The stick is full" }), { text: "The stick is full", tone: "error" }],
    [job({ state: "failed" }), { text: "Couldn't write to TOMDJ", tone: "error" }],
    [
      job({ state: "failed", error: "rekordbox is running: quit it first" }),
      { text: "Rekordbox is running: quit it first", tone: "error" },
    ],
    [
      job({ state: "stopped" }),
      {
        text: "Stopped writing TOMDJ. It still has the crates from its last write, if it had one. Write again to carry on.",
        tone: "error",
      },
    ],
    [job({ state: "stopped", check: true }), { text: "Stopped checking TOMDJ.", tone: "ok" }],
    [
      job({ state: "idle" }),
      {
        text: "Crate Dig restarted before TOMDJ was written. It still has the crates from its last write, if it had one. Write again to carry on.",
        tone: "error",
      },
    ],
    [
      job({ state: "idle", check: true }),
      { text: "Crate Dig restarted before it finished checking TOMDJ.", tone: "error" },
    ],
    [job({ state: "running" }), null],
  ])("reports the end of a write as %#", (finished, expected) => {
    expect(outcome(finished, "TOMDJ")).toEqual(expected);
  });
});
