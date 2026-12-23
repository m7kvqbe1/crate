import { api, ApiError } from "./api";
import type { GridFix, GridState } from "./types";

export const NO_FIX: GridFix = { shift: 0, nudge: 0, tempo: 1, deck: null };
export const NUDGE_SECONDS = 0.005;
const MAX_SHIFT = 16;
const MAX_NUDGE = 0.25;
const TEMPOS = [0.5, 1, 2];

function clamp(value: number, limit: number): number {
  return Math.max(-limit, Math.min(limit, value));
}

function beats(count: number): string {
  return count === 1 ? "1 beat" : `${count} beats`;
}

export function moved(fix: GridFix, beatsLater: number): GridFix {
  return { ...fix, shift: clamp(fix.shift + beatsLater, MAX_SHIFT) };
}

export function nudged(fix: GridFix, steps: number): GridFix {
  const seconds = Math.round((fix.nudge + steps * NUDGE_SECONDS) * 1000) / 1000;
  return { ...fix, nudge: clamp(seconds, MAX_NUDGE) };
}

export function retimed(fix: GridFix, factor: number): GridFix {
  const tempo = fix.tempo * factor;
  return TEMPOS.includes(tempo) ? { ...fix, tempo } : fix;
}

export function toggled(state: GridState): GridFix {
  if (state.gridded) {
    return { ...state.fix, deck: state.found ? false : null };
  }
  return { ...state.fix, deck: state.found ? null : true };
}

export function fixLine(fix: GridFix): string {
  const tempoNames: Record<string, string> = { "0.5": "half tempo", "2": "double tempo" };
  const parts = [
    fix.shift ? `bar 1 ${beats(Math.abs(fix.shift))} ${fix.shift > 0 ? "later" : "earlier"}` : "",
    fix.nudge ? `${Math.round(Math.abs(fix.nudge) * 1000)} ms ${fix.nudge > 0 ? "later" : "earlier"}` : "",
    tempoNames[String(fix.tempo)] ?? "",
  ].filter(Boolean);
  return parts.length ? parts.join(", ") : "as Crate found it";
}

export function gridLine(state: GridState | null): string {
  if (!state) {
    return "Checking the grid…";
  }
  if (!state.analysed) {
    return "Crate hasn't found this track's beat yet.";
  }
  if (!state.gridded) {
    return "No grid on the deck.";
  }
  return `Grid ${state.bpm?.toFixed(2) ?? "?"} BPM, ${fixLine(state.fix)}.`;
}

export class GridFixer {
  state = $state.raw<GridState | null>(null);
  problem = $state<string | null>(null);
  saving = $state(false);

  async load(path: string): Promise<void> {
    this.problem = null;
    if (this.state?.path !== path) {
      this.state = null;
    }
    try {
      this.state = await api.grid(path);
    } catch (error) {
      this.problem = error instanceof ApiError ? error.message : "Couldn't read the grid.";
    }
  }

  async change(path: string, fix: GridFix): Promise<boolean> {
    if (this.saving) {
      return false;
    }
    this.saving = true;
    this.problem = null;
    try {
      this.state = await api.saveGrid(path, fix);
      return true;
    } catch (error) {
      this.problem = error instanceof ApiError ? error.message : "Couldn't save the fix.";
      return false;
    } finally {
      this.saving = false;
    }
  }

  forget(): void {
    this.state = null;
    this.problem = null;
  }
}

export const gridFixer = new GridFixer();
