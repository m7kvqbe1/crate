import { keyWidth } from "./keycaps";
import { TABS } from "./store.svelte";
import type { Zoom } from "./types";
import { percent } from "./zoom";

export type Offer = { version: string; blocked: string | null; waiting: string | null; installing: boolean };

export type Shown = { text: string; tone: "ok" | "error" | "dirty"; full?: string; restart?: boolean };

export type Shape = { text: string | null; button: string | null };

const PADDING = 2;
const CELL = 8;
const NOTHING: Shape = { text: null, button: null };

function columns(text: string | null): number {
  return text === null ? 0 : text.length + PADDING;
}

const TAB_COLUMNS = TABS.reduce((sum, item) => sum + columns(item.label), 0);

export function room(width: number, clock: string, zoom: Zoom): number {
  const zoomColumns = zoom === 1 ? 0 : columns(percent(zoom));
  return Math.floor(width / CELL) - TAB_COLUMNS - columns(clock) - zoomColumns;
}

function shownColumns(status: Shown | null): number {
  return status ? keyWidth(status.tone === "dirty" ? `◆ ${status.text}` : status.text) + PADDING : 0;
}

function button(offer: Offer): string | null {
  if (offer.blocked) {
    return null;
  }
  return offer.installing ? "Installing…" : "Restart to update";
}

export function offerShape(offer: Offer, space: number, status: Shown | null): Shape {
  const restart = button(offer);
  const left = space - shownColumns(status);
  if (status?.restart) {
    return columns(restart) <= left ? { text: null, button: restart } : NOTHING;
  }
  const shapes: Shape[] = [
    { text: `Crate ${offer.version} is available`, button: restart },
    { text: `Crate ${offer.version}`, button: restart },
    ...(status ? [] : [{ text: null, button: restart }]),
    { text: `Crate ${offer.version}`, button: null },
  ];
  return shapes.find((shape) => columns(shape.text) + columns(shape.button) <= left) ?? NOTHING;
}
