import { api, ApiError } from "./api";
import { clock } from "./format";
import { problemText, sources } from "./sources.svelte";
import { store, type Tone } from "./store.svelte";
import type {
  LibraryStatus,
  PipelineState,
  PipelineStatus,
  PipelineStep,
  StepName,
  StepState,
} from "./types";

export const STEPS: { name: StepName; label: string; about: string }[] = [
  { name: "scan", label: "Scan", about: "Find new, changed and removed music files" },
  { name: "discogs", label: "Discogs", about: "Look up each release's styles on Discogs" },
  { name: "analyse", label: "Analyse", about: "Measure tempo, key, energy and sound" },
  { name: "cluster", label: "Cluster", about: "Sort tracks into crates, keeping your changes" },
  { name: "export", label: "Export", about: "Write the rekordbox library" },
];

const EVERY_STEP: Record<StepName, boolean> = {
  scan: true,
  discogs: true,
  analyse: true,
  cluster: true,
  export: true,
};
const RELOADS: readonly StepName[] = ["cluster", "export"];
const POLL_MS = 1000;
const IDLE: PipelineStatus = { state: "idle", steps: [], log: [], error: null };

export function stepLine(step: PipelineStep): string {
  const lines: Record<StepState, () => string> = {
    waiting: () => "Waiting",
    running: () => step.message ?? step.summary ?? "Starting…",
    done: () => step.summary ?? "Done",
    failed: () => step.summary ?? "Failed",
    skipped: () => "Skipped",
    stopped: () => "Stopped",
  };
  return lines[step.state]();
}

export function elapsed(step: Pick<PipelineStep, "started" | "finished">, now: number): string {
  const started = Date.parse(step.started ?? "");
  if (Number.isNaN(started)) {
    return "";
  }
  const ended = step.finished ? Date.parse(step.finished) : now;
  return clock(Math.max(0, (ended - started) / 1000));
}

export function outcome(status: PipelineStatus): { text: string; tone: Tone } | null {
  const outcomes: Partial<Record<PipelineState, () => { text: string; tone: Tone }>> = {
    done: () => ({ text: "Library updated", tone: "ok" }),
    failed: () => ({ text: status.error ?? "The update failed", tone: "error" }),
    stopped: () => ({ text: "Update stopped", tone: "error" }),
  };
  return outcomes[status.state]?.() ?? null;
}

function finishedSteps(status: PipelineStatus): number {
  return status.steps.filter((step) => step.state === "done").length;
}

function startProblem(error: unknown): string {
  if (error instanceof ApiError && error.status === 409 && !error.explained) {
    return "The library is already being updated.";
  }
  return problemText(error);
}

export class Updater {
  status = $state.raw<PipelineStatus>(IDLE);
  facts = $state.raw<LibraryStatus | null>(null);
  factsUnreadable = $state(false);
  picked = $state<Partial<Record<StepName, boolean>>>({});
  problem = $state<string | null>(null);
  finishing = $state(false);
  #poller: ReturnType<typeof setTimeout> | undefined;
  #started = false;

  get running(): boolean {
    return this.status.state === "running";
  }

  get chosen(): Record<StepName, boolean> {
    return { ...EVERY_STEP, discogs: store.settings.discogs === true, ...this.picked };
  }

  get steps(): StepName[] {
    return STEPS.map((step) => step.name).filter((name) => this.chosen[name]);
  }

  get retrySteps(): StepName[] {
    return STEPS.map((step) => step.name).filter((name) => name === "analyse" || this.chosen[name]);
  }

  toggle(name: StepName): void {
    this.picked = { ...this.picked, [name]: !this.chosen[name] };
  }

  unpick(name: StepName): void {
    this.picked = Object.fromEntries(Object.entries(this.picked).filter(([each]) => each !== name));
  }

  chooseDefaults(): void {
    this.picked = {};
  }

  get rebuildsCrates(): boolean {
    return this.chosen.cluster;
  }

  async boot(): Promise<void> {
    if (this.#started) {
      return;
    }
    this.#started = true;
    await Promise.all([this.refreshFacts(), this.poll()]);
  }

  async refreshFacts(): Promise<void> {
    try {
      this.facts = await api.status();
      this.factsUnreadable = false;
    } catch {
      this.factsUnreadable = this.facts === null;
    }
  }

  async poll(): Promise<void> {
    clearTimeout(this.#poller);
    const before = this.status;
    try {
      this.status = await api.pipeline();
    } catch {
      return;
    }
    if (before.state === "running" && !this.running) {
      this.finishing = true;
      await this.#finish().finally(() => {
        this.finishing = false;
      });
    }
    if (this.running && finishedSteps(this.status) > finishedSteps(before)) {
      void Promise.all([this.refreshFacts(), sources.load()]);
    }
    if (this.running) {
      this.#poller = setTimeout(() => void this.poll(), POLL_MS);
    }
  }

  async #finish(): Promise<void> {
    const result = outcome(this.status);
    await Promise.all([this.refreshFacts(), sources.load()]);
    const rebuilt = this.status.steps.some((step) => RELOADS.includes(step.name) && step.state === "done");
    if (rebuilt && store.dirty) {
      store.flash("Library updated, but your unsaved crate changes are still showing", "error");
      return;
    }
    if (rebuilt) {
      await store.load();
    }
    if (result) {
      store.flash(result.text, result.tone);
    }
  }

  async start(retry = false): Promise<boolean> {
    this.problem = null;
    try {
      this.status = retry
        ? await api.startPipeline(this.retrySteps, true)
        : await api.startPipeline(this.steps);
      void this.poll();
      return true;
    } catch (error) {
      this.problem = startProblem(error);
      if (error instanceof ApiError && error.status === 409) {
        void this.poll();
      }
      return false;
    }
  }

  async stop(): Promise<void> {
    try {
      await api.stopPipeline();
    } catch {
      this.problem = "Couldn't stop the update. Is Crate still running?";
      return;
    }
    await this.poll();
  }
}

export const updater = new Updater();
