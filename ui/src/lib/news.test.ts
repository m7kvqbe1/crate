import { describe as group, expect, it } from "vitest";
import { DAY_MS, due, heldBack, holdUp, isNews, notInstalled } from "./news";

const NOW = Date.parse("2026-12-20T12:00:00Z");

group("new versions", () => {
  it.each<[unknown, boolean]>([
    [{ state: "off" }, true],
    [{ state: "unchecked" }, true],
    [{ state: "latest", version: "1.18.0" }, true],
    [{ state: "available", version: "1.19.0", notes: null }, true],
    [{ state: "available", version: "1.19.0", notes: "Fixes" }, true],
    [{ state: "available", version: "1.19.0" }, true],
    [{ state: "available", version: "1.19.0", notes: null, blocked: null }, true],
    [{ state: "available", version: "1.19.0", notes: null, blocked: "Move Crate to Applications" }, true],
    [{ state: "available", version: "1.19.0", notes: null, blocked: true }, false],
    [{ state: "failed", problem: "Couldn't check for a new version: offline" }, true],
    [{ state: "latest" }, false],
    [{ state: "available", version: 1 }, false],
    [{ state: "available", version: "1.19.0", notes: 2 }, false],
    [{ state: "failed" }, false],
    [{ state: "toString" }, false],
    [{ state: "downgrade", version: "1.0.0" }, false],
    [{}, false],
    [null, false],
    ["available", false],
  ])("reads %o from the app as news: %s", (value, expected) => {
    expect(isNews(value)).toBe(expected);
  });

  it.each<[string, string | undefined, boolean]>([
    ["never checked", undefined, true],
    ["checked an hour ago", new Date(NOW - 60 * 60 * 1000).toISOString(), false],
    ["checked a minute short of a day ago", new Date(NOW - DAY_MS + 60_000).toISOString(), false],
    ["checked a day ago", new Date(NOW - DAY_MS).toISOString(), true],
    ["checked a week ago", new Date(NOW - 7 * DAY_MS).toISOString(), true],
    ["checked in the future, after the clock went back", new Date(NOW + 60_000).toISOString(), true],
    ["kept an unreadable time", "yesterday", true],
  ])("checks again when it %s: %s", (_, last, expected) => {
    expect(due(last, NOW)).toBe(expected);
  });

  it.each<[string | null, string | null]>([
    [null, null],
    ["unsaved changes", "Crate can't restart yet, because of unsaved changes."],
    [
      "a stick being written and a library update",
      "Crate can't restart yet, because of a stick being written and a library update.",
    ],
  ])("says why it can't restart for %s", (reason, expected) => {
    expect(holdUp(reason)).toBe(expected);
  });

  it.each<[string, string]>([
    ["unsaved changes", "Can't restart yet: unsaved changes"],
    ["a stick being written", "Can't restart yet: a stick being written"],
    ["a mix being made", "Can't restart yet: a mix being made"],
    ["a library update", "Can't restart yet: a library update"],
    ["a stick being written and a mix being made", "Can't restart yet · [F1] says why"],
  ])("fits why it can't restart for %s into the menu bar", (reason, expected) => {
    expect(heldBack(reason)).toEqual({ text: expected, full: holdUp(reason) });
  });

  it("points to Help when a new version couldn't be installed", () => {
    expect(notInstalled("1.19.0")).toBe("Couldn't update to 1.19.0 · [F1] says why");
  });
});
