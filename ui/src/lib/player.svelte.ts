import { mixFileUrl, snippetUrl } from "./api";
import { prefs } from "./prefs.svelte";
import type { ListRef } from "./store.svelte";
import type { ClipLength, MixDocument, Prefs } from "./types";

export type Playing =
  | { kind: "track"; path: string; queue: string[]; from: ListRef | null; clip: ClipLength }
  | { kind: "mix"; mix: MixDocument };

const RESTART_AFTER = 3;
export const BROWSER_TYPES = [".mp3", ".flac", ".wav"];
export const VOLUME_STEPS = 10;

export function mixTrackAt(mix: MixDocument, seconds: number): number {
  return mix.tracks.findLastIndex((track) => track.start <= seconds + 0.05);
}

function converts(playing: Playing): boolean {
  if (playing.kind !== "track" || playing.clip !== "full") {
    return false;
  }
  const path = playing.path.toLowerCase();
  return !BROWSER_TYPES.some((type) => path.endsWith(type));
}

export class Player {
  readonly audio: HTMLAudioElement;
  playing = $state.raw<Playing | null>(null);
  paused = $state(true);
  time = $state(0);
  duration = $state(0);
  error = $state<string | null>(null);
  changes = $state(0);
  #positions = $state.raw<Readonly<Record<string, number>>>({});
  #held = false;
  #restored = false;
  #setting: () => ClipLength;
  #remember: (changes: Partial<Prefs>) => void;

  constructor(
    clip: () => ClipLength,
    remember: (changes: Partial<Prefs>) => void,
    audio: HTMLAudioElement = new Audio(),
  ) {
    this.#setting = clip;
    this.#remember = remember;
    this.audio = audio;
    this.audio.preload = "auto";
    this.audio.addEventListener("play", () => {
      this.#restored = false;
      this.paused = false;
      this.changes += 1;
      this.error = null;
    });
    this.audio.addEventListener("pause", () => {
      this.paused = true;
      this.changes += 1;
    });
    this.audio.addEventListener("timeupdate", () => this.#tick());
    this.audio.addEventListener("durationchange", () => {
      this.duration = Number.isFinite(this.audio.duration) ? this.audio.duration : 0;
    });
    this.audio.addEventListener("ended", () => this.#ended());
    this.audio.addEventListener("error", () => {
      if (this.#restored) {
        this.stop();
        return;
      }
      this.paused = true;
      this.error = "Couldn't play that. Is the file still there?";
    });
    $effect.root(() => {
      $effect(() => {
        this.audio.volume = prefs.volume;
        this.audio.muted = prefs.muted;
      });
    });
  }

  get path(): string | null {
    return this.playing?.kind === "track" ? this.playing.path : null;
  }

  get mix(): MixDocument | null {
    return this.playing?.kind === "mix" ? this.playing.mix : null;
  }

  get from(): ListRef | null {
    return this.playing?.kind === "track" ? this.playing.from : null;
  }

  get clip(): ClipLength | null {
    return this.playing?.kind === "track" ? this.playing.clip : null;
  }

  get mixIndex(): number {
    return this.mix ? mixTrackAt(this.mix, this.time) : -1;
  }

  isPlaying(path: string): boolean {
    return this.path === path && !this.paused;
  }

  position(mixId: string): number | null {
    return this.mix?.id === mixId ? this.time : (this.#positions[mixId] ?? null);
  }

  #tick(): void {
    if (!this.playing) {
      return;
    }
    this.time = this.audio.currentTime;
    if (this.mix) {
      this.#positions = { ...this.#positions, [this.mix.id]: this.time };
    }
  }

  #ended(): void {
    if (this.playing?.kind === "track" && prefs.auto) {
      this.step(1);
    }
  }

  #source(playing: Playing): string {
    return playing.kind === "track"
      ? snippetUrl(playing.path, playing.clip)
      : mixFileUrl(playing.mix.id, "mix.mp3");
  }

  #start(): void {
    const playing = this.playing;
    if ((this.error || this.#held) && playing) {
      this.#load(playing, this.time);
      return;
    }
    this.audio.play()?.catch((reason: unknown) => {
      if (reason instanceof DOMException && reason.name === "AbortError") {
        return;
      }
      this.paused = true;
      this.error ??= "Couldn't play that. Is Crate Dig still running?";
    });
  }

  #show(playing: Playing, at: number): void {
    this.playing = playing;
    this.time = at;
    this.duration = 0;
    this.error = null;
  }

  #cue(playing: Playing, at: number): void {
    this.#show(playing, at);
    this.#held = false;
    this.audio.src = this.#source(playing);
    if (at) {
      this.audio.currentTime = at;
    }
  }

  #load(playing: Playing, at = 0): void {
    this.#restored = false;
    this.changes += 1;
    this.#cue(playing, at);
    this.#start();
  }

  restore(playing: Playing, at: number): void {
    this.#restored = true;
    if (converts(playing)) {
      this.#show(playing, at);
      this.#held = true;
      this.audio.removeAttribute("src");
      return;
    }
    this.#cue(playing, at);
  }

  playTrack(path: string, queue: string[], from: ListRef | null = null): void {
    const playing = this.playing;
    if (playing?.kind === "track" && playing.path === path) {
      this.playing = { ...playing, queue, from };
      this.toggle();
      return;
    }
    this.#load({ kind: "track", path, queue, from, clip: this.#setting() });
  }

  requeue(queue: string[]): void {
    const playing = this.playing;
    if (playing?.kind === "track" && queue.includes(playing.path)) {
      this.playing = { ...playing, queue };
    }
  }

  playMix(mix: MixDocument, at?: number): void {
    if (!mix.file) {
      return;
    }
    if (this.mix?.id === mix.id) {
      this.seek(at ?? this.time);
      this.#start();
      return;
    }
    this.#load({ kind: "mix", mix }, at ?? this.#positions[mix.id] ?? 0);
  }

  toggle(): void {
    if (!this.playing) {
      return;
    }
    if (this.error || this.audio.paused) {
      this.#start();
      return;
    }
    this.audio.pause();
  }

  pause(): void {
    this.audio.pause();
  }

  seek(seconds: number): void {
    const limit = this.duration || Number.POSITIVE_INFINITY;
    this.audio.currentTime = Math.max(0, Math.min(seconds, limit));
    this.time = this.audio.currentTime;
    this.changes += 1;
  }

  seekShare(share: number): void {
    if (this.duration) {
      this.seek(share * this.duration);
    }
  }

  setVolume(level: number): void {
    this.#remember({ volume: Math.round(level * VOLUME_STEPS) / VOLUME_STEPS, muted: false });
  }

  nudgeVolume(steps: number): void {
    this.setVolume(prefs.volume + steps / VOLUME_STEPS);
  }

  toggleMute(): void {
    this.#remember({ muted: !prefs.muted });
  }

  step(offset: number): void {
    const playing = this.playing;
    if (playing?.kind === "mix") {
      this.#jumpTrack(playing.mix, offset);
      return;
    }
    if (playing?.kind === "track") {
      const index = playing.queue.indexOf(playing.path);
      const target = playing.queue[index + offset];
      if (target) {
        this.#load({ ...playing, path: target, clip: this.#setting() });
        return;
      }
      if (offset < 0) {
        this.seek(0);
        this.#start();
      }
    }
  }

  #jumpTrack(mix: MixDocument, offset: number): void {
    const current = mixTrackAt(mix, this.time);
    const into = this.time - (mix.tracks[current]?.start ?? 0);
    const restart = offset < 0 && into > RESTART_AFTER;
    const target = mix.tracks[Math.max(current + (restart ? 0 : offset), 0)];
    if (target) {
      this.seek(target.start);
      this.#start();
    }
  }

  stop(): void {
    this.#held = false;
    this.#restored = false;
    this.audio.pause();
    this.audio.removeAttribute("src");
    this.playing = null;
    this.time = 0;
    this.duration = 0;
    this.changes += 1;
  }
}
