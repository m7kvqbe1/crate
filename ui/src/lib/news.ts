export type News =
  | { state: "off" }
  | { state: "unchecked" }
  | { state: "latest"; version: string }
  | { state: "available"; version: string; notes: string | null; blocked?: string | null }
  | { state: "failed"; problem: string };

export type Known = Exclude<News, { state: "failed" }>;

export const DAY_MS = 24 * 60 * 60 * 1000;
export const HOUR_MS = 60 * 60 * 1000;
export const UP_TO_DATE = "Crate is up to date";
export const OFF: Known = { state: "off" };
export const UNCHECKED: Known = { state: "unchecked" };

function text(value: unknown): value is string {
  return typeof value === "string";
}

function maybeText(value: unknown): boolean {
  return value === null || value === undefined || text(value);
}

export function isNews(value: unknown): value is News {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const news = value as Record<string, unknown>;
  const shapes: Record<string, () => boolean> = {
    off: () => true,
    unchecked: () => true,
    latest: () => text(news.version),
    available: () => text(news.version) && maybeText(news.notes) && maybeText(news.blocked),
    failed: () => text(news.problem),
  };
  return text(news.state) && Object.hasOwn(shapes, news.state) && (shapes[news.state]?.() ?? false);
}

export function due(last: string | undefined, now: number): boolean {
  const at = last === undefined ? Number.NaN : Date.parse(last);
  return !Number.isFinite(at) || at > now || now - at >= DAY_MS;
}

export function heldBack(reason: string): { text: string; full: string } {
  const text = reason.includes(" and ")
    ? "Can't restart yet · [F1] says why"
    : `Can't restart yet: ${reason}`;
  return { text, full: `Crate can't restart yet, because of ${reason}.` };
}

export function holdUp(reason: string | null): string | null {
  return reason ? heldBack(reason).full : null;
}

export function notInstalled(version: string): string {
  return `Couldn't update to ${version} · [F1] says why`;
}

export const NOT_CHECKED = "Couldn't check · [F1] says why";

export function stamp(now: number): string {
  return new Date(now).toISOString();
}

export function shellProblem(error: unknown, fallback: string): string {
  return text(error) && error.trim() ? error : fallback;
}
