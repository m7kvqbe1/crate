import { describe as group, expect, it, vi } from "vitest";
import { shareAt } from "./scrub";

group("scrubbing", () => {
  it.each([
    [300, -40, 0],
    [300, 0, 0],
    [300, 75, 0.25],
    [300, 300, 1],
    [300, 420, 1],
    [0, 50, 0],
  ])("reads a %ipx bar at x = %i as %f of the way along", (width, x, share) => {
    const bar = document.createElement("div");
    vi.spyOn(bar, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, width, 16));
    expect(shareAt(bar, x)).toBe(share);
  });
});
