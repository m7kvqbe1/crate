import { describe as group, expect, it } from "vitest";
import { heldBack, NOT_CHECKED, notInstalled } from "./news";
import { offerShape, room, type Offer, type Shape, type Shown } from "./offer";
import type { Zoom } from "./types";

const CLOCK = "21 Dec 26 09:47";
const ROOM_AT_1120 = room(1120, CLOCK, 1);
const ROOM_AT_960 = room(960, CLOCK, 1);
const OFFER: Offer = { version: "1.19.0", blocked: null, waiting: null, installing: false };
const BLOCKED: Offer = {
  ...OFFER,
  blocked: "Move Crate to Applications, open it from there, then try again.",
};
const FULL = "Crate 1.19.0 is available";
const SHORT = "Crate 1.19.0";
const RESTART = "Restart to update";

const UNSAVED: Shown = { text: "Unsaved changes · F9 saves", tone: "dirty" };
const RUNS: Shown = { text: "Runs not saved · F9 tries again", tone: "error" };
const WRITTEN: Shown = { text: "Written to MYSTICK. Eject it before you unplug it.", tone: "ok" };
const NOTHING: Shape = { text: null, button: null };

function held(reason: string): Shown {
  return { text: heldBack(reason).text, tone: "error", restart: true };
}

const HELD = held("a stick being written");
const HELD_TWICE = held("a stick being written and a mix being made");
const FAILED: Shown = { text: notInstalled("1.19.0"), tone: "error", restart: true };

group("room in the menu bar", () => {
  it.each<[number, Zoom, number]>([
    [1120, 1, 74],
    [960, 1, 54],
    [1120, 1.25, 68],
  ])("leaves the right room at %i pixels and %s zoom", (width, zoom, expected) => {
    expect(room(width, CLOCK, zoom)).toBe(expected);
  });
});

group("new-version messages in the narrowest window", () => {
  it.each<string>([
    NOT_CHECKED,
    notInstalled("10.100.10"),
    heldBack("unsaved changes").text,
    heldBack("a stick being written").text,
    heldBack("a mix being made").text,
    heldBack("a library update").text,
    heldBack("unsaved changes, a stick being written and a mix being made").text,
  ])("fits %s", (text) => {
    expect(text.length + 2).toBeLessThanOrEqual(ROOM_AT_960);
  });
});

group("the new version in the menu bar", () => {
  it.each<[string, Offer, number, Shown | null, Shape]>([
    ["on its own", OFFER, ROOM_AT_1120, null, { text: FULL, button: RESTART }],
    [
      "while installing",
      { ...OFFER, installing: true },
      ROOM_AT_1120,
      null,
      { text: FULL, button: "Installing…" },
    ],
    ["when it can't install", BLOCKED, ROOM_AT_1120, null, { text: FULL, button: null }],
    ["beside unsaved changes", OFFER, ROOM_AT_1120, UNSAVED, { text: SHORT, button: RESTART }],
    ["beside runs not saved", OFFER, ROOM_AT_1120, RUNS, { text: SHORT, button: RESTART }],
    [
      "beside unsaved changes in a narrow menu bar",
      OFFER,
      ROOM_AT_960,
      UNSAVED,
      { text: SHORT, button: null },
    ],
    ["beside runs not saved in a narrow menu bar", OFFER, ROOM_AT_960, RUNS, { text: SHORT, button: null }],
    ["beside a long message", OFFER, ROOM_AT_1120, WRITTEN, { text: SHORT, button: null }],
    [
      "beside a long message when it can't install",
      BLOCKED,
      ROOM_AT_1120,
      WRITTEN,
      { text: SHORT, button: null },
    ],
    ["beside why it can't restart yet", OFFER, ROOM_AT_1120, HELD, { text: null, button: RESTART }],
    ["beside why it couldn't install", OFFER, ROOM_AT_1120, FAILED, { text: null, button: RESTART }],
    ["beside why it can't restart yet in a narrow menu bar", OFFER, ROOM_AT_960, HELD, NOTHING],
    ["beside why it couldn't install in a narrow menu bar", OFFER, ROOM_AT_960, FAILED, NOTHING],
    [
      "beside two reasons it can't restart yet",
      OFFER,
      ROOM_AT_1120,
      HELD_TWICE,
      { text: null, button: RESTART },
    ],
    [
      "beside two reasons in a narrow menu bar",
      OFFER,
      ROOM_AT_960,
      HELD_TWICE,
      { text: null, button: RESTART },
    ],
    ["in a narrow menu bar", OFFER, 40, null, { text: SHORT, button: RESTART }],
    ["in a very narrow menu bar", OFFER, 20, null, { text: null, button: RESTART }],
    ["with no room at all", OFFER, 10, null, NOTHING],
  ])("shows whole words %s", (_, offer, space, status, expected) => {
    expect(offerShape(offer, space, status)).toEqual(expected);
  });
});
