import { describe as group, expect, it } from "vitest";
import { track } from "../test/fixtures";
import {
  arrow,
  clicked,
  describeOrder,
  flipped,
  following,
  ordered,
  type Column,
  type Direction,
  type Order,
} from "./order";
import type { Track } from "./types";

const TRACKS: Record<string, Track> = {
  "/a.mp3": track({ artist: "moodymann", title: "Track 10", bpm: 124, key: "10A", energy: 0.3 }),
  "/b.mp3": track({ artist: "Kerri Chandler", title: "Track 2", bpm: 118, key: "2A", energy: 0.9 }),
  "/c.mp3": track({ artist: "Theo Parrish", title: "Track 1", bpm: 131, key: "2B", energy: 0.6 }),
  "/d.mp3": track({ artist: "", title: "", bpm: 120, key: null, energy: 0.5 }),
};
const LIST = ["/missing.mp3", "/a.mp3", "/b.mp3", "/c.mp3", "/d.mp3"];

group("ordering a list", () => {
  it.each<[Column, Direction, string[]]>([
    ["artist", "up", ["/b.mp3", "/a.mp3", "/c.mp3", "/missing.mp3", "/d.mp3"]],
    ["artist", "down", ["/c.mp3", "/a.mp3", "/b.mp3", "/missing.mp3", "/d.mp3"]],
    ["title", "up", ["/c.mp3", "/b.mp3", "/a.mp3", "/missing.mp3", "/d.mp3"]],
    ["bpm", "up", ["/b.mp3", "/d.mp3", "/a.mp3", "/c.mp3", "/missing.mp3"]],
    ["bpm", "down", ["/c.mp3", "/a.mp3", "/d.mp3", "/b.mp3", "/missing.mp3"]],
    ["key", "up", ["/b.mp3", "/c.mp3", "/a.mp3", "/missing.mp3", "/d.mp3"]],
    ["key", "down", ["/a.mp3", "/c.mp3", "/b.mp3", "/missing.mp3", "/d.mp3"]],
    ["energy", "down", ["/b.mp3", "/c.mp3", "/d.mp3", "/a.mp3", "/missing.mp3"]],
  ])("by %s %s puts tracks with nothing to order by last", (column, direction, expected) => {
    expect(ordered(LIST, { column, direction }, TRACKS)).toEqual(expected);
  });

  it.each<Direction>(["up", "down"])("keeps the list's own order for ties going %s", (direction) => {
    const tied = {
      "/x.mp3": track({ bpm: 120 }),
      "/y.mp3": track({ bpm: 120 }),
      "/z.mp3": track({ bpm: 120 }),
    };
    expect(ordered(["/y.mp3", "/z.mp3", "/x.mp3"], { column: "bpm", direction }, tied)).toEqual([
      "/y.mp3",
      "/z.mp3",
      "/x.mp3",
    ]);
  });

  it("leaves the list alone with no order", () => {
    expect(ordered(LIST, null, TRACKS)).toBe(LIST);
  });
});

group("clicking a heading", () => {
  it.each<[Order, Column, Order]>([
    [null, "bpm", { column: "bpm", direction: "up" }],
    [{ column: "bpm", direction: "up" }, "bpm", { column: "bpm", direction: "down" }],
    [{ column: "bpm", direction: "down" }, "bpm", null],
    [{ column: "bpm", direction: "down" }, "key", { column: "key", direction: "up" }],
  ])("from %o on %s gives %o", (order, column, expected) => {
    expect(clicked(order, column)).toEqual(expected);
  });
});

group("ordering from the keyboard", () => {
  it.each<[Order, Order]>([
    [null, { column: "artist", direction: "up" }],
    [
      { column: "artist", direction: "down" },
      { column: "title", direction: "up" },
    ],
    [
      { column: "key", direction: "up" },
      { column: "energy", direction: "up" },
    ],
    [{ column: "energy", direction: "down" }, null],
  ])("O after %o gives %o", (order, expected) => {
    expect(following(order)).toEqual(expected);
  });

  it.each<[Direction, Direction]>([
    ["up", "down"],
    ["down", "up"],
  ])("Shift+O turns %s into %s", (direction, expected) => {
    expect(flipped({ column: "bpm", direction })).toEqual({ column: "bpm", direction: expected });
  });
});

group("showing the order", () => {
  it.each<[Order, Column, string]>([
    [{ column: "key", direction: "up" }, "key", "▲"],
    [{ column: "key", direction: "down" }, "key", "▼"],
    [{ column: "key", direction: "up" }, "bpm", ""],
    [null, "key", ""],
  ])("marks %o on %s with %j", (order, column, expected) => {
    expect(arrow(order, column)).toBe(expected);
  });

  it.each<[Order, string]>([
    [{ column: "artist", direction: "up" }, "by artist, A to Z"],
    [{ column: "bpm", direction: "down" }, "by BPM, fastest first"],
    [{ column: "key", direction: "up" }, "by key, 1A to 12B"],
    [{ column: "energy", direction: "down" }, "by energy, highest first"],
    [null, ""],
  ])("describes %o as %j", (order, expected) => {
    expect(describeOrder(order)).toBe(expected);
  });
});
