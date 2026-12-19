import { describe as group, expect, it } from "vitest";
import { pipelineStatus, pipelineStep, settings } from "../test/fixtures";
import { elapsed, outcome, stepLine, Updater } from "./pipeline.svelte";
import { store } from "./store.svelte";

group("library updates", () => {
  it.each([
    [pipelineStep("scan"), "Waiting"],
    [pipelineStep("scan", { state: "running" }), "Starting…"],
    [pipelineStep("scan", { state: "running", message: "Reading tags 120/240" }), "Reading tags 120/240"],
    [
      pipelineStep("discogs", {
        state: "running",
        summary: "Discogs isn't answering, so trying again in 5 s",
      }),
      "Discogs isn't answering, so trying again in 5 s",
    ],
    [
      pipelineStep("discogs", {
        state: "running",
        message: "looking up 3/48",
        summary: "[3/48] Baaz - Beleaf: House",
      }),
      "looking up 3/48",
    ],
    [pipelineStep("scan", { state: "done", summary: "Found 3,412 tracks" }), "Found 3,412 tracks"],
    [pipelineStep("scan", { state: "done" }), "Done"],
    [pipelineStep("analyse", { state: "failed", summary: "MemoryError" }), "MemoryError"],
    [pipelineStep("cluster", { state: "skipped" }), "Skipped"],
    [pipelineStep("analyse", { state: "stopped" }), "Stopped"],
  ])("describes %j as %j", (step, expected) => {
    expect(stepLine(step)).toBe(expected);
  });

  it.each([
    [{ started: null, finished: null }, ""],
    [{ started: "2026-12-15T19:00:00", finished: "2026-12-15T19:00:42" }, "00:42"],
    [{ started: "2026-12-15T19:00:00", finished: null }, "01:30"],
    [{ started: "2026-12-15T17:59:00", finished: "2026-12-15T19:00:30" }, "1:01:30"],
  ])("times %j as %j", (step, expected) => {
    expect(elapsed(step, Date.parse("2026-12-15T19:01:30"))).toBe(expected);
  });

  it.each([
    [pipelineStatus({ state: "done" }), { text: "Library updated", tone: "ok" }],
    [
      pipelineStatus({ state: "failed", error: "Analyse failed with exit code 1" }),
      { text: "Analyse failed with exit code 1", tone: "error" },
    ],
    [pipelineStatus({ state: "failed" }), { text: "The update failed", tone: "error" }],
    [pipelineStatus({ state: "stopped" }), { text: "Update stopped", tone: "error" }],
    [pipelineStatus({ state: "running" }), null],
    [pipelineStatus(), null],
  ])("sums up %j", (status, expected) => {
    expect(outcome(status)).toEqual(expected);
  });

  it.each([
    [{}, ["scan", "analyse", "cluster", "export"]],
    [{ discogs: false }, ["scan", "analyse", "cluster", "export"]],
    [{ discogs: true }, ["scan", "discogs", "analyse", "cluster", "export"]],
  ])("chooses the default steps for %j, and goes back to them", (saved, expected) => {
    store.settings = settings(saved);
    const updater = new Updater();
    expect(updater.steps).toEqual(expected);
    updater.toggle("discogs");
    updater.toggle("export");
    expect(updater.steps).not.toEqual(expected);
    updater.chooseDefaults();
    expect(updater.steps).toEqual(expected);
  });

  it("lets the Discogs step follow the setting again", () => {
    store.settings = settings({ discogs: false });
    const updater = new Updater();
    updater.toggle("discogs");
    updater.toggle("export");
    expect(updater.steps).toEqual(["scan", "discogs", "analyse", "cluster"]);
    updater.unpick("discogs");
    expect(updater.steps).toEqual(["scan", "analyse", "cluster"]);
  });
});
