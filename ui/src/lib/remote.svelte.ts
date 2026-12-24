import { untrack } from "svelte";
import { api } from "./api";
import { crateName } from "./format";
import { prefs } from "./prefs.svelte";
import { player } from "./session.svelte";
import { failure, store, type ListRef } from "./store.svelte";
import type { NowPlaying, RemoteCommand, RemoteInfo, RemoteSetup, RemoteState } from "./types";

export const REPORT_EVERY_MS = 5000;
export const RETRY_MS = 3000;

type Handlers = {
  [Action in RemoteCommand["action"]]: (command: Extract<RemoteCommand, { action: Action }>) => void;
};

function fileName(path: string): string {
  return path.split("/").at(-1) ?? path;
}

function pick(queue: string[]): string | undefined {
  return prefs.shuffle ? queue[Math.floor(Math.random() * queue.length)] : queue[0];
}

export function playCrate(id: string): void {
  const from: ListRef = { tab: "crates", id };
  const queue = store.queue(from) ?? [];
  const first = pick(queue);
  if (first) {
    player.playTrack(first, queue, from);
  }
}

async function playMix(id: string): Promise<void> {
  const mix = await api.mix(id).catch(() => null);
  if (mix) {
    player.playMix(mix);
  }
}

const handlers: Handlers = {
  toggle: () => player.toggle(),
  next: () => player.step(1),
  previous: () => player.step(-1),
  seek: ({ seconds }) => player.seek(seconds),
  volume: ({ level }) => player.setVolume(level),
  crate: ({ id }) => playCrate(id),
  mix: ({ id }) => void playMix(id),
};

export function obey(command: RemoteCommand): void {
  const handle = handlers[command.action] as (command: RemoteCommand) => void;
  handle(command);
}

export function nowPlaying(): NowPlaying | null {
  const playing = player.playing;
  if (!playing) {
    return null;
  }
  if (playing.kind === "mix") {
    const index = player.mixIndex;
    const track = playing.mix.tracks[index];
    return {
      kind: "mix",
      list: playing.mix.name,
      listId: playing.mix.id,
      title: track?.title ?? playing.mix.name,
      artist: track?.artist ?? "",
      index: index + 1,
      of: playing.mix.tracks.length,
    };
  }
  const track = store.tracks[playing.path];
  const from = playing.from;
  const list = from ? store.playlists(from.tab).find((playlist) => playlist.id === from.id) : undefined;
  return {
    kind: "track",
    list: list ? crateName(list) : null,
    listId: from?.id ?? null,
    title: track?.title || fileName(playing.path),
    artist: track?.artist ?? "",
    index: null,
    of: null,
  };
}

export function snapshot(): RemoteState {
  return {
    playing: nowPlaying(),
    paused: player.paused,
    time: player.time,
    duration: player.duration,
    volume: prefs.volume,
    muted: prefs.muted,
    error: player.error,
    crates: store.crates
      .filter((crate) => crate.tracks.length)
      .map((crate) => ({ id: crate.id, name: crateName(crate), tracks: crate.tracks.length })),
  };
}

export function pairingUrl(info: RemoteInfo): string {
  return `${info.urls[0] ?? ""}#code=${info.code}`;
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export class PhoneRemote {
  setup = $state<RemoteSetup | null>(null);
  #session = 0;
  #unwatch: (() => void) | null = null;

  get info(): RemoteInfo | null {
    const setup = this.setup;
    return setup?.enabled && setup.code ? { urls: setup.urls, code: setup.code } : null;
  }

  get on(): boolean {
    return this.setup?.enabled ?? false;
  }

  async #listen(session: number): Promise<void> {
    while (session === this.#session) {
      const waiting = await api.remoteCommands().catch(() => null);
      if (session !== this.#session) {
        return;
      }
      if (!waiting) {
        await wait(RETRY_MS);
        continue;
      }
      const { commands, ...setup } = waiting;
      this.setup = setup;
      commands.forEach(obey);
    }
  }

  #report(): void {
    void api.reportRemote(snapshot()).catch(() => null);
  }

  #watch(): () => void {
    return $effect.root(() => {
      const ticking = $derived(player.playing !== null && !player.paused);
      $effect(() => {
        void [
          player.changes,
          player.paused,
          player.duration,
          player.mixIndex,
          prefs.volume,
          prefs.muted,
          store.crates,
        ];
        untrack(() => this.#report());
      });
      $effect(() => {
        if (!ticking) {
          return;
        }
        const timer = setInterval(() => this.#report(), REPORT_EVERY_MS);
        return () => clearInterval(timer);
      });
    });
  }

  #halt(): void {
    this.#session += 1;
    this.#unwatch?.();
    this.#unwatch = null;
  }

  #apply(setup: RemoteSetup): void {
    this.setup = setup;
    if (!setup.enabled) {
      this.#halt();
      return;
    }
    if (!this.#unwatch) {
      this.#session += 1;
      this.#unwatch = this.#watch();
      void this.#listen(this.#session);
    }
  }

  async turn(on: boolean): Promise<boolean> {
    try {
      this.#apply(await api.switchRemote(on));
      return true;
    } catch (error) {
      store.flash(failure(error, `Couldn't turn the phone remote ${on ? "on" : "off"}`), "error");
      return false;
    }
  }

  async forget(): Promise<void> {
    try {
      this.#apply(await api.forgetPhones());
    } catch (error) {
      store.flash(failure(error, "Couldn't forget the paired phones"), "error");
    }
  }

  start(): () => void {
    const session = this.#session;
    void api
      .remote()
      .then((found) => {
        if (session === this.#session) {
          this.#apply(found);
        }
      })
      .catch(() => null);
    return () => this.#halt();
  }
}

export const phoneRemote = new PhoneRemote();
