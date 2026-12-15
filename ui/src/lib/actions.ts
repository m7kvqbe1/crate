import { api, ApiError } from "./api";
import type { Action } from "./commands";
import { UNSORTED } from "./crates";
import { player, quitApp } from "./session.svelte";
import { store } from "./store.svelte";

export type Command = Action | "audition";

function audition(): void {
  const paths = store.paths;
  const start = paths[store.cursor] ?? paths[0];
  if (start) {
    store.pane = "tracks";
    player.playTrack(start, paths);
  }
}

async function mixFromRun(): Promise<void> {
  const run = store.playlist;
  if (!run) {
    return;
  }
  try {
    await api.startMix({ run: run.id, minutes: 600 });
    store.flash(`Making a mix of ${run.name}`);
  } catch (error) {
    store.flash(
      error instanceof ApiError && error.status === 409
        ? "Another mix is still being made. Wait for it to finish first."
        : "Couldn't start the mix. Is crate still running?",
      "error",
    );
  }
  store.setTab("mixes");
}

function crateId(): string | null {
  return store.tab === "crates" ? (store.playlist?.id ?? null) : null;
}

function runId(): string | null {
  return store.tab === "runs" ? (store.playlist?.id ?? null) : null;
}

function openFor(id: string | null, open: (id: string) => void): void {
  if (id) {
    open(id);
  }
}

const COMMANDS: Record<Command, () => void> = {
  help: () => (store.dialog = { kind: "help" }),
  setup: () => (store.dialog = { kind: "setup" }),
  next: () => {
    const path = store.cursorPath;
    if (path) {
      void store.explore([path]);
    }
  },
  edit: () => openFor(crateId(), (id) => (store.dialog = { kind: "edit-crate", id })),
  rename: () => openFor(runId(), (id) => (store.dialog = { kind: "rename-run", id })),
  mix: () => {
    if (store.tab === "runs") {
      void mixFromRun();
      return;
    }
    store.setTab("mixes");
  },
  move: () => {
    if (store.pane === "lists") {
      COMMANDS.merge();
      return;
    }
    if (store.tab === "crates" && store.targets.length) {
      store.dialog = { kind: "move", paths: store.targets };
    }
  },
  merge: () => openFor(crateId(), (source) => (store.dialog = { kind: "merge", source })),
  new: () => {
    if (store.tab === "crates" && store.targets.length) {
      store.dialog = { kind: "new-crate", paths: store.targets };
    }
  },
  dissolve: () =>
    openFor(crateId() === UNSORTED ? null : crateId(), (id) => (store.dialog = { kind: "dissolve", id })),
  delete: () => openFor(runId(), (id) => (store.dialog = { kind: "delete-run", id })),
  remove: () => {
    const id = runId();
    if (id && store.targets.length) {
      void store.removeFromRun(id, store.targets);
    }
  },
  save: () => {
    if (store.dirty) {
      void store.save();
    }
  },
  quit: () => {
    if (store.dirty) {
      store.dialog = { kind: "quit" };
      return;
    }
    quitApp();
  },
  audition,
};

export function run(command: Command): void {
  COMMANDS[command]();
}
