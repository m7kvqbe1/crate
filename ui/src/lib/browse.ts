import { groupBy } from "./format";
import { COLLATOR } from "./order";
import type { Playlist, Track } from "./types";

type Entry = [string, Track];

export type Listing = Playlist & { key: string };

export const ALL = "all";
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

function plain(name: string): string {
  return name
    .toLowerCase()
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .replace(/[øæœßłđðþ]/g, (letter) => LETTERS[letter] ?? letter)
    .replace(/['’.]/g, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

export function fold(name: string): string {
  return plain(name) || name.toLowerCase().trim();
}

export function words(search: string): string[] {
  return plain(search).split(" ").filter(Boolean);
}

function stem(path: string): string {
  return (path.split("/").pop() ?? path).replace(/\.[^.]*$/, "");
}

export function haystacks(tracks: Record<string, Track>): Map<string, string> {
  return new Map(
    Object.entries(tracks).map(([path, track]) => [
      path,
      fold(`${track.artist} ${track.title} ${track.folder} ${stem(path)}`),
    ]),
  );
}

function folderOrder([path, track]: Entry, [otherPath, other]: Entry): number {
  return COLLATOR.compare(track.folder, other.folder) || COLLATOR.compare(path, otherPath);
}

function artist(key: string, spellings: [string, Entry[]][]): Listing {
  const [top] = spellings.toSorted(
    (a, b) => b[1].length - a[1].length || COLLATOR.compare(a[0], b[0]) || SPELLING.compare(a[0], b[0]),
  );
  return {
    id: `artist-${encodeURIComponent(key)}`,
    key,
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

export function artists(tracks: Record<string, Track>): Listing[] {
  const spellings = groupBy(Object.entries(tracks), ([, track]) => track.artist.trim());
  const groups = groupBy(spellings, ([name]) => fold(name));
  const named = groups
    .filter(([key]) => key)
    .map(([key, spelt]) => artist(key, spelt))
    .sort((a, b) => COLLATOR.compare(a.name, b.name));
  const unnamed = inFolderOrder(groups.find(([key]) => !key)?.[1] ?? []);
  const every = [...named.flatMap((entry) => entry.tracks), ...unnamed];
  return every.length
    ? [{ id: ALL, key: "", name: "All tracks", folder: "", description: "", tracks: every }, ...named]
    : [];
}

function holds(haystack: string, wanted: string[]): boolean {
  return wanted.every((word) => haystack.includes(word));
}

export function found(lists: Listing[], haystacks: Map<string, string>, search: string): Listing[] {
  const wanted = words(search);
  if (!wanted.length) {
    return lists;
  }
  return lists
    .filter((list) => list.id === ALL || holds(list.key, wanted))
    .map((list) =>
      list.id === ALL
        ? { ...list, tracks: list.tracks.filter((path) => holds(haystacks.get(path) ?? "", wanted)) }
        : list,
    );
}
