import { expect, it } from "vitest";
import { freeName, shifted } from "./runs";

it.each<[string[], string[], -1 | 1, string[]]>([
  [["a", "b", "c"], ["b"], -1, ["b", "a", "c"]],
  [["a", "b", "c"], ["b"], 1, ["a", "c", "b"]],
  [["a", "b", "c"], ["a"], -1, ["a", "b", "c"]],
  [["a", "b", "c"], ["c"], 1, ["a", "b", "c"]],
  [["a", "b", "c", "d"], ["b", "c"], -1, ["b", "c", "a", "d"]],
  [["a", "b", "c", "d"], ["a", "c"], 1, ["b", "a", "d", "c"]],
  [["a", "b", "c", "d"], ["a", "b", "d"], -1, ["a", "b", "d", "c"]],
])("moves %j's %j by %i", (tracks, moving, offset, expected) => {
  expect(shifted(tracks, moving, offset)).toEqual(expected);
});

it.each<[string, string[], string]>([
  ["Sunday", [], "Sunday"],
  ["Sunday", ["Monday"], "Sunday"],
  ["Sunday", ["sunday "], "Sunday 2"],
  ["Sunday", ["Sunday", "Sunday 2"], "Sunday 3"],
])("names %s free of %j", (name, taken, expected) => {
  expect(freeName(name, taken)).toBe(expected);
});
