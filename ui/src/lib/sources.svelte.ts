import { api, ApiError } from "./api";
import { firstSteps } from "./firstSteps.svelte";
import { groupBy, sentence } from "./format";
import { store, type Tone } from "./store.svelte";
import type { ModelFile, MusicFolder, SetupStatus } from "./types";

const POLL_MS = 1000;

export type Note = { text: string; tone: Tone };

export function problemText(error: unknown): string {
  if (error instanceof ApiError && error.status) {
    return sentence(error.message);
  }
  return "Crate isn't answering. Is it still running?";
}

export function shortPath(path: string, width: number): string {
  return path.length > width ? `…${path.slice(path.length - width + 1)}` : path;
}

function modelOf(file: ModelFile): string {
  return file.name.replace(/\.[^.]+$/, "");
}

export function modelLine(status: SetupStatus["models"]): string {
  const job = status.job;
  if (job.state === "running") {
    return `Downloading ${Math.min(job.done + 1, job.total)} of ${job.total}${job.current ? `: ${job.current}` : ""}`;
  }
  if (job.state === "failed") {
    return `The download failed: ${job.error ?? "unknown error"}`;
  }
  if (status.ready) {
    return "Ready";
  }
  const models = groupBy(status.files, modelOf);
  const missing = models.filter(([, files]) => files.some((file) => !file.present)).length;
  return `${missing} of ${models.length} models missing`;
}

export class Sources {
  status = $state.raw<SetupStatus | null>(null);
  welcome = $state(false);
  choosing = $state(false);
  folderNote = $state<Note | null>(null);
  tokenNote = $state<Note | null>(null);
  modelNote = $state<Note | null>(null);
  #poller: ReturnType<typeof setTimeout> | undefined;
  #loaded = false;

  leaveWelcome(): void {
    if (!this.welcome) {
      return;
    }
    this.welcome = false;
    firstSteps.begin();
  }

  get roots(): MusicFolder[] {
    return this.status?.roots ?? [];
  }

  get downloading(): boolean {
    return this.status?.models.job.state === "running";
  }

  async load(): Promise<void> {
    clearTimeout(this.#poller);
    try {
      this.status = await api.setup();
    } catch {
      return;
    }
    if (!this.#loaded) {
      this.#loaded = true;
      this.welcome = this.status.first_run;
    }
    this.#schedule();
  }

  #schedule(): void {
    clearTimeout(this.#poller);
    if (this.downloading) {
      this.#poller = setTimeout(() => void this.load(), POLL_MS);
    }
  }

  async addFolder(): Promise<void> {
    this.folderNote = null;
    this.choosing = true;
    try {
      const picked = await api.pickFolder();
      if ("cancelled" in picked) {
        return;
      }
      const kept = this.roots.map((root) => root.path);
      if (kept.includes(picked.path)) {
        this.folderNote = { text: "That folder is already in the list.", tone: "error" };
        return;
      }
      this.status = await api.saveRoots([...kept, picked.path]);
    } catch (error) {
      this.folderNote = { text: problemText(error), tone: "error" };
    } finally {
      this.choosing = false;
    }
  }

  async removeFolder(path: string): Promise<void> {
    const left = this.roots.map((root) => root.path).filter((each) => each !== path);
    if (!left.length) {
      return;
    }
    this.folderNote = null;
    try {
      this.status = await api.saveRoots(left);
    } catch (error) {
      this.folderNote = { text: problemText(error), tone: "error" };
    }
  }

  async saveToken(token: string): Promise<boolean> {
    this.tokenNote = null;
    try {
      const saved = await api.saveToken(token.trim());
      this.status = saved;
      store.settings = { ...store.settings, discogs: true };
      this.tokenNote = saved.warning
        ? { text: `${sentence(saved.warning)}.`, tone: "error" }
        : { text: "Discogs accepted the token.", tone: "ok" };
      return true;
    } catch (error) {
      this.tokenNote = { text: problemText(error), tone: "error" };
      return false;
    }
  }

  async switchDiscogs(): Promise<void> {
    this.tokenNote = null;
    const on = store.settings.discogs !== true;
    store.settings = { ...store.settings, discogs: on };
    try {
      store.settings = await api.saveSettings({ discogs: on });
    } catch (error) {
      store.settings = { ...store.settings, discogs: !on };
      this.tokenNote = { text: problemText(error), tone: "error" };
    }
  }

  async downloadModels(): Promise<void> {
    this.modelNote = null;
    try {
      this.status = await api.downloadModels();
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        await this.load();
        return;
      }
      this.modelNote = { text: problemText(error), tone: "error" };
      return;
    }
    this.#schedule();
  }

  async reveal(path: string): Promise<Note | null> {
    try {
      await api.reveal(path);
      return null;
    } catch (error) {
      const gone = error instanceof ApiError && error.status === 404;
      return { text: gone ? "That file isn't in your library any more." : problemText(error), tone: "error" };
    }
  }
}

export const sources = new Sources();
