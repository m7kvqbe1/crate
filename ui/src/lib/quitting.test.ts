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
    [{ unsaved: true }, "Save your changes before you go?"],
    [{ stick: "TOMDJ" }, "TOMDJ is still being written. Quit now and you'll need to write it again."],
    [{ mixing: true }, "A mix is still being made. Quit now and you'll need to make it again."],
    [{ updating: true }, "Your library is still updating. The next update picks up where it stops."],
    [
      { unsaved: true, stick: "TOMDJ" },
      "Save your changes before you go? TOMDJ is still being written. Quit now and you'll need to write it again.",
    ],
    [{}, "Quit Crate?"],
  ])("warns about %o before quitting", (losing, message) => {
    expect(quitMessage({ ...NOTHING, ...losing })).toBe(message);
  });
});
