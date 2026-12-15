import type { Action } from "./commands";
import { UNSORTED } from "./crates";
import { mixes, mixPath } from "./mixes.svelte";
import { updater } from "./pipeline.svelte";
import { player, quitApp } from "./session.svelte";
import { sources } from "./sources.svelte";
import { store } from "./store.svelte";

export type Command = Action | "audition" | "reveal";

function audition(): void {
  const paths = store.playable;
  const start = paths.find((path) => path === store.cursorPath) ?? paths[0];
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
  store.setTab("mixes");
  await mixes.start({ run: run.id, minutes: 600 }, `a mix of “${run.name}”`);
}

function update(): void {
  if (updater.running) {
    return;
  }
  if (store.dirty && updater.rebuildsCrates) {
    store.dialog = { kind: "update-unsaved" };
    return;
  }
  void updater.start();
}

function revealTarget(): string | null {
  if (store.tab === "mixes") {
    return mixes.document ? mixPath(mixes.document) : null;
  }
  return store.cursorPath;
}

async function reveal(): Promise<void> {
  const path = revealTarget();
  const note = path ? await sources.reveal(path) : null;
  if (note) {
    store.flash(note.text, note.tone);
  }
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
    if (path && path in store.tracks) {
      void store.explore([path]);
    }
  },
  edit: () => openFor(crateId(), (id) => (store.dialog = { kind: "edit-crate", id })),
  rename: () => openFor(runId(), (id) => (store.dialog = { kind: "rename-run", id })),
  mix: () => {
    const routes: Partial<Record<typeof store.tab, () => void>> = {
      runs: () => void mixFromRun(),
      mixes: () => (store.dialog = { kind: "make-mix" }),
    };
    (routes[store.tab] ?? (() => store.setTab("mixes")))();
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
    if (store.unsaved) {
      void store.saveChanges();
    }
  },
  update,
  stop: () => void updater.stop(),
  quit: () => {
    if (store.unsaved) {
      store.dialog = { kind: "quit" };
      return;
    }
    quitApp();
  },
  audition,
  reveal: () => void reveal(),
};

export function run(command: Command): void {
  COMMANDS[command]();
}
