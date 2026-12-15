import { Player } from "./player.svelte";
import { store } from "./store.svelte";

export const player = new Player(() => store.settings.clip);

export function desktop(): boolean {
  return typeof window !== "undefined" && "__TAURI__" in window;
}

type Tauri = { core: { invoke: (command: string) => Promise<unknown> } };

export function quitApp(): void {
  const tauri = (window as unknown as { __TAURI__?: Tauri }).__TAURI__;
  void tauri?.core.invoke("quit");
}
