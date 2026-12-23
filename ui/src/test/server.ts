import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import type { GridFix, StepName, UsbFormat } from "../lib/types";
import {
  idleJob,
  library,
  libraryStatus,
  mixDocument,
  mixSummaries,
  pipelineStatus,
  pipelineStep,
  settings,
  setupStatus,
  suggestions,
  usbJob,
  usbStatus,
  gridsStatus,
  gridState,
  gridsStep,
} from "./fixtures";

export const handlers = [
  http.get("/api/library", () => HttpResponse.json(library())),
  http.get("/api/grid", ({ request }) =>
    HttpResponse.json(gridState({ path: new URL(request.url).searchParams.get("path") ?? "" })),
  ),
  http.post("/api/grid", async ({ request }) => {
    const { path, ...fix } = (await request.json()) as GridFix & { path: string };
    return HttpResponse.json(gridState({ path, fix }));
  }),
  http.get("/api/settings", () => HttpResponse.json(settings())),
  http.post("/api/settings", async ({ request }) =>
    HttpResponse.json(settings((await request.json()) as object)),
  ),
  http.get("/api/deck", () => HttpResponse.json(null)),
  http.post("/api/deck", async ({ request }) => HttpResponse.json(await request.json())),
  http.post("/api/save", async ({ request }) => {
    const body = (await request.json()) as { vibes: unknown[] };
    return HttpResponse.json({ saved: body.vibes.length });
  }),
  http.post("/api/runs", async ({ request }) => {
    const body = (await request.json()) as { runs: unknown[] };
    return HttpResponse.json({ saved: body.runs.length, runs: body.runs });
  }),
  http.get("/api/next", ({ request }) =>
    HttpResponse.json({ path: new URL(request.url).searchParams.get("path"), suggestions: suggestions() }),
  ),
  http.get("/api/mixes", () => HttpResponse.json(mixSummaries())),
  http.get("/api/mixes/job", () => HttpResponse.json(idleJob())),
  http.get("/api/mixes/:id", () => HttpResponse.json(mixDocument())),
  http.post("/api/mixes/delete", async ({ request }) => {
    const { id } = (await request.json()) as { id: string };
    return HttpResponse.json({ deleted: id, mixes: mixSummaries().filter((mix) => mix.id !== id) });
  }),
  http.post("/api/mixes", () =>
    HttpResponse.json(idleJob({ state: "running", stage: "planning" }), { status: 202 }),
  ),
  http.get("/api/status", () => HttpResponse.json(libraryStatus())),
  http.get("/api/pipeline", () => HttpResponse.json(pipelineStatus())),
  http.post("/api/pipeline", async ({ request }) => {
    const body = (await request.json()) as { steps: StepName[] };
    return HttpResponse.json(
      pipelineStatus({ state: "running", steps: body.steps.map((name) => pipelineStep(name)) }),
      { status: 202 },
    );
  }),
  http.post("/api/pipeline/stop", () => HttpResponse.json(pipelineStatus({ state: "stopped" }))),
  http.get("/api/setup", () => HttpResponse.json(setupStatus())),
  http.get("/api/usb", () => HttpResponse.json(usbStatus())),
  http.get("/api/grids", () => HttpResponse.json(gridsStatus())),
  http.post("/api/grids", () =>
    HttpResponse.json(gridsStatus({ state: "running", steps: [gridsStep()] }), { status: 202 }),
  ),
  http.post("/api/grids/stop", () => HttpResponse.json(gridsStatus({ state: "stopped" }))),
  http.get("/api/version", () => HttpResponse.json({ version: "1.11.1" })),
  http.post("/api/usb", async ({ request }) => {
    const body = (await request.json()) as { target: string; format: UsbFormat; check: boolean };
    return HttpResponse.json(usbJob({ state: "running", ...body }), { status: 202 });
  }),
  http.post("/api/usb/stop", () => HttpResponse.json(usbJob({ state: "running", step: "Stopping" }))),
  http.post("/api/usb/eject", async ({ request }) => {
    const body = (await request.json()) as { target: string };
    return HttpResponse.json({ ejected: body.target });
  }),
];

export const server = setupServer(...handlers);
