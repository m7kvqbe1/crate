export type Prefs = { auto: boolean; crt: boolean; textMouse: boolean; volume: number; muted: boolean };

const KEY = "crate-sort:prefs";
const DEFAULTS: Prefs = { auto: true, crt: false, textMouse: false, volume: 1, muted: false };

function stored(): Partial<Prefs> {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    return typeof parsed === "object" && parsed !== null ? (parsed as Partial<Prefs>) : {};
  } catch {
    return {};
  }
}

function flag(value: unknown, fallback: boolean): boolean {
  return typeof value === "boolean" ? value : fallback;
}

function level(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value)
    ? Math.min(1, Math.max(0, value))
    : DEFAULTS.volume;
}

function valid(source: Partial<Prefs>): Prefs {
  return {
    auto: flag(source.auto, DEFAULTS.auto),
    crt: flag(source.crt, DEFAULTS.crt),
    textMouse: flag(source.textMouse, DEFAULTS.textMouse),
    volume: level(source.volume),
    muted: flag(source.muted, DEFAULTS.muted),
  };
}

export const prefs = $state<Prefs>(valid(stored()));

export function savePrefs(changes: Partial<Prefs>): void {
  Object.assign(prefs, valid({ ...prefs, ...changes }));
  try {
    localStorage.setItem(KEY, JSON.stringify(prefs));
  } catch {
    return;
  }
}
