import { describe as group, expect, it } from "vitest";
import { hotkey, literal, type Hotkey } from "./hotkey";

group("hotkey", () => {
  it.each<[string, Hotkey]>([
    ["&Edit", { before: "", key: "E", after: "dit" }],
    ["MP&3", { before: "MP", key: "3", after: "" }],
    ["Save as &run", { before: "Save as ", key: "r", after: "un" }],
    [" Cancel ", { before: " Cancel ", key: "", after: "" }],
    ["Drum && Bass", { before: "Drum & Bass", key: "", after: "" }],
    ["&&&B", { before: "&", key: "B", after: "" }],
    ["Rock &", { before: "Rock &", key: "", after: "" }],
    ["&Save &run", { before: "", key: "S", after: "ave &run" }],
    ["&Rock && Roll", { before: "", key: "R", after: "ock & Roll" }],
  ])("splits %j around its hotkey", (label, expected) => {
    expect(hotkey(label)).toEqual(expected);
  });
});

group("literal", () => {
  it.each(["Drum & Bass", "Hip-Hop & R&B", "&Edit", "Rock &", "&&"])(
    "shows %j as written, with no hotkey",
    (text) => {
      const { before, key, after } = hotkey(literal(text));
      expect({ text: before + after, key }).toEqual({ text, key: "" });
    },
  );
});
