import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

export type Rule = { where: string; selector: string; body: string };

const SOURCE = join(import.meta.dirname, "..");

function styled(folder: string): string[] {
  return readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const path = join(folder, entry.name);
    if (entry.isDirectory()) {
      return styled(path);
    }
    return /\.(svelte|css)$/.test(entry.name) ? [path] : [];
  });
}

function css(path: string): string {
  const text = readFileSync(path, "utf8");
  return path.endsWith(".css") ? text : (text.match(/<style>([\s\S]*)<\/style>/)?.[1] ?? "");
}

export function rules(): Rule[] {
  return styled(SOURCE).flatMap((path) =>
    [...css(path).matchAll(/([^{}]+)\{([^{}]*)\}/g)].map(([, selector = "", body = ""]) => ({
      where: `${relative(SOURCE, path)}: ${selector.trim()}`,
      selector: selector.trim(),
      body,
    })),
  );
}
