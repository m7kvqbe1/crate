import type { ClipLength, CrateCount, Playlist, Track, Verdict } from "./types";

const DIGITS: Record<string, string[]> = {
  "0": ["111", "101", "101", "101", "111"],
  "1": ["010", "110", "010", "010", "111"],
  "2": ["111", "001", "111", "100", "111"],
  "3": ["111", "001", "011", "001", "111"],
  "4": ["101", "101", "111", "001", "001"],
  "5": ["111", "100", "111", "001", "111"],
  "6": ["111", "100", "111", "101", "111"],
  "7": ["111", "001", "010", "010", "010"],
  "8": ["111", "101", "111", "101", "111"],
  "9": ["111", "101", "111", "001", "111"],
  ":": ["0", "1", "0", "1", "0"],
};
const HALVES: Record<string, string> = { "11": "█", "10": "▀", "01": "▄", "00": " " };
const BPM_RANGE = /^\d+(?:–\d+)?(?: (\(\d+\)))?$/;
const STYLE_SHARE = /^(.*) (\d+)%$/;
const LEADING_COUNT = /^\d+ tracks?([,:]?)\s*/;
const FOLDER_LABELS: Record<string, string> = { Mix: "Tempo" };
const SEPARATORS: Record<string, string> = { ":": ": ", ",": ", ", "": " " };
const GRIDDED_SHARE = 0.5;
const MAX_SPREAD = 1.37;

export const CLIP_LENGTHS: [ClipLength, string][] = [
  [15, "15 seconds"],
  [30, "30 seconds"],
  [60, "1 minute"],
  [120, "2 minutes"],
  ["full", "Full track"],
];

export const CRATE_COUNTS: CrateCount[] = [20, 30, 40, 50, 60, 80];

export const DEFAULT_CRATES: CrateCount = 40;

export type Colour = "lgreen" | "yellow" | "lred" | "off";

function pad(value: number, width = 2): string {
  return String(value).padStart(width, "0");
}

function hms(seconds: number, round: (value: number) => number): string {
  const whole = Math.max(0, round(Number.isFinite(seconds) ? seconds : 0));
  const hours = Math.floor(whole / 3600);
  const minutes = Math.floor((whole % 3600) / 60);
  const rest = `${pad(minutes)}:${pad(whole % 60)}`;
  return hours ? `${hours}:${rest}` : rest;
}

export function clipLabel(clip: ClipLength): string {
  return CLIP_LENGTHS.find(([value]) => value === clip)?.[1] ?? "";
}

export function sentence(text: string): string {
  return `${text.charAt(0).toUpperCase()}${text.slice(1)}`;
}

export function clock(seconds: number): string {
  return hms(seconds, Math.floor);
}

export function stamp(seconds: number): string {
  return hms(seconds, Math.round);
}

export function lengthLabel(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (!hours) {
    return `${rest} min`;
  }
  return rest ? `${hours} h ${rest} min` : `${hours} h`;
}

export function bigText(text: string): string[] {
  const glyphs = [...text].map((character) => {
    const rows = DIGITS[character] ?? DIGITS["0"] ?? [];
    return [...rows, "0".repeat(rows[0]?.length ?? 0)];
  });
  return [0, 1, 2].map((line) =>
    glyphs
      .map((rows) =>
        [...(rows[line * 2] ?? "")]
          .map((top, column) => HALVES[`${top}${rows[line * 2 + 1]?.[column] ?? "0"}`])
          .join(""),
      )
      .join(" "),
  );
}

export function energyCells(level: number, width = 8): Colour[] {
  const scale: Colour[] = ["lgreen", "lgreen", "lgreen", "lgreen", "yellow", "yellow", "lred", "lred"];
  const lit = Math.round(Math.min(1, Math.max(0, level)) * width);
  return Array.from({ length: width }, (_, index) => (index < lit ? (scale[index] ?? "lred") : "off"));
}

export function litCells(share: number, width: number): number {
  return Math.round(Math.min(1, Math.max(0, share)) * width);
}

export function crateName(playlist: Pick<Playlist, "name" | "folder">): string {
  const parts = playlist.name.split(" · ");
  const range = parts.length > 1 ? BPM_RANGE.exec(parts.at(-1) ?? "") : null;
  const withoutRange = range
    ? [...parts.slice(0, -2), [parts.at(-2), range[1]].filter(Boolean).join(" ")]
    : parts;
  const withoutFolder =
    withoutRange.length > 1 && withoutRange[0] === playlist.folder ? withoutRange.slice(1) : withoutRange;
  return withoutFolder.join(" · ");
}

export function folderLabel(folder: string): string {
  return FOLDER_LABELS[folder] ?? folder;
}

export function bpmRange(paths: string[], tracks: Record<string, Track>): string {
  const known = paths.flatMap((path) => (tracks[path] ? [tracks[path]] : []));
  const tempos = known.flatMap((track) => (track.tempo === null ? [] : [track.tempo])).sort((a, b) => a - b);
  const low = tempos[Math.floor(tempos.length / 10)];
  const high = tempos[Math.floor((tempos.length * 9) / 10)];
  if (
    low === undefined ||
    high === undefined ||
    tempos.length < GRIDDED_SHARE * known.length ||
    high / low > MAX_SPREAD
  ) {
    return "";
  }
  const [from, to] = [low.toFixed(0), high.toFixed(0)];
  return from === to ? from : `${from}–${to}`;
}

export type Described = { summary: string; styles: { name: string; share: number }[] };

export function describe(description: string, count: number): Described {
  const [head = "", styleText = ""] = description.split("Styles: ");
  const text = head.trim().replace(/\.$/, "");
  const separator = SEPARATORS[LEADING_COUNT.exec(text)?.[1] ?? ","];
  const rest = text.replace(LEADING_COUNT, "");
  const summary = [`${count} ${count === 1 ? "track" : "tracks"}`, rest].filter(Boolean).join(separator);
  const styles = styleText
    .split(", ")
    .map((entry) => STYLE_SHARE.exec(entry.trim()))
    .flatMap((found) => (found?.[1] ? [{ name: found[1], share: Number(found[2]) / 100 }] : []))
    .filter((style, index, all) => all.findIndex((other) => other.name === style.name) === index);
  return { summary, styles };
}

export type StyleSource = Track["style_source"] | "heard";

export type StyleTag = { name: string; source: StyleSource };

export const STYLE_SOURCES: Record<StyleSource, string> = {
  discogs: "From Discogs",
  genre: "From the genre tag",
  heard: "Heard in the audio",
};

export const STYLE_LABELS: Record<Track["style_source"], string> = {
  discogs: "Discogs",
  genre: "Genre",
};

export function styleTags(track: Pick<Track, "styles" | "style_source" | "heard">): StyleTag[] {
  const listed = new Set(track.styles.map((style) => style.toLowerCase()));
  return [
    ...track.styles.map((name) => ({ name, source: track.style_source })),
    ...track.heard
      .filter((name) => !listed.has(name.toLowerCase()))
      .map((name) => ({ name, source: "heard" as const })),
  ];
}

export function trackLabel(track: Track | undefined, path: string): string {
  const title = track?.title || path.split("/").pop() || path;
  return track?.artist ? `${track.artist} — ${title}` : title;
}

export function trackHover(track: Track | undefined, path: string): string {
  return track ? `${trackLabel(track, path)}\nFolder: ${track.folder}` : path;
}

export function monthOf(created: string | null): string {
  const date = new Date(created ?? "");
  return Number.isNaN(date.getTime())
    ? "Undated"
    : date.toLocaleDateString("en-GB", { month: "long", year: "numeric" });
}

export function dated(created: string | null): string {
  const date = new Date(created ?? "");
  return Number.isNaN(date.getTime())
    ? ""
    : date.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function signed(value: number): string {
  return (Number(value) || 0).toFixed(1).replace("-", "−");
}

export function ordinal(index: number, width: number): string {
  return pad(index + 1, width);
}

export const VERDICT_COLOUR: Record<Verdict, "lgreen" | "yellow" | "lred"> = {
  good: "lgreen",
  fair: "yellow",
  poor: "lred",
};

export function groupBy<T>(items: T[], key: (item: T) => string): [string, T[]][] {
  const groups = new Map<string, T[]>();
  items.forEach((item) => {
    const name = key(item);
    const group = groups.get(name);
    if (group) {
      group.push(item);
      return;
    }
    groups.set(name, [item]);
  });
  return [...groups];
}
