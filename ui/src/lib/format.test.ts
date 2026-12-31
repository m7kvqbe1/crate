import { describe as group, expect, it } from "vitest";
import {
  bigText,
  bpmRange,
  clock,
  crateName,
  describe,
  energyCells,
  groupBy,
  lengthLabel,
  litCells,
  stamp,
  styleTags,
  trackHover,
  trackLabel,
} from "./format";
import { track } from "../test/fixtures";

group("lengthLabel", () => {
  it.each([
    [20, "20 min"],
    [60, "1 h"],
    [90, "1 h 30 min"],
    [360, "6 h"],
  ])("shows %s minutes as %s", (minutes, expected) => {
    expect(lengthLabel(minutes)).toBe(expected);
  });
});

group("clock", () => {
  it.each([
    [0, "00:00"],
    [59.9, "00:59"],
    [61, "01:01"],
    [3599, "59:59"],
    [3661, "1:01:01"],
    [-4, "00:00"],
    [Number.NaN, "00:00"],
    [Number.POSITIVE_INFINITY, "00:00"],
  ])("shows %s seconds as %s", (seconds, shown) => {
    expect(clock(seconds)).toBe(shown);
  });
});

group("stamp", () => {
  it.each([
    [0, "00:00"],
    [245.4, "04:05"],
    [245.5, "04:06"],
    [59.9, "01:00"],
    [3599.5, "1:00:00"],
    [-4, "00:00"],
    [Number.NaN, "00:00"],
  ])("rounds %s seconds to %s, as the tracklist does", (seconds, shown) => {
    expect(stamp(seconds)).toBe(shown);
  });
});

group("bigText", () => {
  it("draws digits three rows tall in half blocks", () => {
    expect(bigText("10")).toEqual(["▄█  █▀█", " █  █ █", "▀▀▀ ▀▀▀"]);
  });

  it("keeps the colon narrow", () => {
    expect(bigText(":").map((row) => row.length)).toEqual([1, 1, 1]);
  });
});

group("energyCells", () => {
  it.each([
    [0, 0],
    [0.5, 4],
    [1, 8],
    [1.7, 8],
    [-1, 0],
  ])("lights %s as %s cells", (level, lit) => {
    expect(energyCells(level).filter((colour) => colour !== "off")).toHaveLength(lit);
  });

  it("runs green to yellow to red", () => {
    expect(energyCells(1)).toEqual([
      "lgreen",
      "lgreen",
      "lgreen",
      "lgreen",
      "yellow",
      "yellow",
      "lred",
      "lred",
    ]);
  });
});

it.each([
  [0.5, 16, 8],
  [0.04, 16, 1],
  [2, 16, 16],
])("lights %s of %s cells as %s", (share, width, lit) => {
  expect(litCells(share, width)).toBe(lit);
});

group("crateName", () => {
  it.each([
    ["Ambient · Abstract, Experimental · 91–155", "Ambient", "Abstract, Experimental"],
    ["Deep House · Dub · 120", "Deep House", "Dub"],
    ["Warm-up", "House", "Warm-up"],
    ["Late night · Dubby", "House", "Late night · Dubby"],
    ["House · Late night", "House", "Late night"],
    ["House", "House", "House"],
    ["Deep House · Dub · 120–125 (1)", "Deep House", "Dub (1)"],
    ["Deep House · Dub · 120–125 (2)", "Deep House", "Dub (2)"],
    ["Deep House · 122 (2)", "Deep House", "Deep House (2)"],
    ["Late night (2)", "House", "Late night (2)"],
  ])("shortens %s in %s to %s", (name, folder, shown) => {
    expect(crateName({ name, folder })).toBe(shown);
  });
});

group("bpmRange", () => {
  const tracks = {
    a: track({ bpm: 60.8, tempo: 121.6 }),
    b: track({ bpm: 126.2, tempo: 126.2 }),
    c: track({ bpm: 122, tempo: 122 }),
    slow: track({ tempo: 100 }),
    edge: track({ tempo: 137 }),
    fast: track({ tempo: 137.5 }),
    gridless: track({ bpm: 90 }),
    unknown: track({ bpm: 175 }),
    ...Object.fromEntries(
      Array.from({ length: 20 }, (_, index) => [`t${index}`, track({ bpm: 50, tempo: 100 + index })]),
    ),
  };

  it.each([
    [["a", "b", "c"], "122–126"],
    [["a", "c"], "122"],
    [["a", "c", "gridless"], "122"],
    [["a", "gridless"], "122"],
    [["a", "gridless", "unknown"], ""],
    [["gridless"], ""],
    [["slow", "edge"], "100–137"],
    [["slow", "fast"], ""],
    [["a", "c", "missing"], "122"],
    [["missing"], ""],
    [Array.from({ length: 20 }, (_, index) => `t${index}`), "102–118"],
    [[], ""],
  ])("spans the middle of the beat-grid tempos of %j as %s", (paths, range) => {
    expect(bpmRange(paths, tracks)).toBe(range);
  });
});

group("describe", () => {
  it("counts the tracks live and reads the style shares", () => {
    expect(
      describe("147 tracks, low energy. Styles: Ambient 100%, Experimental 59%, Drum n Bass 5%", 12),
    ).toEqual({
      summary: "12 tracks, low energy",
      styles: [
        { name: "Ambient", share: 1 },
        { name: "Experimental", share: 0.59 },
        { name: "Drum n Bass", share: 0.05 },
      ],
    });
  });

  it("lists a style once when two genres share its name", () => {
    expect(
      describe("8 tracks, mid energy. Styles: Electro 100%, Techno 67%, Electro 60%, House 46%", 8).styles,
    ).toEqual([
      { name: "Electro", share: 1 },
      { name: "Techno", share: 0.67 },
      { name: "House", share: 0.46 },
    ]);
  });

  it.each([
    ["", 1, "1 track"],
    ["Made by hand", 3, "3 tracks, Made by hand"],
    ["10 tracks, ordered by Camelot key", 9, "9 tracks, ordered by Camelot key"],
    ["9 tracks: the most driving, party-ready tracks", 8, "8 tracks: the most driving, party-ready tracks"],
    ["1 tracks: the most driving", 1, "1 track: the most driving"],
    ["40 tracks that didn't sit well with any group", 38, "38 tracks that didn't sit well with any group"],
    ["1 tracks that didn't sit well with any group", 1, "1 track that didn't sit well with any group"],
  ])("summarises %j with %s tracks", (description, count, summary) => {
    expect(describe(description, count)).toEqual({ summary, styles: [] });
  });
});

it.each([
  [track({ artist: "Moodymann", title: "Shades" }), "/m/x.mp3", "Moodymann — Shades"],
  [track({ artist: "", title: "Shades" }), "/m/x.mp3", "Shades"],
  [undefined, "/music/Unknown.flac", "Unknown.flac"],
])("labels a track", (found, path, label) => {
  expect(trackLabel(found, path)).toBe(label);
});

it.each([
  [
    track({ artist: "Moodymann", title: "Shades", folder: "Tunes" }),
    "/m/x.mp3",
    "Moodymann — Shades\nFolder: Tunes",
  ],
  [undefined, "/music/Unknown.flac", "/music/Unknown.flac"],
])("gives the full name and folder on hover", (found, path, hover) => {
  expect(trackHover(found, path)).toBe(hover);
});

it.each([
  [["Deep House"], "discogs", ["Deep House", "Soul"], ["discogs:Deep House", "heard:Soul"]],
  [[], "discogs", ["Techno", "Minimal"], ["heard:Techno", "heard:Minimal"]],
  [["Dub", "Dub Techno"], "discogs", ["dub techno"], ["discogs:Dub", "discogs:Dub Techno"]],
  [["Deep House", "Techno"], "genre", ["Soul"], ["genre:Deep House", "genre:Techno", "heard:Soul"]],
] as const)("tags the %j styles from %s before the heard %j", (styles, source, heard, shown) => {
  expect(
    styleTags(track({ styles: [...styles], style_source: source, heard: [...heard] })).map(
      (tag) => `${tag.source}:${tag.name}`,
    ),
  ).toEqual(shown);
});

it.each<[string[], [string, string[]][]]>([
  [[], []],
  [
    ["b1", "a1", "b2"],
    [
      ["b", ["b1", "b2"]],
      ["a", ["a1"]],
    ],
  ],
  [
    ["c1", "a1", "c2", "b1", "a2", "c3"],
    [
      ["c", ["c1", "c2", "c3"]],
      ["a", ["a1", "a2"]],
      ["b", ["b1"]],
    ],
  ],
])("groups %j in first-seen order of keys and items", (items, groups) => {
  expect(groupBy(items, (item) => item.slice(0, 1))).toEqual(groups);
});
