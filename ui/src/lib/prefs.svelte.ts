export type Prefs = { auto: boolean; crt: boolean; textMouse: boolean };

const KEY = "crate-sort:prefs";
const DEFAULTS: Prefs = { auto: true, crt: false, textMouse: false };

function stored(): Partial<Prefs> {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    return typeof parsed === "object" && parsed !== null ? (parsed as Partial<Prefs>) : {};
  } catch {
    return {};
  }
}

function flags(source: Partial<Prefs>): Prefs {
  return {
    auto: typeof source.auto === "boolean" ? source.auto : DEFAULTS.auto,
    crt: typeof source.crt === "boolean" ? source.crt : DEFAULTS.crt,
    textMouse: typeof source.textMouse === "boolean" ? source.textMouse : DEFAULTS.textMouse,
  };
}

export const prefs = $state<Prefs>(flags(stored()));

export function savePrefs(changes: Partial<Prefs>): void {
  Object.assign(prefs, flags({ ...prefs, ...changes }));
  try {
    localStorage.setItem(KEY, JSON.stringify(prefs));
  } catch {
    return;
  }
}
