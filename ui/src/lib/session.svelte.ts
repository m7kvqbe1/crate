import { Player } from "./player.svelte";
import { store } from "./store.svelte";

export const player = new Player(() => store.settings.clip);

export function desktop(): boolean {
  return typeof window !== "undefined" && "__TAURI__" in window;
}

type Tauri = { core: { invoke: (command: string, args?: Record<string, unknown>) => Promise<unknown> } };

declare global {
  interface Window {
    crateSort?: { quit: () => void };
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

export function quitReason(unsaved: boolean, stick: string | null): string | null {
  return (
    [unsaved ? "unsaved changes" : "", stick ? "a stick being written" : ""].filter(Boolean).join(" and ") ||
    null
  );
}

export function quitMessage(unsaved: boolean, stick: string | null): string {
  const saving = "You have unsaved changes. Save them before you go?";
  if (!stick) {
    return saving;
  }
  if (!unsaved) {
    return `${stick} is still being written. If you quit now, it keeps the crates it had before this write.`;
  }
  return `${saving} ${stick} is still being written, so it keeps the crates it had before this write.`;
}
