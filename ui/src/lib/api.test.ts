import { http, HttpResponse } from "msw";
import { expect, it } from "vitest";
import { server } from "../test/server";
import { api } from "./api";
import type { DeckState } from "./types";

function queue(length: number): string[] {
  return Array.from(
    { length },
    (_, index) => `/music/${"Some Artist - Some Long Track Name ".repeat(2)}${index}.flac`,
  );
}

it.each([
  ["keeps a short deck alive as the page closes", 10, true],
  ["still sends a deck too big for the browser to keep alive", 1000, false],
])("%s", async (_label, length, keepalive) => {
  const sent: [boolean, number][] = [];
  server.use(
    http.post("/api/deck", async ({ request }) => {
      const body = (await request.json()) as Extract<DeckState, { kind: "track" }>;
      sent.push([request.keepalive, body.queue.length]);
      return HttpResponse.json(body);
    }),
  );
  const deck: DeckState = {
    kind: "track",
    path: "/music/a.flac",
    queue: queue(length),
    clip: "full",
    at: 12,
  };
  await api.leaveDeck(deck);
  expect(sent).toEqual([[keepalive, length]]);
});
