import { api } from "./api";
import type { FirstStep, Settings } from "./types";

export const FIRST_STEPS: { id: FirstStep; text: string }[] = [
  { id: "play", text: "Play a crate" },
  { id: "tidy", text: "Rename a crate or move a track" },
  { id: "decks", text: "Write a USB stick or open Library" },
];

export const ALL_DONE_MS = 4000;

type Stored = Settings["firstSteps"];

export class FirstSteps {
  stored = $state<Stored>(undefined);

  get done(): FirstStep[] | null {
    return Array.isArray(this.stored) ? this.stored : null;
  }

  get finished(): boolean {
    return FIRST_STEPS.every((step) => this.done?.includes(step.id));
  }

  adopt(stored: Stored): void {
    this.stored = stored;
  }

  begin(): void {
    if (this.stored === undefined) {
      this.#keep([]);
    }
  }

  mark(step: FirstStep): void {
    const done = this.done;
    if (done && !done.includes(step)) {
      this.#keep([...done, step]);
    }
  }

  hide(): void {
    if (this.stored !== "hidden") {
      this.#keep("hidden");
    }
  }

  #keep(stored: NonNullable<Stored>): void {
    this.stored = stored;
    void api.saveSettings({ firstSteps: stored }).catch(() => undefined);
  }
}

export const firstSteps = new FirstSteps();
