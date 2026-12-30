import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { expect, it } from "vitest";

const SOURCE = import.meta.dirname;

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

function scrollers(path: string): string[] {
  return [...css(path).matchAll(/([^{}]+)\{([^{}]*)\}/g)]
    .filter(([, , body]) => /overflow-y:\s*(auto|scroll)/.test(body ?? ""))
    .filter(([, , body]) => !/overflow-x:\s*hidden/.test(body ?? ""))
    .map(([, selector]) => `${relative(SOURCE, path)}: ${(selector ?? "").trim()}`);
}

it("never lets a scrolling area move sideways", () => {
  expect(styled(SOURCE).flatMap(scrollers)).toEqual([]);
});
