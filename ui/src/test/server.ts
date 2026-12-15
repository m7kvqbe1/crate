import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { idleJob, library, mixDocument, mixSummaries, settings, suggestions } from "./fixtures";

export const handlers = [
  http.get("/api/library", () => HttpResponse.json(library())),
  http.get("/api/settings", () => HttpResponse.json(settings())),
  http.post("/api/settings", async ({ request }) =>
    HttpResponse.json(settings((await request.json()) as object)),
  ),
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
  http.post("/api/mixes", () =>
    HttpResponse.json(idleJob({ state: "running", stage: "planning" }), { status: 202 }),
  ),
];

export const server = setupServer(...handlers);
