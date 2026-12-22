import { http, HttpResponse } from "msw";
import { describe as group, expect, it } from "vitest";
import { gridsStatus, gridsStep } from "../test/fixtures";
import { server } from "../test/server";
import { Grids, gridsLine, waitingLine } from "./grids.svelte";

group("beat grids", () => {
  it.each([
    [1, "1 track has no beat grid yet."],
    [1234, "1,234 tracks have no beat grid yet."],
  ])("says %i waiting as %j", (waiting, expected) => {
    expect(waitingLine(waiting)).toBe(expected);
  });

  it.each([
    [gridsStatus({ state: "running", steps: [gridsStep()] }), "Starting…"],
    [
      gridsStatus({
        state: "running",
        steps: [gridsStep({ message: "analysing 20/225 tracks, 0.17 a second, about 20 min left" })],
      }),
      "analysing 20/225 tracks, 0.17 a second, about 20 min left",
    ],
    [gridsStatus({ state: "running", steps: [gridsStep({ summary: "20/225 tracks" })] }), "20/225 tracks"],
    [gridsStatus({ state: "running" }), "Starting…"],
  ])("describes %j as %j", (status, expected) => {
    expect(gridsLine(status)).toBe(expected);
  });

  it("reads how many tracks are waiting", async () => {
    server.use(http.get("/api/grids", () => HttpResponse.json(gridsStatus({ waiting: 42 }))));
    const grids = new Grids();
    await grids.load();
    expect([grids.waiting, grids.running]).toEqual([42, false]);
  });

  it("starts finding grids and follows them", async () => {
    server.use(
      http.get("/api/grids", () =>
        HttpResponse.json(gridsStatus({ state: "running", steps: [gridsStep()], waiting: 42 })),
      ),
    );
    const grids = new Grids();
    await grids.start();
    expect([grids.running, grids.waiting, grids.problem]).toEqual([true, 42, null]);
    await grids.stop();
  });

  it("says why grids couldn't start during a library update", async () => {
    server.use(
      http.post("/api/grids", () =>
        HttpResponse.json(
          { error: "your library is being updated: try again once that's done" },
          { status: 409 },
        ),
      ),
    );
    const grids = new Grids();
    await grids.start();
    expect(grids.problem).toBe("Your library is being updated: try again once that's done");
  });

  it.each([
    [
      gridsStatus({ state: "failed", steps: [gridsStep({ state: "failed", summary: "No models" })] }),
      "No models",
    ],
    [
      gridsStatus({ state: "failed", error: "Beat grids failed with exit code 1" }),
      "Beat grids failed with exit code 1",
    ],
    [gridsStatus({ state: "done" }), null],
  ])("tells a failure from %j", async (status, expected) => {
    server.use(http.get("/api/grids", () => HttpResponse.json(status)));
    const grids = new Grids();
    await grids.load();
    expect(grids.failure).toBe(expected);
  });
});
