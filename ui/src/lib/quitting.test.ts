import { describe as group, expect, it } from "vitest";
import { quitMessage, quitReason, type Losing } from "./quitting";

const NOTHING: Losing = { unsaved: false, stick: null, mixing: false, updating: false };

group("quitting", () => {
  it.each<[Partial<Losing>, string | null]>([
    [{}, null],
    [{ unsaved: true }, "unsaved changes"],
    [{ stick: "TOMDJ" }, "a stick being written"],
    [{ unsaved: true, mixing: true }, "unsaved changes and a mix being made"],
    [
      { unsaved: true, stick: "TOMDJ", mixing: true, updating: true },
      "unsaved changes, a stick being written, a mix being made and a library update",
    ],
  ])("tells the desktop app what quitting with %o would lose", (losing, reason) => {
    expect(quitReason({ ...NOTHING, ...losing })).toBe(reason);
  });

  it.each<[Partial<Losing>, string]>([
    [{ unsaved: true }, "You have unsaved changes. Save them before you go?"],
    [
      { stick: "TOMDJ" },
      "TOMDJ is still being written. If you quit now, it may hold a half-written track, so write it again before you play from it.",
    ],
    [{ mixing: true }, "A mix is still being made. If you quit now, you'll need to make it again."],
    [
      { updating: true },
      "Your library is still being updated. If you quit now, the next update picks up where this one stopped.",
    ],
    [
      { unsaved: true, stick: "TOMDJ" },
      "You have unsaved changes. Save them before you go? TOMDJ is still being written. If you quit now, it may hold a half-written track, so write it again before you play from it.",
    ],
    [{}, "Quit Crate?"],
  ])("warns about %o before quitting", (losing, message) => {
    expect(quitMessage({ ...NOTHING, ...losing })).toBe(message);
  });
});
