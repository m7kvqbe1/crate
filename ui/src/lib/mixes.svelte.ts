import { untrack } from "svelte";
import { api, ApiError } from "./api";
import { neighbour } from "./crates";
import { problemText } from "./sources.svelte";
import { store, type Note } from "./store.svelte";
import type {
  Arc,
  Check,
  JobKind,
  MixDocument,
  MixJob,
  MixOptions,
  MixSummary,
  MixTrack,
  Playlist,
  Transition,
} from "./types";

export const NEW_MIX = "new";
export const ARCS: [Arc, string][] = [
  ["journey", "Journey: warm up, build, peak, then release"],
  ["rise", "Rise: a steady climb"],
  ["peak", "Peak: high energy from the start"],
  ["warm-up", "Warm-up: relaxed, with room to build"],
  ["closing", "Closing: bring the floor down gently"],
  ["flat", "Flat: hold the start track's energy"],
];
export const MINUTES = { min: 20, max: 120, step: 10 } as const;
export const LOUDNESS = { min: -24, max: -6, usual: -14 } as const;
const POLL_MS = 2000;

export type MixedRun = Pick<Playlist, "id" | "name">;

export type MixForm = {
  family: string;
  minutes: number;
  arc: Arc;
  start: string | null;
  seed: number;
  name: string;
  preview: boolean;
  planOnly: boolean;
  stems: boolean;
  loudness: number;
  saveRun: boolean;
};

const IDLE: MixJob = { state: "idle", stage: "", share: 0, mix: null, error: null, kind: "mix" };
const WORDS: Record<JobKind, { doing: string; subject: string; failed: string; lastFailed: string }> = {
  mix: { doing: "Making", subject: "the mix", failed: "The mix failed", lastFailed: "The last mix failed" },
  prepare: {
    doing: "Preparing",
    subject: "the tracks",
    failed: "Preparing failed",
    lastFailed: "Preparing failed",
  },
};

export function defaultName(form: Pick<MixForm, "family" | "arc">): string {
  return `${form.family} ${form.arc}`;
}

export function offeredFamily(wanted: string, families: readonly string[], fallback: string | null): string {
  return families.includes(wanted) ? wanted : (fallback ?? wanted);
}

export function clampMinutes(minutes: number): number {
  const rounded = Math.round(minutes / MINUTES.step) * MINUTES.step || 60;
  return Math.min(Math.max(rounded, MINUTES.min), MINUTES.max);
}

function tidySeed(seed: number): number {
  return Math.max(Math.trunc(seed) || 0, 0);
}

function tidyLoudness(loudness: number): number {
  const rounded = Number.isFinite(loudness) ? Math.round(loudness * 10) / 10 : LOUDNESS.usual;
  return Math.min(Math.max(rounded, LOUDNESS.min), LOUDNESS.max);
}

function rendering(form: MixForm): Pick<MixOptions, "preview" | "plan_only" | "stems" | "loudness"> {
  return {
    preview: form.preview,
    plan_only: form.planOnly,
    stems: form.stems,
    loudness: tidyLoudness(form.loudness),
  };
}

export function optionsFrom(form: MixForm): Partial<MixOptions> {
  return {
    family: form.family,
    minutes: clampMinutes(form.minutes),
    arc: form.arc,
    start: form.start,
    seed: tidySeed(form.seed),
    ...rendering(form),
    save_run: form.saveRun,
    name: form.name.trim() || null,
  };
}

export function runOptions(form: MixForm, run: string, name: string): Partial<MixOptions> {
  return {
    run,
    arc: form.arc,
    seed: tidySeed(form.seed),
    ...rendering(form),
    name: name.trim() || null,
  };
}

export type Adjustment = { label: string; value: string };

function sign(value: number): string {
  return value > 0 ? "+" : "−";
}

export function adjustments(track: Pick<MixTrack, "stretch" | "shift">): Adjustment[] {
  const stretch = Math.round(track.stretch * 10) / 10;
  const semitones = Math.abs(track.shift);
  return [
    stretch ? { label: "Stretch", value: `${sign(stretch)}${Math.abs(stretch).toFixed(1)}%` } : null,
    semitones
      ? { label: "Pitch", value: `${sign(track.shift)}${semitones} semitone${semitones === 1 ? "" : "s"}` }
      : null,
  ].filter((entry): entry is Adjustment => entry !== null);
}

export function mixPath(mix: Pick<MixDocument, "file" | "folder">): string {
  return mix.file ? `${mix.folder}/${mix.file}` : mix.folder;
}

export function mixLength(mix: MixDocument): number {
  return mix.seconds || Math.max(0, ...mix.tracks.map((track) => track.leaves)) || 1;
}

export function checkOf(mix: MixDocument, index: number): Check | null {
  return mix.transitions[index]?.check ?? mix.report?.transitions[index] ?? null;
}

export function handover(transition: Transition): string {
  return `${transition.label ?? transition.kind}${transition.bars ? `, ${transition.bars} bars` : ""}`;
}

function stageLabel(job: MixJob): string {
  return job.stage ? `${job.stage[0]?.toUpperCase()}${job.stage.slice(1)}` : "Starting";
}

export function jobLine(job: MixJob, making: string): string {
  const lines: Partial<Record<MixJob["state"], () => string>> = {
    running: () => `${making ? `${WORDS[job.kind].doing} ${making} · ` : ""}${stageLabel(job)}`,
    failed: () =>
      `${WORDS[job.kind].lastFailed} while ${job.stage || "starting"}: ${job.error ?? "unknown error"}`,
  };
  return lines[job.state]?.() ?? "";
}

export function jobShare(job: MixJob): string {
  return `${Math.round(job.share * 100)}%`;
}

function finished(job: MixJob, kind: JobKind, made: MixSummary | undefined, making: string): Note {
  const words = WORDS[kind];
  const subject = making || words.subject;
  const doing = words.doing.toLowerCase();
  const done: Record<JobKind, string> = {
    mix: made ? `Made “${made.name}”` : "The mix is ready",
    prepare: `Prepared ${subject} · ${job.stage}`,
  };
  const messages: Record<MixJob["state"], Note> = {
    done: { text: done[kind], tone: "ok" },
    failed: { text: `${words.failed}: see Mixes`, tone: "error" },
    idle: { text: `Crate restarted before it finished ${doing} ${subject}`, tone: "error" },
    stopped: { text: `Stopped ${doing} ${subject}`, tone: "ok" },
    running: { text: "", tone: "ok" },
  };
  return messages[job.state];
}

function startProblem(error: unknown): string {
  if (error instanceof ApiError && error.status === 409) {
    return "Another mix is still being made. Wait for it to finish first.";
  }
  if (error instanceof ApiError && error.status) {
    return error.message;
  }
  return "Crate isn't answering. Is it still running?";
}

export class Mixes {
  list = $state.raw<MixSummary[]>([]);
  documents = $state.raw<Record<string, MixDocument>>({});
  missing = $state.raw<readonly string[]>([]);
  current = $state<string>(NEW_MIX);
  cursor = $state(0);
  job = $state.raw<MixJob>(IDLE);
  making = $state("");
  fresh = $state<string | null>(null);
  problem = $state<string | null>(null);
  why = $state(false);
  form = $state<MixForm>({
    family: "House",
    minutes: 60,
    arc: "journey",
    start: null,
    seed: 0,
    name: "",
    preview: false,
    planOnly: false,
    stems: true,
    loudness: LOUDNESS.usual,
    saveRun: false,
  });
  #poller: ReturnType<typeof setTimeout> | undefined;
  #started = false;
  #savesRun = false;

  get busy(): boolean {
    return this.job.state === "running";
  }

  get document(): MixDocument | null {
    return this.documents[this.current] ?? null;
  }

  get visible(): MixSummary[] {
    const words = store.filter.toLowerCase().split(/\s+/).filter(Boolean);
    return this.list.filter((mix) => words.every((word) => mix.name.toLowerCase().includes(word)));
  }

  get opened(): MixSummary | null {
    return this.list.find((mix) => mix.id === this.current) ?? null;
  }

  async remove(id: string): Promise<void> {
    const name = this.list.find((mix) => mix.id === id)?.name ?? id;
    const shown = this.visible;
    try {
      this.list = (await api.deleteMix(id)).mixes;
      store.flash(`Moved ${name} to the Bin`);
    } catch (error) {
      store.flash(problemText(error), "error");
      await this.refresh();
    }
    this.#drop(id, shown);
  }

  #drop(id: string, shown: MixSummary[]): void {
    if (this.list.some((mix) => mix.id === id)) {
      return;
    }
    this.documents = Object.fromEntries(Object.entries(this.documents).filter(([key]) => key !== id));
    this.missing = this.missing.filter((each) => each !== id);
    this.fresh = this.fresh === id ? null : this.fresh;
    if (this.current === id) {
      store.pane = "lists";
      void this.open(neighbour(shown, this.list, id) ?? NEW_MIX);
    }
  }

  async boot(): Promise<void> {
    if (this.#started) {
      return;
    }
    this.#started = true;
    await Promise.all([this.refresh(), this.poll()]);
    const newest = this.list[0];
    if (this.current === NEW_MIX && !this.making && this.job.state !== "running" && newest) {
      await this.open(newest.id);
    }
  }

  async refresh(): Promise<void> {
    try {
      this.list = await api.mixes();
    } catch {
      return;
    }
  }

  async open(id: string): Promise<void> {
    if (this.current !== id) {
      this.cursor = 0;
    }
    this.current = id;
    if (id === NEW_MIX || this.documents[id]) {
      return;
    }
    try {
      const mix = await api.mix(id);
      this.documents = { ...this.documents, [id]: mix };
    } catch {
      this.missing = [...this.missing, id];
    }
  }

  async poll(): Promise<void> {
    clearTimeout(this.#poller);
    const before = untrack(() => this.job);
    try {
      this.job = await api.mixJob();
    } catch {
      this.#pollAgain();
      return;
    }
    if (before.state === "running" && this.job.state !== "running") {
      await this.#finish(this.job, before.kind);
    }
    this.#pollAgain();
  }

  #pollAgain(): void {
    if (this.job.state === "running") {
      this.#poller = setTimeout(() => void this.poll(), POLL_MS);
    }
  }

  async #finish(job: MixJob, kind: JobKind): Promise<void> {
    await this.refresh();
    const made = this.list.find((mix) => mix.id === job.mix);
    const message = finished(job, kind, made, this.making);
    this.fresh = made?.id ?? this.fresh;
    this.making = "";
    this.problem = null;
    store.flash(message.text, message.tone, "mixes");
    if (this.#savesRun && job.state === "done") {
      await store.loadRuns();
    }
    if (made && this.current === NEW_MIX) {
      await this.open(made.id);
    }
  }

  start(options: Partial<MixOptions>, label: string): Promise<boolean> {
    this.#savesRun = Boolean(options.save_run);
    return this.#launch(() => api.startMix(options), label);
  }

  prepare(family: string): Promise<boolean> {
    this.#savesRun = false;
    return this.#launch(() => api.prepareMixes(family), family);
  }

  async #launch(request: () => Promise<MixJob>, label: string): Promise<boolean> {
    this.problem = null;
    this.making = label;
    this.current = NEW_MIX;
    try {
      this.job = await request();
      void this.poll();
      return true;
    } catch (error) {
      this.making = "";
      this.problem = startProblem(error);
      if (error instanceof ApiError && error.status === 409) {
        void this.poll();
      }
      return false;
    }
  }

  async stop(): Promise<void> {
    if (!this.busy) {
      return;
    }
    try {
      await api.stopMix();
    } catch (error) {
      store.flash(problemText(error), "error");
    }
    await this.poll();
  }

  makeFromForm(): Promise<boolean> {
    const name = this.form.name.trim();
    return this.start(optionsFrom(this.form), name || defaultName(this.form));
  }

  async makeFromRun(run: MixedRun, name: string): Promise<boolean> {
    const made = await this.start(
      runOptions(this.form, run.id, name),
      name.trim() || `a mix of “${run.name}”`,
    );
    if (made) {
      store.setTab("mixes");
    }
    return made;
  }

  pickStart(path: string | null): void {
    this.form.start = path;
    const family = path ? store.tracks[path]?.family : null;
    if (family && store.families.includes(family)) {
      this.form.family = family;
    }
  }

  offerFamilies(): void {
    this.form.family = offeredFamily(this.form.family, store.families, store.defaultFamily);
  }
}

export const mixes = new Mixes();
