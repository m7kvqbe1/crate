import { describe as group, expect, it } from "vitest";
import type { Zoom } from "./types";
import { isZoom, percent, stepZoom, type ZoomStep } from "./zoom";

group("stepZoom", () => {
  it.each<[Zoom, ZoomStep, Zoom | null]>([
    [1, "in", 1.25],
    [1.25, "in", 1.5],
    [1.75, "in", 2],
    [2, "in", null],
    [2, "out", 1.75],
    [1.25, "out", 1],
    [1, "out", null],
    [1.75, "reset", 1],
    [1, "reset", null],
  ])("goes from %s %s to %s", (current, step, expected) => {
    expect(stepZoom(current, step)).toBe(expected);
  });
});

group("isZoom", () => {
  it.each<[unknown, boolean]>([
    [1, true],
    [1.25, true],
    [1.5, true],
    [1.75, true],
    [2, true],
    [1.1, false],
    [3, false],
    ["1.5", false],
    [true, false],
    [Number.NaN, false],
    [null, false],
  ])("treats %j as a zoom: %s", (value, expected) => {
    expect(isZoom(value)).toBe(expected);
  });
});

group("percent", () => {
  it.each<[Zoom, string]>([
    [1, "100%"],
    [1.25, "125%"],
    [1.75, "175%"],
    [2, "200%"],
  ])("names %s as %s", (level, name) => {
    expect(percent(level)).toBe(name);
  });
});
