import { api, ApiError } from "./api";
import { problemText } from "./sources.svelte";
import type { GridsJob, GridsStatus } from "./types";

const POLL_MS = 5000;
const count = new Intl.NumberFormat("en-GB");

export function waitingLine(waiting: number): string {
  const tracks = waiting === 1 ? "1 track has" : `${count.format(waiting)} tracks have`;
  return `${tracks} no beat grid yet.`;
}

export function gridsLine(status: GridsJob): string {
  const step = status.steps[0];
  return step?.message ?? step?.summary ?? "Starting…";
}

export class Grids {
  status = $state.raw<GridsStatus | null>(null);
  problem = $state<string | null>(null);
  #poller: ReturnType<typeof setTimeout> | undefined;

  get running(): boolean {
    return this.status?.state === "running";
  }

  get waiting(): number {
    return this.status?.waiting ?? 0;
  }

  get failure(): string | null {
    if (this.status?.state !== "failed") {
      return null;
    }
    return this.status.steps[0]?.summary ?? this.status.error;
  }

  async load(): Promise<void> {
    clearTimeout(this.#poller);
    try {
      this.status = await api.grids();
    } catch {
      return;
    }
    if (this.running) {
      this.#poller = setTimeout(() => void this.load(), POLL_MS);
    }
  }

  async start(): Promise<void> {
    this.problem = null;
    try {
      const job = await api.startGrids();
      this.status = { ...job, waiting: this.waiting };
    } catch (error) {
      this.problem =
        error instanceof ApiError && error.status === 409 && !error.explained ? null : problemText(error);
    }
    await this.load();
  }

  async stop(): Promise<void> {
    try {
      await api.stopGrids();
    } catch (error) {
      this.problem = problemText(error);
      return;
    }
    await this.load();
  }
}

export const grids = new Grids();
