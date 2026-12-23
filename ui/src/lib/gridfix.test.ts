import { describe, expect, it } from "vitest";
import { fixLine, gridLine, moved, NO_FIX, nudged, retimed, toggled } from "./gridfix.svelte";
import { gridState } from "../test/fixtures";

describe("grid fixes", () => {
  it.each([
    [0, 1, 1],
    [16, 1, 16],
    [-16, -1, -16],
  ])("moves bar 1 from %i by %i to %i", (from, by, to) => {
    expect(moved({ ...NO_FIX, shift: from }, by).shift).toBe(to);
  });

  it.each([
    [0, 1, 0.005],
    [0.005, -1, 0],
    [0.25, 1, 0.25],
  ])("nudges from %f by %i steps to %f", (from, steps, to) => {
    expect(nudged({ ...NO_FIX, nudge: from }, steps).nudge).toBe(to);
  });

  it.each([
    [1, 2, 2],
    [2, 2, 2],
    [1, 0.5, 0.5],
    [0.5, 0.5, 0.5],
    [2, 0.5, 1],
  ])("retimes tempo %f by %f to %f", (from, factor, to) => {
    expect(retimed({ ...NO_FIX, tempo: from }, factor).tempo).toBe(to);
  });

  it.each([
    [true, true, false],
    [true, false, null],
    [false, true, null],
    [false, false, true],
  ])("with gridded %s and found %s, toggling sets deck to %s", (gridded, found, deck) => {
    expect(toggled(gridState({ gridded, found })).deck).toBe(deck);
  });

  it.each([
    [NO_FIX, "as Crate found it"],
    [{ shift: 1, nudge: -0.01, tempo: 2, deck: null }, "bar 1 1 beat later, 10 ms earlier, double tempo"],
    [{ shift: -2, nudge: 0.005, tempo: 0.5, deck: null }, "bar 1 2 beats earlier, 5 ms later, half tempo"],
  ])("describes %o as %s", (fix, line) => {
    expect(fixLine(fix)).toBe(line);
  });

  it.each([
    [null, "Checking the grid…"],
    [gridState({ analysed: false, gridded: false }), "Crate hasn't found this track's beat yet."],
    [gridState({ gridded: false }), "No grid on the deck."],
    [gridState(), "Grid 124.00 BPM, as Crate found it."],
  ])("sums up the grid as %s", (state, line) => {
    expect(gridLine(state)).toBe(line);
  });
});
