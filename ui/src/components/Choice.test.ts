import { readFileSync } from "node:fs";
import { expect, it } from "vitest";

function declared(file: string, selector: string): CSSStyleDeclaration | undefined {
  const source = readFileSync(`${import.meta.dirname}/../${file}`, "utf8");
  const style = document.createElement("style");
  style.textContent = source.match(/<style>([\s\S]*)<\/style>/)?.[1] ?? "";
  document.head.append(style);
  const rules = [...(style.sheet?.cssRules ?? [])].filter((rule) => rule instanceof CSSStyleRule);
  style.remove();
  return rules.find((rule) => rule.selectorText === selector)?.style;
}

function chars(value = ""): number {
  return value.endsWith("ch") ? Number.parseFloat(value) : 0;
}

it("reaches a switch's highlight one character past its text on each side", () => {
  const opt = declared("components/Choice.svelte", ".opt");
  expect([opt?.marginLeft, opt?.marginRight, opt?.paddingLeft, opt?.paddingRight]).toEqual([
    "-1ch",
    "-1ch",
    "1ch",
    "1ch",
  ]);
});

it.each([
  ["Library", ".column"],
  ["Welcome", ".body"],
])("leaves room in the %s pane for a switch's highlight", (view, pane) => {
  const bleed = -chars(declared("components/Choice.svelte", ".opt")?.marginRight);
  expect(chars(declared(`views/${view}.svelte`, pane)?.paddingRight)).toBeGreaterThanOrEqual(bleed);
});

it.each([["Library", ".column"]])("keeps the %s pane its full width beside that room", (view, pane) => {
  const style = declared(`views/${view}.svelte`, pane);
  expect(chars(style?.marginRight) + chars(style?.paddingRight)).toBe(0);
});
