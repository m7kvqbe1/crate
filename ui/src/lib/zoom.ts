import type { Zoom } from "./types";

export type ZoomStep = "in" | "out" | "reset";

const ZOOMS: readonly Zoom[] = [1, 1.25, 1.5, 1.75, 2];

const STEPS: Record<ZoomStep, (current: Zoom) => Zoom | undefined> = {
  in: (current) => ZOOMS.find((level) => level > current),
  out: (current) => ZOOMS.findLast((level) => level < current),
  reset: () => 1,
};

export function isZoom(value: unknown): value is Zoom {
  return ZOOMS.some((level) => level === value);
}

export function stepZoom(current: Zoom, step: ZoomStep): Zoom | null {
  const next = STEPS[step](current);
  return next === undefined || next === current ? null : next;
}

export function percent(level: Zoom): string {
  return `${level * 100}%`;
}
