import { api, ApiError } from "./api";
import { sentence } from "./format";
import { updater } from "./pipeline.svelte";
import { problemText, type Note } from "./sources.svelte";
import { store } from "./store.svelte";
import type { PipelineState, UsbFormat, UsbJob, UsbPlan, UsbStatus, Volume } from "./types";

const POLL_MS = 1000;
const UNITS = ["bytes", "KB", "MB", "GB", "TB"];

export const FORMATS: { id: UsbFormat; label: string; about: string }[] = [
  { id: "aiff", label: "Lossless", about: "FLAC and ALAC become AIFF. Best sound, biggest stick." },
  { id: "mp3", label: "Smaller", about: "FLAC and ALAC become 320 kbps MP3. About a third of the space." },
];

export function size(bytes: number): string {
  const power = Math.min(UNITS.length - 1, Math.max(0, Math.floor(Math.log10(Math.max(bytes, 1)) / 3)));
  const value = bytes / 1000 ** power;
  const digits = power > 0 && value < 10 ? 1 : 0;
  return `${value.toFixed(digits)} ${UNITS[power]}`;
}

export function needs(bytes: number, checked: boolean): string {
  if (!bytes) {
    return "No new music to copy (writing still updates the playlists)";
  }
  return `${checked ? "Needs" : "Needs about"} ${size(bytes)}`;
}

export function estimate(bytes: number): string {
  return bytes ? `about ${size(bytes)}` : "no new music";
}

export function volumeLine(volume: Volume): string {
  return [volume.filesystem, size(volume.size), `${size(volume.free)} free`].join(" · ");
}

function forgotten(status: UsbStatus): UsbStatus {
  const job = status.job;
  if (!job || job.state === "running") {
    return status;
  }
  return { ...status, job: { ...job, plan: null, dropping: 0 } };
}

export function fits(needed: number, volume: Volume): boolean {
  return needed <= volume.free;
}

export function progressLine(job: UsbJob): string {
  if (!job.step) {
    return job.check ? "Checking…" : "Starting…";
  }
  const counted = job.total
    ? ` · ${job.done.toLocaleString("en-GB")} of ${job.total.toLocaleString("en-GB")}`
    : "";
  return `${job.step}${counted}`;
}

export function leftOff(count: number): string {
  return count === 1 ? "1 track was left off" : `${count.toLocaleString("en-GB")} tracks were left off`;
}

function writtenNote(job: UsbJob, name: string): Note {
  if (job.left_off) {
    return { text: `Written to ${name}, but ${leftOff(job.left_off)}: see USB`, tone: "error" };
  }
  return { text: `Written to ${name}. Eject it before you unplug it.`, tone: "ok" };
}

function stoppedText(job: UsbJob, name: string): string {
  if (job.check) {
    return `Stopped checking ${name}.`;
  }
  return `Stopped writing ${name}. It still has the crates from its last write, if it had one. Write again to carry on.`;
}

function restartedText(job: UsbJob, name: string): string {
  if (job.check) {
    return `Crate Dig restarted before it finished checking ${name}.`;
  }
  return `Crate Dig restarted before ${name} was written. It still has the crates from its last write, if it had one. Write again to carry on.`;
}

function checkedNote(job: UsbJob, name: string): Note {
  if (job.plan?.problems.length) {
    return { text: `${name} can't be written yet: see USB`, tone: "error" };
  }
  return { text: `Checked ${name}: see USB for what a write would do`, tone: "ok" };
}

export function outcome(job: UsbJob, name: string): Note | null {
  const outcomes: Partial<Record<PipelineState, () => Note>> = {
    done: () => (job.check ? checkedNote(job, name) : writtenNote(job, name)),
    failed: () => ({ text: job.error ? sentence(job.error) : `Couldn't write to ${name}`, tone: "error" }),
    stopped: () => ({ text: stoppedText(job, name), tone: job.check ? "ok" : "error" }),
    idle: () => ({ text: restartedText(job, name), tone: "error" }),
  };
  return outcomes[job.state]?.() ?? null;
}

function startProblem(error: unknown): string {
  if (error instanceof ApiError && error.status === 409 && !error.explained) {
    return "A stick is already being written.";
  }
  return problemText(error);
}

export class Usb {
  status = $state.raw<UsbStatus | null>(null);
  target = $state<string | null>(null);
  format = $state<UsbFormat>("aiff");
  problem = $state<string | null>(null);
  unreadable = $state(false);
  #poller: ReturnType<typeof setTimeout> | undefined;
  #outdated = 0;

  get job(): UsbJob | null {
    return this.status?.job ?? null;
  }

  get running(): boolean {
    return this.job?.state === "running";
  }

  get writing(): string | null {
    const job = this.job;
    if (job?.state !== "running" || job.check) {
      return null;
    }
    return this.#name(job.target);
  }

  get activity(): string | null {
    const job = this.job;
    if (job?.state !== "running") {
      return null;
    }
    return `${this.#name(job.target)} is being ${job.check ? "checked" : "written"}`;
  }

  get plan(): UsbPlan | null {
    const job = this.job;
    const volume = this.volume;
    if (!job?.plan || !volume || job.target !== volume.path) {
      return null;
    }
    return job.plan.stick === volume.id && job.plan.format === this.format ? job.plan : null;
  }

  get dropping(): number {
    if (this.job?.plan) {
      return this.plan?.dropping ?? 0;
    }
    const shown = this.shown;
    return shown?.format === this.format ? shown.dropping : 0;
  }

  get volumes(): Volume[] {
    return this.status?.volumes ?? [];
  }

  get volume(): Volume | null {
    return this.volumes.find((volume) => volume.path === this.target) ?? null;
  }

  get shown(): UsbJob | null {
    const job = this.job;
    if (!job?.target || job.target !== this.target) {
      return null;
    }
    return !job.stick || job.stick === this.volume?.id ? job : null;
  }

  get ready(): boolean {
    return this.#readyFor(this.target);
  }

  choose(path: string): void {
    if (this.running) {
      return;
    }
    this.target = path;
    this.problem = null;
  }

  step(offset: number): void {
    if (this.running) {
      return;
    }
    const paths = this.volumes.map((volume) => volume.path);
    const index = paths.indexOf(this.target ?? "");
    const next = paths[Math.max(0, Math.min(paths.length - 1, index + offset))];
    if (next) {
      this.choose(next);
    }
  }

  outdate(): void {
    this.#outdated += 1;
    if (this.status) {
      this.status = forgotten(this.status);
    }
  }

  async load(): Promise<void> {
    clearTimeout(this.#poller);
    const before = this.job;
    const outdated = this.#outdated;
    try {
      const status = await api.usb();
      this.status = outdated === this.#outdated ? status : forgotten(status);
      this.unreadable = false;
    } catch {
      this.unreadable = this.status === null;
      this.#pollAgain();
      return;
    }
    this.#keepTarget();
    if (before?.state === "running" && !this.running) {
      this.#finish(before);
    }
    this.#pollAgain();
  }

  #pollAgain(): void {
    if (this.running) {
      this.#poller = setTimeout(() => void this.load(), POLL_MS);
    }
  }

  #readyFor(path: string | null): boolean {
    const volume = this.volumes.find((each) => each.path === path);
    return Boolean(volume?.usable && this.status?.playlists) && !this.running && !updater.running;
  }

  #idOf(path: string | null): string | null {
    return this.volumes.find((volume) => volume.path === path)?.id ?? null;
  }

  #name(path: string | null): string {
    return this.volumes.find((volume) => volume.path === path)?.name ?? "The stick";
  }

  #keepTarget(): void {
    const job = this.job;
    if (job?.state === "running" && job.target) {
      this.#retarget(job.target);
      this.format = job.format ?? this.format;
      return;
    }
    if (!this.volume) {
      this.#retarget((this.volumes.find((volume) => volume.usable) ?? this.volumes[0])?.path ?? null);
    }
  }

  #retarget(path: string | null): void {
    if (path !== this.target) {
      this.target = path;
      this.problem = null;
    }
  }

  #finish(before: UsbJob): void {
    const job = this.job?.state === "idle" ? { ...before, state: "idle" as const } : this.job;
    const name = this.volumes.find((volume) => volume.path === job?.target)?.name ?? "the stick";
    const result = job ? outcome(job, name) : null;
    if (result) {
      store.flash(result.text, result.tone, "usb");
    }
  }

  async start(check: boolean, prune = 0, target = this.target, stick = this.#idOf(target)): Promise<boolean> {
    if (!target || !this.#readyFor(target)) {
      return false;
    }
    this.problem = null;
    try {
      const job = await api.startUsb(target, this.format, check, prune, stick);
      this.status = this.status ? { ...this.status, job } : this.status;
      void this.load();
      return true;
    } catch (error) {
      this.problem = startProblem(error);
      if (error instanceof ApiError && error.status === 409) {
        void this.load();
      }
      return false;
    }
  }

  async stop(): Promise<void> {
    try {
      await api.stopUsb();
    } catch (error) {
      this.problem = problemText(error);
      return;
    }
    await this.load();
  }

  async eject(): Promise<void> {
    const volume = this.volume;
    if (!volume || this.running) {
      return;
    }
    this.problem = null;
    try {
      await api.eject(volume.path);
    } catch (error) {
      this.problem = problemText(error);
      return;
    }
    store.flash(`Ejected ${volume.name}. You can unplug it now.`);
    await this.load();
  }
}

export const usb = new Usb();
