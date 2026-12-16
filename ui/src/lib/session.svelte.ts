import { Player } from "./player.svelte";
import { store } from "./store.svelte";

export const player = new Player(
  () => store.settings.clip,
  (changes) => store.savePrefs(changes),
);

export function desktop(): boolean {
  return typeof window !== "undefined" && "__TAURI__" in window;
}

type Tauri = { core: { invoke: (command: string, args?: Record<string, unknown>) => Promise<unknown> } };

export type QuitRequest = { unprompted?: boolean };

declare global {
  interface Window {
    crate?: { quit: (request?: QuitRequest) => void };
  }
}

function tauri(): Tauri | undefined {
  return (window as unknown as { __TAURI__?: Tauri }).__TAURI__;
}

export function quitApp(): void {
  void tauri()?.core.invoke("quit");
}

export function guardQuit(reason: string | null): void {
  void tauri()?.core.invoke("guard", { reason });
}
