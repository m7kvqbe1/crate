import { describe as group, expect, it } from "vitest";
import { seeded } from "../test/fixtures";
import { around, pick, rearrange, shuffled, slotted } from "./shuffle";

const LIST = ["a", "b", "c", "d", "e", "f", "g", "h"];
const SEEDS = [1, 7, 42, 1234, 99999];

function sorted(items: readonly string[]): string[] {
  return [...items].sort();
}

group("shuffling", () => {
  it.each(SEEDS)("returns every item once with seed %i", (seed) => {
    expect(sorted(shuffled(LIST, seeded(seed)))).toEqual(LIST);
  });

  it("follows the random source it's given", () => {
    const values = [0.9, 0.1, 0.5];
    const random = () => values.shift() ?? 0;
    expect(shuffled(["a", "b", "c"], random)).toEqual(["b", "c", "a"]);
  });

  it("orders the same way for the same seed and differently for another", () => {
    expect(shuffled(LIST, seeded(3))).toEqual(shuffled(LIST, seeded(3)));
    expect(shuffled(LIST, seeded(3))).not.toEqual(shuffled(LIST, seeded(4)));
  });

  it.each(SEEDS)("puts the current track first and the rest after it once with seed %i", (seed) => {
    const order = around("d", LIST, seeded(seed));
    expect(order[0]).toBe("d");
    expect(sorted(order)).toEqual(LIST);
  });

  it("starts with the current track even when it isn't in the list", () => {
    expect(sorted(around("z", ["a", "b"], seeded(1)))).toEqual(["a", "b", "z"]);
    expect(around("z", ["a", "b"], seeded(1))[0]).toBe("z");
  });
});

group("slotting new items in", () => {
  it.each([
    [0, ["new", "a", "b"]],
    [0.5, ["a", "new", "b"]],
    [0.99, ["a", "b", "new"]],
  ])("with a random %f puts the new item at %j", (value, expected) => {
    expect(slotted(["a", "b"], ["new"], () => value)).toEqual(expected);
  });
});

group("rearranging when the list changes", () => {
  const ORDER = ["c", "a", "e", "b", "d"];

  it.each(SEEDS)("keeps what's played and the order still to come with seed %i", (seed) => {
    const order = rearrange(ORDER, "a", ["a", "b", "c", "d", "e", "f", "g"], seeded(seed));
    expect(order.slice(0, 2)).toEqual(["c", "a"]);
    expect(order.slice(2).filter((path) => ["e", "b", "d"].includes(path))).toEqual(["e", "b", "d"]);
    expect(sorted(order.slice(2))).toEqual(["b", "d", "e", "f", "g"]);
  });

  it.each<[string, string[], string[]]>([
    ["drops tracks taken off the list", ["a", "b", "c"], ["c", "a", "b"]],
    ["keeps the same order for a re-sort", ["e", "d", "c", "b", "a"], ORDER],
    ["treats every track as still to come when the list loses the current one", ["b", "d"], ["b", "d"]],
  ])("%s", (_label, queue, expected) => {
    expect(rearrange(ORDER, "a", queue, seeded(1))).toEqual(expected);
  });
});

group("picking a track while shuffled", () => {
  it.each<[string, string, string[]]>([
    ["plays a track still to come next and keeps the history", "d", ["c", "a", "d", "e", "b"]],
    ["moves a track already played up to now", "c", ["a", "c", "e", "b", "d"]],
  ])("%s", (_label, path, expected) => {
    expect(pick(["c", "a", "e", "b", "d"], "a", path, ["a", "b", "c", "d", "e"], seeded(1))).toEqual(
      expected,
    );
  });

  it("starts a fresh history from a different list", () => {
    const order = pick(["c", "a", "e"], "a", "x", ["x", "y", "z"], seeded(5));
    expect(order[0]).toBe("x");
    expect(sorted(order)).toEqual(["x", "y", "z"]);
  });
});
