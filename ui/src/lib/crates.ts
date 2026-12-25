import { crateName, folderLabel } from "./format";
import type { Playlist, Track } from "./types";

export const UNSORTED = "unsorted";

type Tracks = Record<string, Track>;
export type CrateFields = { name: string; folder: string };

function unsorted(): Playlist {
  return { id: UNSORTED, name: "Unsorted", folder: "Unsorted", description: "", tracks: [] };
}

export function sortByBpm(paths: string[], tracks: Tracks): string[] {
  return [...paths].sort((a, b) => (tracks[a]?.bpm ?? 0) - (tracks[b]?.bpm ?? 0));
}

export function moveTracks(
  crates: Playlist[],
  paths: string[],
  targetId: string,
  tracks: Tracks,
  keep: string | null = null,
): Playlist[] {
  const moving = new Set(paths);
  const withTarget =
    targetId === UNSORTED && !crates.some((crate) => crate.id === UNSORTED)
      ? [...crates, unsorted()]
      : crates;
  return withTarget
    .map((crate) => {
      const staying = crate.tracks.filter((path) => !moving.has(path));
      return crate.id === targetId
        ? { ...crate, tracks: sortByBpm([...staying, ...paths], tracks) }
        : { ...crate, tracks: staying };
    })
    .filter((crate) => crate.tracks.length > 0 || crate.id === keep);
}

export function mergeCrate(
  crates: Playlist[],
  sourceId: string,
  targetId: string,
  tracks: Tracks,
): Playlist[] {
  const source = crates.find((crate) => crate.id === sourceId);
  return source && sourceId !== targetId ? moveTracks(crates, source.tracks, targetId, tracks) : crates;
}

export function dissolveCrate(crates: Playlist[], id: string, tracks: Tracks): Playlist[] {
  return id === UNSORTED ? crates : mergeCrate(crates, id, UNSORTED, tracks);
}

function tidy(fields: CrateFields, fallback: CrateFields): CrateFields {
  return { name: fields.name.trim() || fallback.name, folder: fields.folder.trim() || "Unfiled" };
}

export function createCrate(
  crates: Playlist[],
  paths: string[],
  id: string,
  fields: CrateFields,
  tracks: Tracks,
): Playlist[] {
  const crate: Playlist = {
    id,
    ...tidy(fields, { name: "New crate", folder: "Unfiled" }),
    description: "Made by hand",
    tracks: [],
  };
  return moveTracks([...crates, crate], paths, id, tracks, id);
}

export function storedName(crate: Pick<Playlist, "name" | "folder">, name: string): string {
  const typed = name.trim();
  return !typed || typed === crateName(crate) ? crate.name : typed;
}

function typed(crate: Playlist, name: string, folder: string): Playlist {
  return {
    ...crate,
    name,
    folder,
    ...(crate.auto_name ? { auto_name: name === crate.name } : {}),
    ...(crate.auto_folder ? { auto_folder: folder === crate.folder } : {}),
  };
}

export function editCrate(crates: Playlist[], id: string, fields: CrateFields): Playlist[] {
  const crate = crates.find((each) => each.id === id);
  if (!crate) {
    return crates;
  }
  const name = storedName(crate, fields.name);
  const folder = fields.folder.trim() || "Unfiled";
  if (name === crate.name && folder === crate.folder) {
    return crates;
  }
  const edited = typed(crate, name, folder);
  return crates.map((each) => (each.id === id ? edited : each));
}

export function folderNames(crates: Playlist[]): string[] {
  const filed = crates.filter((crate) => crate.id !== UNSORTED);
  return [...new Set(filed.map((crate) => crate.folder))].sort((a, b) => a.localeCompare(b));
}

export function newCrateFolder(open: Playlist | null): string {
  return open && open.id !== UNSORTED ? open.folder : "Unfiled";
}

export function neighbour(
  before: { id: string }[],
  after: { id: string }[],
  removedId: string,
): string | null {
  const index = before.findIndex((crate) => crate.id === removedId);
  const survivors = before.filter((crate) => after.some((kept) => kept.id === crate.id));
  const following = before.slice(index + 1).find((crate) => survivors.includes(crate));
  const preceding = before
    .slice(0, Math.max(index, 0))
    .reverse()
    .find((crate) => survivors.includes(crate));
  return (following ?? preceding)?.id ?? null;
}

export function cratesByTrack(crates: Playlist[]): Map<string, Playlist> {
  return new Map(crates.flatMap((crate) => crate.tracks.map((path) => [path, crate] as const)));
}

export function matchesFilter(playlist: Pick<Playlist, "name" | "folder">, filter: string): boolean {
  const words = filter.toLowerCase().split(/\s+/).filter(Boolean);
  const haystack = `${playlist.folder} ${folderLabel(playlist.folder)} ${playlist.name}`.toLowerCase();
  return words.every((word) => haystack.includes(word));
}
