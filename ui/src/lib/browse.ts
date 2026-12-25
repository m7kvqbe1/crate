import { groupBy } from "./format";
import { COLLATOR } from "./order";
import type { Playlist, Track } from "./types";

type Entry = [string, Track];

const ALL = "all";
const SPELLING = new Intl.Collator("en-GB", { numeric: true });
const LETTERS: Record<string, string> = {
  ø: "o",
  æ: "ae",
  œ: "oe",
  ß: "ss",
  ł: "l",
  đ: "d",
  ð: "d",
  þ: "th",
};

export function fold(name: string): string {
  const lower = name.toLowerCase();
  const folded = lower
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .replace(/[øæœßłđðþ]/g, (letter) => LETTERS[letter] ?? letter)
    .replace(/['’.]/g, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
  return folded || lower.trim();
}

function folderOrder([path, track]: Entry, [otherPath, other]: Entry): number {
  return COLLATOR.compare(track.folder, other.folder) || COLLATOR.compare(path, otherPath);
}

function artist(key: string, spellings: [string, Entry[]][]): Playlist {
  const [top] = spellings.toSorted(
    (a, b) => b[1].length - a[1].length || COLLATOR.compare(a[0], b[0]) || SPELLING.compare(a[0], b[0]),
  );
  return {
    id: `artist-${encodeURIComponent(key)}`,
    name: top?.[0] ?? key,
    folder: "Artists",
    description: "",
    tracks: inFolderOrder(spellings),
  };
}

function inFolderOrder(spellings: [string, Entry[]][]): string[] {
  return spellings
    .flatMap(([, entries]) => entries)
    .sort(folderOrder)
    .map(([path]) => path);
}

export function artists(tracks: Record<string, Track>): Playlist[] {
  const spellings = groupBy(Object.entries(tracks), ([, track]) => track.artist.trim());
  const groups = groupBy(spellings, ([name]) => fold(name));
  const named = groups
    .filter(([key]) => key)
    .map(([key, spelt]) => artist(key, spelt))
    .sort((a, b) => COLLATOR.compare(a.name, b.name));
  const unnamed = inFolderOrder(groups.find(([key]) => !key)?.[1] ?? []);
  const every = [...named.flatMap((entry) => entry.tracks), ...unnamed];
  return every.length
    ? [{ id: ALL, name: "All tracks", folder: "", description: "", tracks: every }, ...named]
    : [];
}

export function filterArtists(lists: Playlist[], filter: string): Playlist[] {
  const words = fold(filter).split(" ").filter(Boolean);
  return lists.filter((list) => list.id === ALL || words.every((word) => fold(list.name).includes(word)));
}
