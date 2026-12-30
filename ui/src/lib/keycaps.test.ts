import { expect, it } from "vitest";
import { keyParts, keyWidth } from "./keycaps";

it("splits marked keys out of a hint", () => {
  expect(keyParts("[/] searches every track. [G] opens a track's crate.")).toEqual([
    { text: "/", key: true },
    { text: " searches every track. ", key: false },
    { text: "G", key: true },
    { text: " opens a track's crate.", key: false },
  ]);
});

it.each([
  "F1",
  "F9",
  "F12",
  "Alt+L",
  "Alt+↑",
  "⌘F",
  "⌘0",
  "Ctrl+A",
  "Shift+S",
  "Esc",
  "Enter",
  "Space",
  "→",
  "/",
  "U",
])("marks [%s] as a key", (key) => {
  expect(keyParts(`Press [${key}] now`)).toEqual([
    { text: "Press ", key: false },
    { text: key, key: true },
    { text: " now", key: false },
  ]);
});

it.each(["[Edits]", "[fair]", "[VINYL RIP]", "[]", "[F13]", "Alt+L"])("leaves %s as plain text", (text) => {
  expect(keyParts(`Moved to ${text}`)).toEqual([{ text: `Moved to ${text}`, key: false }]);
});

it("counts a keycap's padding in a hint's width", () => {
  expect(keyWidth("Unsaved changes · [F9] saves")).toBe("Unsaved changes · F9 saves".length + 2);
});
