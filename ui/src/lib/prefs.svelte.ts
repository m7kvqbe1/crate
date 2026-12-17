import type { Prefs, Settings } from "./types";
import { isZoom } from "./zoom";

type Unchecked = Partial<Record<keyof Prefs, unknown>>;

const LEGACY = "crate-sort:prefs";
const DEFAULTS: Prefs = { auto: true, textMouse: false, volume: 1, muted: false, zoom: 1, shuffle: false };
const NAMES = Object.keys(DEFAULTS) as (keyof Prefs)[];

function flag(value: unknown, fallback: boolean): boolean {
  return typeof value === "boolean" ? value : fallback;
}

function level(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value)
    ? Math.min(1, Math.max(0, value))
    : DEFAULTS.volume;
}

export function validPrefs(source: Unchecked): Prefs {
  return {
    auto: flag(source.auto, DEFAULTS.auto),
    textMouse: flag(source.textMouse, DEFAULTS.textMouse),
    volume: level(source.volume),
    muted: flag(source.muted, DEFAULTS.muted),
    zoom: isZoom(source.zoom) ? source.zoom : DEFAULTS.zoom,
    shuffle: flag(source.shuffle, DEFAULTS.shuffle),
  };
}

export const prefs = $state<Prefs>({ ...DEFAULTS });

export function changedPrefs(changes: Partial<Prefs>): Partial<Prefs> {
  const next = validPrefs({ ...prefs, ...changes });
  return Object.fromEntries(
    NAMES.filter((name) => next[name] !== prefs[name]).map((name) => [name, next[name]]),
  );
}

export function hasPrefs(settings: Settings): boolean {
  return NAMES.some((name) => name in settings);
}

export function legacyPrefs(): Prefs | null {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(LEGACY) ?? "null");
    return typeof stored === "object" && stored !== null ? validPrefs(stored as Unchecked) : null;
  } catch {
    return null;
  }
}

export function forgetLegacyPrefs(): void {
  try {
    localStorage.removeItem(LEGACY);
  } catch {
    return;
  }
}
