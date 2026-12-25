import type { Track } from "./types";

export type Column = "artist" | "title" | "bpm" | "key" | "energy";
export type Direction = "up" | "down";
export type Order = { column: Column; direction: Direction } | null;

type Value = string | number | null;

export const COLUMNS: readonly Column[] = ["artist", "title", "bpm", "key", "energy"];

export const HEADINGS: Record<Column, string> = {
  artist: "Artist",
  title: "Title",
  bpm: "BPM",
  key: "Key",
  energy: "Energy",
};

const NAMES: Record<Column, string> = {
  artist: "artist",
  title: "title",
  bpm: "BPM",
  key: "key",
  energy: "energy",
};

const DIRECTIONS: Record<Column, Record<Direction, string>> = {
  artist: { up: "A to Z", down: "Z to A" },
  title: { up: "A to Z", down: "Z to A" },
  bpm: { up: "slowest first", down: "fastest first" },
  key: { up: "1A to 12B", down: "12B to 1A" },
  energy: { up: "lowest first", down: "highest first" },
};

const ARROWS: Record<Direction, string> = { up: "▲", down: "▼" };
const CAMELOT = /^(\d{1,2})([AB])$/;
export const COLLATOR = new Intl.Collator("en-GB", { sensitivity: "base", numeric: true });

function camelot(key: string | null): number | null {
  const match = CAMELOT.exec(key ?? "");
  return match ? Number(match[1]) * 2 + (match[2] === "B" ? 1 : 0) : null;
}

const VALUES: Record<Column, (track: Track) => Value> = {
  artist: (track) => track.artist || null,
  title: (track) => track.title || null,
  bpm: (track) => track.bpm,
  key: (track) => camelot(track.key),
  energy: (track) => track.energy,
};

function compare(a: string | number, b: string | number): number {
  if (typeof a === "number" && typeof b === "number") {
    return a - b;
  }
  return COLLATOR.compare(String(a), String(b));
}

export function ordered(paths: string[], order: Order, tracks: Record<string, Track>): string[] {
  if (!order) {
    return paths;
  }
  const value = VALUES[order.column];
  const sign = order.direction === "up" ? 1 : -1;
  const valued = paths.map((path) => {
    const track = tracks[path];
    return { path, value: track ? value(track) : null };
  });
  const known = valued
    .filter((each): each is { path: string; value: string | number } => each.value !== null)
    .sort((a, b) => sign * compare(a.value, b.value));
  const unknown = valued.filter((each) => each.value === null);
  return [...known, ...unknown].map((each) => each.path);
}

export function clicked(order: Order, column: Column): Order {
  if (order?.column !== column) {
    return { column, direction: "up" };
  }
  return order.direction === "up" ? { column, direction: "down" } : null;
}

export function following(order: Order): Order {
  const column = COLUMNS[order ? COLUMNS.indexOf(order.column) + 1 : 0];
  return column ? { column, direction: "up" } : null;
}

export function flipped(order: NonNullable<Order>): NonNullable<Order> {
  return { ...order, direction: order.direction === "up" ? "down" : "up" };
}

export function arrow(order: Order, column: Column): string {
  return order?.column === column ? ARROWS[order.direction] : "";
}

export function describeOrder(order: Order): string {
  return order ? `by ${NAMES[order.column]}, ${DIRECTIONS[order.column][order.direction]}` : "";
}
