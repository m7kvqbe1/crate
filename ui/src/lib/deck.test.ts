import { http, HttpResponse } from "msw";
import { expect, it, vi } from "vitest";
import { library } from "../test/fixtures";
import { server } from "../test/server";
import type { DeckState } from "./types";

const LEFT_ON: DeckState = { kind: "track", path: "/music/b.mp3", queue: ["/music/b.mp3"], clip: 60, at: 12 };

function remembered(answer: () => Promise<DeckState> | DeckState): (DeckState | null)[] {
  const saves: (DeckState | null)[] = [];
  server.use(
    http.get("/api/deck", async () => HttpResponse.json(await answer())),
    http.post("/api/deck", async ({ request }) => {
      saves.push((await request.json()) as DeckState | null);
      return HttpResponse.json(null);
    }),
  );
  return saves;
}

function signal(): { promise: Promise<void>; fire: () => void } {
  const resolvers: (() => void)[] = [];
  const promise = new Promise<void>((resolve) => resolvers.push(resolve));
  return { promise, fire: () => resolvers.forEach((resolve) => resolve()) };
}

async function fresh() {
  vi.resetModules();
  const [{ DeckMemory }, { player }, { store }] = await Promise.all([
    import("./deck.svelte"),
    import("./session.svelte"),
    import("./store.svelte"),
  ]);
  store.library = library();
  return { memory: new DeckMemory(), player };
}

it("keeps the mix for next time when it can't be fetched", async () => {
  const saves = remembered(() => ({ kind: "mix", id: "20261215-0556-house-journey", at: 30 }));
  server.use(http.get("/api/mixes/:id", () => HttpResponse.json({ error: "busy" }, { status: 500 })));
  const { memory, player } = await fresh();
  await memory.restore();
  expect([player.playing, saves]).toEqual([null, []]);
});

it("keeps what you've started playing when the last deck arrives late", async () => {
  const answered = signal();
  const saves = remembered(async () => {
    await answered.promise;
    return LEFT_ON;
  });
  const { memory, player } = await fresh();
  const restoring = memory.restore();
  player.playTrack("/music/a.mp3", ["/music/a.mp3"]);
  answered.fire();
  await restoring;
  expect([player.path, player.time, player.paused, saves]).toEqual(["/music/a.mp3", 0, false, []]);
});
