import { describe as group, expect, it } from "vitest";
import { centred, rowsInView, scrolledTo, type Rows } from "./rows";

group("rowsInView", () => {
  it.each<[string, number, number, number, Rows]>([
    ["at the top of a list", 400, 0, 320, { from: 0, to: 40 }],
    ["in the middle", 400, 3200, 320, { from: 180, to: 240 }],
    ["part-way into a row", 400, 3208, 320, { from: 180, to: 241 }],
    ["at the end", 400, 6080, 320, { from: 360, to: 400 }],
    ["past the end of a list that got shorter", 100, 6080, 320, { from: 60, to: 100 }],
    ["in a list shorter than the view", 10, 0, 320, { from: 0, to: 10 }],
    ["in an empty list", 0, 0, 320, { from: 0, to: 0 }],
  ])("draws the rows in view and 20 either side %s", (_label, count, top, height, expected) => {
    expect(rowsInView(count, top, height)).toEqual(expected);
  });
});

group("scrolledTo", () => {
  it.each<[string, number, number, number, number]>([
    ["above the view", 10, 800, 320, 160],
    ["partly above the view", 49, 790, 320, 784],
    ["below the view", 100, 0, 320, 1296],
    ["partly below the view", 20, 8, 320, 16],
    ["already in the view", 25, 320, 320, 320],
    ["on the view's last line", 39, 320, 320, 320],
  ])("scrolls just far enough to show a row %s", (_label, index, top, height, expected) => {
    expect(scrolledTo(index, top, height)).toBe(expected);
  });
});

group("centred", () => {
  it.each<[string, number, number, number]>([
    ["row 0", 0, 320, 0],
    ["a row near the start", 4, 320, 0],
    ["a row in the middle", 100, 320, 1440],
    ["a row in a view that isn't whole rows", 100, 330, 1440],
  ])("puts %s as near the middle as it can go", (_label, index, height, expected) => {
    expect(centred(index, height)).toBe(expected);
  });
});
