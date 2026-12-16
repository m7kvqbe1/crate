import { readFileSync } from "node:fs";
import { expect, it } from "vitest";

type Area = { left: number; top: number; right: number; bottom: number };

const FACE: Area = { left: 0, top: 0, right: 48, bottom: 16 };
const PRESSED = ".btn:active:not(:disabled)";

function declared(selector: string): CSSStyleDeclaration | undefined {
  const style = document.createElement("style");
  style.textContent = readFileSync(`${import.meta.dirname}/app.css`, "utf8");
  document.head.append(style);
  const rules = [...(style.sheet?.cssRules ?? [])].filter((rule) => rule instanceof CSSStyleRule);
  style.remove();
  return rules.find((rule) => rule.selectorText === selector)?.style;
}

function pixels(value = ""): number {
  return Number.parseFloat(value) || 0;
}

function sunk(): [number, number] {
  const [x = 0, y = 0] = [...(declared(PRESSED)?.transform ?? "").matchAll(/-?\d+(?=px)/g)].map(Number);
  return [x, y];
}

function cover(): Area[] {
  const after = declared(`${PRESSED}::after`);
  if (declared(".btn")?.position !== "relative" || after?.position !== "absolute") {
    return [];
  }
  return [
    {
      left: FACE.left + pixels(after.left),
      top: FACE.top + pixels(after.top),
      right: FACE.right - pixels(after.right),
      bottom: FACE.bottom - pixels(after.bottom),
    },
  ];
}

function pressed(): Area[] {
  const [x, y] = sunk();
  return [FACE, ...cover()].map((area) => ({
    left: area.left + x,
    top: area.top + y,
    right: area.right + x,
    bottom: area.bottom + y,
  }));
}

it("sinks a pressed button into its shadow", () => {
  expect(sunk()).toEqual([8, 8]);
});

it.each([
  [0, 0],
  [FACE.right - 1, 0],
  [0, FACE.bottom - 1],
  [FACE.right - 1, FACE.bottom - 1],
])("keeps a pressed button under the pointer that pressed it at (%i, %i)", (x, y) => {
  const under = pressed().some(
    (area) => x >= area.left && x < area.right && y >= area.top && y < area.bottom,
  );
  expect(under).toBe(true);
});
