import { clickUrl, mixFileUrl, snippetUrl } from "./api";
import { prefs } from "./prefs.svelte";
import { around, pick, rearrange, type Random } from "./shuffle";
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
  clicking = $state(false);
  #clicks = 0;
  #positions = $state.raw<Readonly<Record<string, number>>>({});
  #held = false;
  #restored = false;
  #order: string[] | null = null;
  #setting: () => ClipLength;
  #remember: (changes: Partial<Prefs>) => void;
  #random: Random;

  constructor(
    clip: () => ClipLength,
    remember: (changes: Partial<Prefs>) => void,
    audio: HTMLAudioElement = new Audio(),
    random: Random = Math.random,
  ) {
    this.#setting = clip;
    this.#remember = remember;
    this.#random = random;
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
    if (playing.kind === "mix") {
      return mixFileUrl(playing.mix.id, "mix.mp3");
    }
    return this.clicking ? clickUrl(playing.path, this.#clicks) : snippetUrl(playing.path, playing.clip);
  }

  setClicking(on: boolean): void {
    this.clicking = on;
    this.#reloadTrack();
  }

  clicksChanged(): void {
    this.#clicks += 1;
    if (this.clicking) {
      this.#reloadTrack();
    }
  }

  #reloadTrack(): void {
    const playing = this.playing;
    if (playing?.kind !== "track") {
      return;
    }
    const playingOn = !this.paused;
    const at = playing.clip === "full" ? this.time : 0;
    this.changes += 1;
    this.#cue({ ...playing, clip: "full" }, at);
    if (playingOn) {
      this.#start();
    }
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
      this.error ??= "Couldn't play that. Is Crate still running?";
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
    this.#order = null;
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
      this.#order = this.#order && rearrange(this.#order, path, queue, this.#random);
      this.toggle();
      return;
    }
    this.#order = this.#ordered(path, queue);
    this.#load({ kind: "track", path, queue, from, clip: this.#setting() });
  }

  #ordered(path: string, queue: string[]): string[] | null {
    if (!prefs.shuffle) {
      return null;
    }
    const current = this.path;
    return this.#order && current
      ? pick(this.#order, current, path, queue, this.#random)
      : around(path, queue, this.#random);
  }

  requeue(queue: string[]): void {
    const playing = this.playing;
    if (playing?.kind === "track" && queue.includes(playing.path)) {
      this.playing = { ...playing, queue };
      this.#order = this.#order && rearrange(this.#order, playing.path, queue, this.#random);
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
    this.#order = null;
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
      const sequence = this.#sequence(playing.path, playing.queue);
      const index = sequence.indexOf(playing.path);
      const target = sequence[index + offset];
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

  #sequence(path: string, queue: string[]): string[] {
    this.#order = prefs.shuffle ? this.#shuffled(path, queue) : null;
    return this.#order ?? queue;
  }

  #shuffled(path: string, queue: string[]): string[] {
    return this.#order?.includes(path) ? this.#order : around(path, queue, this.#random);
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
    this.#order = null;
    this.audio.pause();
    this.audio.removeAttribute("src");
    this.playing = null;
    this.time = 0;
    this.duration = 0;
    this.changes += 1;
  }
}
