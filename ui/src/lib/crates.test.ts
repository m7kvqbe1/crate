import { describe as group, expect, it } from "vitest";
import {
  createCrate,
  dissolveCrate,
  editCrate,
  folderNames,
  matchesFilter,
  mergeCrate,
  moveTracks,
  neighbour,
  newCrateFolder,
  sortByBpm,
  UNSORTED,
} from "./crates";
import type { Playlist } from "./types";
import { track } from "../test/fixtures";

const tracks = {
  slow: track({ bpm: 100 }),
  mid: track({ bpm: 120 }),
  fast: track({ bpm: 140 }),
  quick: track({ bpm: 130 }),
};

function crate(id: string, paths: string[], folder = "House"): Playlist {
  return { id, name: `${folder} · ${id}`, folder, description: "", tracks: paths };
}

function contents(crates: Playlist[]): Record<string, string[]> {
  return Object.fromEntries(crates.map((each) => [each.id, each.tracks]));
}

it("sorts by tempo, unknown tracks first", () => {
  expect(sortByBpm(["fast", "nope", "slow", "mid"], tracks)).toEqual(["nope", "slow", "mid", "fast"]);
});

group("moveTracks", () => {
  const crates = [crate("a", ["slow", "fast"]), crate("b", ["mid"])];

  it("moves tracks into the target sorted by tempo", () => {
    expect(contents(moveTracks(crates, ["fast"], "b", tracks))).toEqual({ a: ["slow"], b: ["mid", "fast"] });
  });

  it("drops crates it empties unless asked to keep one", () => {
    expect(contents(moveTracks(crates, ["mid"], "a", tracks))).toEqual({ a: ["slow", "mid", "fast"] });
    expect(contents(moveTracks(crates, ["mid"], "a", tracks, "b"))).toEqual({
      a: ["slow", "mid", "fast"],
      b: [],
    });
  });

  it("creates Unsorted when it is the target", () => {
    const moved = moveTracks(crates, ["mid"], UNSORTED, tracks);
    expect(moved.at(-1)).toMatchObject({
      id: UNSORTED,
      name: "Unsorted",
      folder: "Unsorted",
      tracks: ["mid"],
    });
  });

  it("leaves the original crates untouched", () => {
    moveTracks(crates, ["fast"], "b", tracks);
    expect(contents(crates)).toEqual({ a: ["slow", "fast"], b: ["mid"] });
  });

  it("does not duplicate tracks already in the target", () => {
    expect(contents(moveTracks(crates, ["mid"], "b", tracks)).b).toEqual(["mid"]);
  });
});

group("mergeCrate", () => {
  const crates = [crate("a", ["slow", "fast"]), crate("b", ["mid"])];

  it("moves every track over and drops the source", () => {
    expect(contents(mergeCrate(crates, "a", "b", tracks))).toEqual({ b: ["slow", "mid", "fast"] });
  });

  it.each([
    ["a", "a"],
    ["missing", "b"],
  ])("ignores merging %s into %s", (source, target) => {
    expect(mergeCrate(crates, source, target, tracks)).toBe(crates);
  });
});

group("dissolveCrate", () => {
  it("moves the tracks to Unsorted", () => {
    const crates = [crate("a", ["slow"]), crate(UNSORTED, ["fast"], "Unsorted")];
    expect(contents(dissolveCrate(crates, "a", tracks))).toEqual({ [UNSORTED]: ["slow", "fast"] });
  });

  it("will not dissolve Unsorted", () => {
    const crates = [crate(UNSORTED, ["fast"], "Unsorted")];
    expect(dissolveCrate(crates, UNSORTED, tracks)).toBe(crates);
  });
});

group("createCrate", () => {
  it("makes a crate from the tracks", () => {
    const made = createCrate(
      [crate("a", ["slow", "mid"])],
      ["mid"],
      "mine-1",
      { name: " Late ", folder: "" },
      tracks,
    );
    expect(made).toEqual([
      { ...crate("a", ["slow"]) },
      { id: "mine-1", name: "Late", folder: "Unfiled", description: "Made by hand", tracks: ["mid"] },
    ]);
  });

  it("keeps an empty new crate", () => {
    expect(createCrate([], [], "mine-2", { name: "", folder: "Deep" }, tracks)).toEqual([
      { id: "mine-2", name: "New crate", folder: "Deep", description: "Made by hand", tracks: [] },
    ]);
  });
});

group("editCrate", () => {
  it.each([
    [
      { name: "Dubby", folder: "Deep House" },
      { name: "Dubby", folder: "Deep House" },
    ],
    [
      { name: "  ", folder: "  " },
      { name: "House · a", folder: "Unfiled" },
    ],
    [
      { name: " a ", folder: "Techno" },
      { name: "House · a", folder: "Techno" },
    ],
  ])("applies %j", (fields, expected) => {
    expect(editCrate([crate("a", ["slow"])], "a", fields)[0]).toMatchObject(expected);
  });

  it("changes nothing when the name and folder stay as they were", () => {
    const crates = [crate("a", ["slow"])];
    expect(editCrate(crates, "a", { name: "a", folder: "House" })).toBe(crates);
  });

  it.each([
    [
      { name: "Dubby", folder: "House" },
      { auto_name: false, auto_folder: true },
    ],
    [
      { name: "a", folder: "Warm-up" },
      { auto_name: true, auto_folder: false },
    ],
    [
      { name: "Dubby", folder: "Warm-up" },
      { auto_name: false, auto_folder: false },
    ],
  ])("stops renaming what you type in %j", (fields, expected) => {
    const named = { ...crate("a", ["slow"]), auto_name: true, auto_folder: true };
    expect(editCrate([named], "a", fields)[0]).toMatchObject(expected);
  });

  it("leaves crates you named untouched", () => {
    expect(editCrate([crate("a", ["slow"])], "a", { name: "Dubby", folder: "House" })[0]).not.toHaveProperty(
      "auto_name",
    );
  });
});

it("lists folders once, alphabetically", () => {
  expect(
    folderNames([crate("a", [], "Techno"), crate("b", [], "Ambient"), crate("c", [], "Techno")]),
  ).toEqual(["Ambient", "Techno"]);
});

it("doesn't suggest Unsorted as a folder", () => {
  expect(folderNames([crate("a", [], "Techno"), crate(UNSORTED, [], "Unsorted")])).toEqual(["Techno"]);
});

it.each<[string, Playlist | null, string]>([
  ["the open crate's folder", crate("a", [], "Techno"), "Techno"],
  ["Unfiled from Unsorted", { ...crate(UNSORTED, [], "Unsorted"), name: "Unsorted" }, "Unfiled"],
  ["Unfiled with no crate open", null, "Unfiled"],
])("starts a new crate in %s", (_label, open, expected) => {
  expect(newCrateFolder(open)).toBe(expected);
});

group("neighbour", () => {
  const before = [crate("a", []), crate("b", []), crate("c", [])];

  it.each<[string, string[], string | null]>([
    ["b", ["a", "c"], "c"],
    ["c", ["a", "b"], "b"],
    ["a", [], null],
  ])("after removing %s from the list, lands on the next survivor", (removed, kept, expected) => {
    const after = before.filter((each) => kept.includes(each.id));
    expect(neighbour(before, after, removed)).toBe(expected);
  });
});

it.each([
  ["", true],
  ["amb", true],
  ["ambient abstract", true],
  ["HOUSE", false],
  ["abstract jazz", false],
])("matches %j against a crate", (filter, expected) => {
  expect(matchesFilter({ name: "Ambient · Abstract", folder: "Ambient" }, filter)).toBe(expected);
});

it.each([
  ["tempo", true],
  ["tempo 120", true],
  ["mix 123", true],
  ["tempo 130", false],
])("matches %j against a tempo playlist by its folder label too", (filter, expected) => {
  expect(matchesFilter({ name: "120–123 BPM", folder: "Mix" }, filter)).toBe(expected);
});
