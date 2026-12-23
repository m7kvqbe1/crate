import { gridFixer, NO_FIX, toggled } from "./gridfix.svelte";
import { player } from "./session.svelte";
import type { GridFix } from "./types";

export function toggleClick(): void {
  if (player.path) {
    player.setClicking(!player.clicking);
  }
}

async function saved(fix: (current: GridFix) => GridFix): Promise<void> {
  const path = player.path;
  const state = gridFixer.state;
  if (!path || !player.clicking || state?.path !== path || !state.analysed) {
    return;
  }
  if (await gridFixer.change(path, fix(state.fix))) {
    player.clicksChanged();
  }
}

export function fixGrid(change: (fix: GridFix) => GridFix): Promise<void> {
  return saved(change);
}

export function toggleDeck(): Promise<void> {
  const state = gridFixer.state;
  return state ? saved(() => toggled(state)) : Promise.resolve();
}

export function resetGrid(): Promise<void> {
  return saved(() => NO_FIX);
}
