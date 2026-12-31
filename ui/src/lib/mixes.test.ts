import { http, HttpResponse } from "msw";
import { afterEach, describe as group, expect, it, vi } from "vitest";
import { idleJob, mixDocument } from "../test/fixtures";
import { server } from "../test/server";
import {
  adjustments,
  clampMinutes,
  defaultName,
  handover,
  jobLine,
  jobShare,
  mixLength,
  mixPath,
  Mixes,
  offeredFamily,
  optionsFrom,
  runOptions,
  type MixForm,
} from "./mixes.svelte";
import { store } from "./store.svelte";
import type { MixJob, Transition } from "./types";

const MADE = "20261215-0556-house-journey";

function transition(): Transition {
  const [first] = mixDocument().transitions;
  if (!first) {
    throw new Error("The mix fixture has no transitions");
  }
  return first;
}

afterEach(() => {
  vi.useRealTimers();
});

function replies(...answers: Response[]): Response[] {
  server.use(http.get("/api/mixes/job", () => answers.shift() ?? HttpResponse.json(idleJob())));
  return answers;
}

function form(overrides: Partial<MixForm> = {}): MixForm {
  return {
    family: "Techno",
    minutes: 60,
    arc: "peak",
    start: null,
    seed: 0,
    name: "",
    preview: false,
    planOnly: false,
    stems: true,
    loudness: -14,
    saveRun: false,
    ...overrides,
  };
}

function job(overrides: Partial<MixJob>): MixJob {
  return { state: "running", stage: "", share: 0, mix: null, error: null, kind: "mix", ...overrides };
}

group("making mixes", () => {
  it.each([
    [60, 60],
    [64, 60],
    [65, 70],
    [5, 20],
    [355, 360],
    [500, 360],
    [0, 60],
    [Number.NaN, 60],
  ])("rounds %s minutes to %s", (minutes, expected) => {
    expect(clampMinutes(minutes)).toBe(expected);
  });

  it.each([
    ["Techno", ["House", "Techno"], "House", "Techno"],
    ["House", ["Techno", "Trance"], "Trance", "Trance"],
    ["House", [], null, "House"],
  ])("keeps %s when the library offers %j, else takes %s", (wanted, families, fallback, expected) => {
    expect(offeredFamily(wanted, families, fallback)).toBe(expected);
  });

  it("names a mix after its family and arc", () => {
    expect(defaultName(form())).toBe("Techno peak");
  });

  it("sends tidy options", () => {
    expect(
      optionsFrom(
        form({
          minutes: 73,
          seed: -2.5,
          name: "  ",
          start: "/music/a.mp3",
          preview: true,
          planOnly: true,
          stems: false,
          loudness: -9.5,
          saveRun: true,
        }),
      ),
    ).toEqual({
      family: "Techno",
      minutes: 70,
      arc: "peak",
      start: "/music/a.mp3",
      seed: 0,
      preview: true,
      plan_only: true,
      stems: false,
      loudness: -9.5,
      save_run: true,
      name: null,
    });
    expect(optionsFrom(form({ seed: 7.9, name: " Sunday " }))).toMatchObject({ seed: 7, name: "Sunday" });
  });

  it.each([
    ["  ", null],
    [" Sunday ", "Sunday"],
  ])("sends only the options a run leaves open, named %j", (name, expected) => {
    expect(
      runOptions(form({ seed: -2.5, preview: true, start: "/music/a.mp3", saveRun: true }), "run-1", name),
    ).toEqual({
      run: "run-1",
      arc: "peak",
      seed: 0,
      preview: true,
      plan_only: false,
      stems: true,
      loudness: -14,
      name: expected,
    });
  });

  it.each([
    [-14, -14],
    [-9.46, -9.5],
    [-40, -24],
    [0, -6],
    [Number.NaN, -14],
  ])("masters a mix asked for at %s LUFS to %s", (loudness, expected) => {
    expect(optionsFrom(form({ loudness })).loudness).toBe(expected);
  });

  it.each([
    [job({ stage: "rendering", share: 0.424 }), "Techno peak", "Making Techno peak · Rendering"],
    [job({ stage: "planning" }), "", "Planning"],
    [job({}), "", "Starting"],
    [
      job({ state: "failed", stage: "rendering", error: "disk full" }),
      "",
      "The last mix failed while rendering: disk full",
    ],
    [job({ state: "failed" }), "", "The last mix failed while starting: unknown error"],
    [job({ stage: "analysing 3/40", kind: "prepare" }), "Techno", "Preparing Techno · Analysing 3/40"],
    [
      job({ state: "failed", stage: "loading the library", error: "too few", kind: "prepare" }),
      "",
      "Preparing failed while loading the library: too few",
    ],
    [job({ state: "done" }), "Techno peak", ""],
    [job({ state: "idle" }), "", ""],
  ])("describes %j", (state, making, expected) => {
    expect(jobLine(state, making)).toBe(expected);
  });

  it.each([
    [0.424, "42%"],
    [0, "0%"],
    [1, "100%"],
  ])("gives a share of %s as %s", (share, expected) => {
    expect(jobShare(job({ share }))).toBe(expected);
  });

  it.each([
    [{ stretch: 3.24, shift: 0 }, [{ label: "Stretch", value: "+3.2%" }]],
    [{ stretch: -0.02, shift: 0 }, []],
    [
      { stretch: -1.6, shift: -1 },
      [
        { label: "Stretch", value: "−1.6%" },
        { label: "Pitch", value: "−1 semitone" },
      ],
    ],
    [{ stretch: 0, shift: 2 }, [{ label: "Pitch", value: "+2 semitones" }]],
  ])("explains the adjustments in %j", (track, expected) => {
    expect(adjustments(track)).toEqual(expected);
  });

  it.each([
    [{ label: "bass swap", bars: 16 }, "bass swap, 16 bars"],
    [{ label: null, kind: "cut", bars: null }, "cut"],
  ])("names the handover %j as %s", (overrides, expected) => {
    expect(handover({ ...transition(), ...overrides })).toBe(expected);
  });

  it.each([
    [{ seconds: 480 }, 480],
    [{ seconds: null }, 480],
    [{ seconds: null, tracks: [] }, 1],
  ])("measures a mix with %j as %s seconds", (overrides, expected) => {
    expect(mixLength({ ...mixDocument(), ...overrides })).toBe(expected);
  });
});

group("finding a mix on disk", () => {
  it.each([
    ["mix.mp3", "/mixes/20261215-house/mix.mp3"],
    [null, "/mixes/20261215-house"],
  ])("points %s at %s", (file, expected) => {
    expect(mixPath({ file, folder: "/mixes/20261215-house" })).toBe(expected);
  });
});

group("following a mix while it's made", () => {
  it.each([
    [idleJob({ state: "done", mix: MADE }), "Made “House journey”"],
    [idleJob(), "Crate restarted before it finished making House journey"],
  ])("keeps checking after a status request fails, then reports %j", async (after, message) => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const left = replies(HttpResponse.error(), HttpResponse.json(after));
    const mixes = new Mixes();
    expect(await mixes.start({ family: "House" }, "House journey")).toBe(true);
    await vi.waitFor(() => expect(left).toHaveLength(1));
    expect(mixes.job.state).toBe("running");
    await vi.advanceTimersByTimeAsync(2000);
    await vi.waitFor(() => expect(store.message?.text).toBe(message));
    expect(mixes.job.state).toBe(after.state);
  });

  it("says Crate restarted before it finished preparing a family", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    server.use(
      http.post("/api/mixes/prepare", () =>
        HttpResponse.json(idleJob({ state: "running", stage: "starting", kind: "prepare" }), { status: 202 }),
      ),
    );
    const left = replies(
      HttpResponse.json(idleJob({ state: "running", stage: "analysing 1/40", kind: "prepare" })),
    );
    const mixes = new Mixes();
    expect(await mixes.prepare("House")).toBe(true);
    await vi.waitFor(() => expect(left).toHaveLength(0));
    await vi.advanceTimersByTimeAsync(2000);
    await vi.waitFor(() =>
      expect(store.message?.text).toBe("Crate restarted before it finished preparing House"),
    );
  });

  it("forgets that another mix was busy once that mix finishes", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const busy = idleJob({ state: "running", stage: "rendering" });
    server.use(http.post("/api/mixes", () => HttpResponse.json(busy, { status: 409 })));
    const left = replies(HttpResponse.json(busy), HttpResponse.json(idleJob({ state: "done", mix: MADE })));
    const mixes = new Mixes();
    expect(await mixes.start({ family: "House" }, "House journey")).toBe(false);
    expect(mixes.problem).toBe("Another mix is still being made. Wait for it to finish first.");
    await vi.waitFor(() => expect(left).toHaveLength(1));
    await vi.advanceTimersByTimeAsync(2000);
    await vi.waitFor(() => expect(mixes.problem).toBeNull());
  });
});

group("moving a mix to the Bin", () => {
  it("forgets what it had of the mix", async () => {
    const mixes = new Mixes();
    await mixes.refresh();
    await mixes.open(MADE);
    mixes.fresh = MADE;
    mixes.missing = [MADE, "20261102-2100-techno-peak"];
    await mixes.remove(MADE);
    expect([mixes.documents[MADE], mixes.missing, mixes.fresh]).toEqual([
      undefined,
      ["20261102-2100-techno-peak"],
      null,
    ]);
    expect(store.message?.text).toBe("Moved House journey to the Bin");
  });
});
