import { expect, it } from "vitest";
import { fkeys, type Context } from "./commands";

function context(overrides: Partial<Context> = {}): Context {
  return {
    tab: "crates",
    pane: "tracks",
    dirty: false,
    hasPlaylist: true,
    hasTrack: true,
    hasCrate: true,
    playable: true,
    unsorted: false,
    desktop: true,
    updating: false,
    built: true,
    welcome: false,
    exploring: false,
    mixing: false,
    hasMix: true,
    stick: true,
    stickReady: true,
    writing: false,
    undoable: false,
    failed: false,
    ...overrides,
  };
}

function labels(keys: ReturnType<typeof fkeys>): string[] {
  return keys.map((key) => (key ? `${key.key}${key.label}${key.enabled ? "" : "-"}` : ""));
}

it.each([
  [
    context(),
    ["1Help", "2Setup", "3What next", "4Edit", "5Re-sort", "6Move", "7New", "", "9Save-", "10Quit"],
  ],
  [
    context({ updating: true }),
    ["1Help", "2Setup", "3What next", "4Edit", "5Re-sort-", "6Move", "7New", "", "9Save-", "10Quit"],
  ],
  [
    context({ built: false }),
    ["1Help", "2Setup", "3What next", "4Edit", "5Re-sort-", "6Move", "7New", "", "9Save-", "10Quit"],
  ],
  [
    context({ pane: "lists", writing: true }),
    [
      "1Help",
      "2Setup",
      "3What next",
      "4Edit",
      "5Re-sort-",
      "6Merge",
      "7New",
      "8Dissolve",
      "9Save-",
      "10Quit",
    ],
  ],
  [
    context({ pane: "lists", dirty: true }),
    ["1Help", "2Setup", "3What next", "4Edit", "5Re-sort-", "6Merge", "7New", "8Dissolve", "9Save", "10Quit"],
  ],
  [
    context({ pane: "lists", unsorted: true }),
    [
      "1Help",
      "2Setup",
      "3What next",
      "4Edit-",
      "5Re-sort",
      "6Merge",
      "7New",
      "8Dissolve-",
      "9Save-",
      "10Quit",
    ],
  ],
  [
    context({ unsorted: true }),
    ["1Help", "2Setup", "3What next", "4Edit-", "5Re-sort", "6Move", "7New", "", "9Save-", "10Quit"],
  ],
  [
    context({ pane: "lists", hasTrack: false, playable: false }),
    [
      "1Help",
      "2Setup",
      "3What next-",
      "4Edit",
      "5Re-sort",
      "6Merge",
      "7New-",
      "8Dissolve",
      "9Save-",
      "10Quit",
    ],
  ],
  [
    context({ tab: "tracks" }),
    ["1Help", "2Setup", "3What next", "4Crate", "", "", "", "", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "tracks", pane: "lists", hasCrate: false }),
    ["1Help", "2Setup", "3What next", "4Crate-", "", "", "", "", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "tempo", hasTrack: false, hasCrate: false, playable: false }),
    ["1Help", "2Setup", "3What next-", "4Crate-", "", "", "", "", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "runs" }),
    ["1Help", "2Setup", "3What next", "4Rename", "5Mix", "", "7Undo-", "8Remove", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "runs", pane: "lists", undoable: true }),
    ["1Help", "2Setup", "3What next", "4Rename", "5Mix", "", "7Undo", "8Delete", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "mixes", desktop: false }),
    ["1Help", "2Setup", "", "", "5Mix", "6Stop-", "", "8Delete", "9Save-", "10Quit-"],
  ],
  [
    context({ tab: "mixes", hasMix: false }),
    ["1Help", "2Setup", "", "", "5Mix", "6Stop-", "", "8Delete-", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "mixes", mixing: true }),
    ["1Help", "2Setup", "", "", "5Mix", "6Stop", "", "8Delete", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "library" }),
    ["1Help", "2Setup", "", "", "5Update", "6Retry-", "", "8Stop-", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "library", failed: true }),
    ["1Help", "2Setup", "", "", "5Update", "6Retry", "", "8Stop-", "9Save-", "10Quit"],
  ],
  [context({ welcome: true }), ["1Help", "2Setup", "", "", "", "", "", "", "", "10Quit"]],
  [
    context({ tab: "runs", exploring: true, dirty: true }),
    ["1Help", "2Setup", "", "", "", "", "", "", "9Save", "10Quit"],
  ],
  [
    context({ tab: "roles", dirty: true }),
    ["1Help", "2Setup", "3What next", "4Crate", "", "", "", "", "9Save", "10Quit"],
  ],
  [
    context({ tab: "library", updating: true, failed: true }),
    ["1Help", "2Setup", "", "", "5Update-", "6Retry-", "", "8Stop", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "library", writing: true, failed: true }),
    ["1Help", "2Setup", "", "", "5Update-", "6Retry-", "", "8Stop-", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "usb" }),
    ["1Help", "2Setup", "", "", "5Write", "6Check", "7Eject", "8Stop-", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "usb", stickReady: false, writing: true }),
    ["1Help", "2Setup", "", "", "5Write-", "6Check-", "7Eject-", "8Stop", "9Save-", "10Quit"],
  ],
  [
    context({ tab: "usb", stick: false, stickReady: false }),
    ["1Help", "2Setup", "", "", "5Write-", "6Check-", "7Eject-", "8Stop-", "9Save-", "10Quit"],
  ],
])("lays out the function keys for %j", (given, expected) => {
  expect(labels(fkeys(given))).toEqual(expected);
});
