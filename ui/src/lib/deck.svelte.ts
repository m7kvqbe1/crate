import { untrack } from "svelte";
import { api, ApiError } from "./api";
import { mixLength } from "./mixes.svelte";
import type { Playing } from "./player.svelte";
import { player } from "./session.svelte";
import { store } from "./store.svelte";
import type { DeckState } from "./types";

export const SAVE_EVERY_MS = 5000;

type TrackState = Extract<DeckState, { kind: "track" }>;
type MixState = Extract<DeckState, { kind: "mix" }>;
type Found = { playing: Playing; at: number } | "gone" | "unsure";

function current(): DeckState | null {
  const playing = player.playing;
  const at = player.time;
  if (!playing) {
    return null;
  }
  return playing.kind === "track"
    ? { kind: "track", path: playing.path, queue: playing.queue, clip: playing.clip, at }
    : { kind: "mix", id: playing.mix.id, at };
}

function inLibrary(path: string): boolean {
  return path in store.tracks;
}

function findTrack(saved: TrackState): Found {
  if (!inLibrary(saved.path)) {
    return "gone";
  }
  const queue = saved.queue.filter(inLibrary);
  return { playing: { kind: "track", path: saved.path, queue, from: null, clip: saved.clip }, at: saved.at };
}

async function findMix(saved: MixState): Promise<Found> {
  try {
    const mix = await api.mix(saved.id);
    return mix.file ? { playing: { kind: "mix", mix }, at: Math.min(saved.at, mixLength(mix)) } : "gone";
  } catch (error) {
    return error instanceof ApiError && error.status === 404 ? "gone" : "unsure";
  }
}

async function find(saved: DeckState | null): Promise<Found> {
  if (!saved) {
    return "unsure";
  }
  return saved.kind === "track" ? findTrack(saved) : findMix(saved);
}

function leave(): void {
  if (player.changes) {
    void api.leaveDeck(current()).catch(() => null);
  }
}

export class DeckMemory {
  #restoring = false;
  #sending = false;
  #again = false;

  async restore(): Promise<void> {
    if (this.#restoring) {
      return;
    }
    this.#restoring = true;
    const found = await find(await api.deck().catch(() => null));
    if (player.changes || found === "unsure") {
      return;
    }
    if (found === "gone") {
      await this.save();
      return;
    }
    player.restore(found.playing, found.at);
  }

  async save(): Promise<void> {
    if (this.#sending) {
      this.#again = true;
      return;
    }
    this.#sending = true;
    await api.saveDeck(current()).catch(() => null);
    this.#sending = false;
    if (this.#again) {
      this.#again = false;
      await this.save();
    }
  }

  watch(): () => void {
    const stop = $effect.root(() => {
      const ticking = $derived(player.playing !== null && !player.paused);
      $effect(() => {
        if (store.library) {
          untrack(() => void this.restore());
        }
      });
      $effect(() => {
        if (player.changes) {
          untrack(() => void this.save());
        }
      });
      $effect(() => {
        if (!ticking) {
          return;
        }
        const timer = setInterval(() => void this.save(), SAVE_EVERY_MS);
        return () => clearInterval(timer);
      });
    });
    window.addEventListener("pagehide", leave);
    return () => {
      stop();
      window.removeEventListener("pagehide", leave);
    };
  }
}

export function rememberDeck(): () => void {
  return new DeckMemory().watch();
}
