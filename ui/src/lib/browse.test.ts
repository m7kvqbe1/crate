import { describe as group, expect, it } from "vitest";
import { artists, found, fold, haystacks } from "./browse";
import { track } from "../test/fixtures";
import type { Track } from "./types";

function library(tagged: [string, Partial<Track>][]): Record<string, Track> {
  return Object.fromEntries(tagged.map(([path, overrides]) => [path, track(overrides)]));
}

group("fold", () => {
  it.each([
    ["Kiri VALE", "kiri vale"],
    ["Élodie Brün", "elodie brun"],
    ["Søren Holm", "soren holm"],
    ["Kæmpe Lys", "kaempe lys"],
    ["Cœur Noir", "coeur noir"],
    ["Straßenlicht", "strassenlicht"],
    ["ŁUKASZ PTAK", "lukasz ptak"],
    ["Đura Ilić", "dura ilic"],
    ["Ðrift", "drift"],
    ["Þoka", "thoka"],
    ["Pépé's Bar", "pepes bar"],
    ["Ocelot’s Den", "ocelots den"],
    ["M.O.T.H.", "moth"],
    ["Dr. Ocelot", "dr ocelot"],
    ["Kiko-Ra & the  Wrens!", "kiko ra the wrens"],
    ["***", "***"],
    [" ", ""],
  ])("folds %j to %j", (name, folded) => {
    expect(fold(name)).toBe(folded);
  });
});

group("artists", () => {
  it.each<[string, [string, Partial<Track>][], string[]]>([
    ["gives an empty library no lists", [], []],
    [
      "joins spellings under the most common one",
      [
        ["/1", { artist: "Soren Holm" }],
        ["/2", { artist: "Søren Holm" }],
        ["/3", { artist: "SØREN HOLM" }],
        ["/4", { artist: "Søren Holm" }],
      ],
      ["All tracks: /1 /2 /3 /4", "Søren Holm: /1 /2 /3 /4"],
    ],
    [
      "breaks a tie with the spelling that comes first A to Z",
      [
        ["/1", { artist: "Ocelot Inc." }],
        ["/2", { artist: "Ocelot Inc" }],
      ],
      ["All tracks: /1 /2", "Ocelot Inc: /1 /2"],
    ],
    [
      "breaks a tie in capitals and accents with the plainest spelling",
      [
        ["/1", { artist: "SØREN HOLM" }],
        ["/2", { artist: "Soren Holm" }],
      ],
      ["All tracks: /1 /2", "Soren Holm: /1 /2"],
    ],
    [
      "breaks that tie the same way whichever spelling the library lists first",
      [
        ["/1", { artist: "Soren Holm" }],
        ["/2", { artist: "SØREN HOLM" }],
      ],
      ["All tracks: /1 /2", "Soren Holm: /1 /2"],
    ],
    [
      "keeps a joint credit as tagged",
      [
        ["/1", { artist: "Kiri Vale & Ocelot" }],
        ["/2", { artist: "Kiri Vale" }],
      ],
      ["All tracks: /2 /1", "Kiri Vale: /2", "Kiri Vale & Ocelot: /1"],
    ],
    [
      "lists tracks with no artist only in All tracks, last",
      [
        ["/1", { artist: "" }],
        ["/2", { artist: "Wren" }],
        ["/3", { artist: " " }],
      ],
      ["All tracks: /2 /1 /3", "Wren: /2"],
    ],
    [
      "orders an artist's tracks by folder, then path",
      [
        ["/10", { artist: "Wren", folder: "Wren - Night" }],
        ["/9", { artist: "Wren", folder: "Wren - Dawn" }],
        ["/2", { artist: "Wren", folder: "Wren - Night" }],
        ["/11", { artist: "Wren", folder: "Wren - Dawn" }],
      ],
      ["All tracks: /9 /11 /2 /10", "Wren: /9 /11 /2 /10"],
    ],
    [
      "orders artists A to Z with numbers by value",
      [
        ["/1", { artist: "Ébène" }],
        ["/2", { artist: "10 Wrens" }],
        ["/3", { artist: "abel" }],
        ["/4", { artist: "2 Wrens" }],
      ],
      ["All tracks: /4 /2 /3 /1", "2 Wrens: /4", "10 Wrens: /2", "abel: /3", "Ébène: /1"],
    ],
  ])("%s", (_, tagged, listed) => {
    expect(artists(library(tagged)).map((list) => `${list.name}: ${list.tracks.join(" ")}`)).toEqual(listed);
  });

  it("gives each list an id that stays the same across spellings and reloads", () => {
    const lists = artists(
      library([
        ["/1", { artist: "Kiri Vale & Ocelot" }],
        ["/2", { artist: "SØREN HOLM" }],
      ]),
    );
    expect(lists.map((list) => `${list.folder}/${list.id}`)).toEqual([
      "/all",
      "Artists/artist-kiri%20vale%20ocelot",
      "Artists/artist-soren%20holm",
    ]);
  });
});

it.each<[string, string, Partial<Track>]>([
  [
    "/m/Night/01 Ocelot.flac",
    "kiri vale dawn night 01 ocelot",
    { artist: "Kiri Vale", title: "Dawn", folder: "Night" },
  ],
  [
    "/m/Straße.mp3",
    "soren holm pepes bar oeuvres strasse",
    { artist: "SØREN HOLM", title: "Pépé's Bar", folder: "Œuvres" },
  ],
  ["/m/no extension", "no extension", { artist: "", title: "", folder: "" }],
])("searches %j by its artist, title, folder and file name as %j", (path, haystack, overrides) => {
  expect(haystacks(library([[path, overrides]])).get(path)).toBe(haystack);
});

group("found", () => {
  const tracks = library([
    ["/c/1.mp3", { artist: "Søren Holm", title: "Fjord", folder: "Coast" }],
    ["/w/swim.mp3", { artist: "Kiri Vale & Ocelot", title: "Night", folder: "Water" }],
    ["/s/2.mp3", { artist: "Kiri Vale", title: "Dawn", folder: "Singles" }],
    ["/s/3.mp3", { artist: "Kiri Vale", title: "Dusk", folder: "Singles" }],
  ]);
  const lists = artists(tracks);

  it.each(["", "  ", "!!!", "– ’ ."])("returns the lists unchanged for %j", (search) => {
    expect(found(lists, haystacks(tracks), search)).toBe(lists);
  });

  it.each([
    ["SØREN", ["All tracks: /c/1.mp3", "Søren Holm: /c/1.mp3"]],
    ["night OCELOT", ["All tracks: /w/swim.mp3"]],
    ["coast", ["All tracks: /c/1.mp3"]],
    ["swim", ["All tracks: /w/swim.mp3"]],
    ["dawn kiri", ["All tracks: /s/2.mp3"]],
    [
      "vale kiri",
      [
        "All tracks: /s/2.mp3 /s/3.mp3 /w/swim.mp3",
        "Kiri Vale: /s/2.mp3 /s/3.mp3",
        "Kiri Vale & Ocelot: /w/swim.mp3",
      ],
    ],
    ["zzz", ["All tracks: "]],
  ])(
    "keeps All tracks first with every track that has each word of %j, and the artists named by them",
    (search, listed) => {
      expect(
        found(lists, haystacks(tracks), search).map((list) => `${list.name}: ${list.tracks.join(" ")}`),
      ).toEqual(listed);
    },
  );
});
