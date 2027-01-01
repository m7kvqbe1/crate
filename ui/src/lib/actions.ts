import type { Action } from "./commands";
import { UNSORTED } from "./crates";
import { firstSteps } from "./firstSteps.svelte";
import { mixes, mixPath } from "./mixes.svelte";
import type { Order } from "./order";
import { updater } from "./pipeline.svelte";
import { prefs } from "./prefs.svelte";
import { quitReason, type Losing } from "./quitting";
import { player, quitApp, shown, zoomApp, type QuitRequest } from "./session.svelte";
import { sources } from "./sources.svelte";
import { store, type Next } from "./store.svelte";
import { usb } from "./usb.svelte";
import type { MixDocument, Zoom } from "./types";
import { percent, stepZoom, type ZoomStep } from "./zoom";

export type Command = Action | "audition" | "reveal" | "auto" | "shuffle" | "add" | "save-run";

export function playListed(path: string): void {
  player.playTrack(path, store.playable, store.listRef);
  if (store.listRef?.tab === "crates") {
    firstSteps.mark("play");
  }
}

function audition(): void {
  const first = store.playable[0];
  if (first) {
    store.pane = "tracks";
    store.moveCursor(store.paths.indexOf(first));
    playListed(first);
  }
}

function startSuggestions(next: Next): void {
  const queue = (next.suggestions ?? []).map((item) => item.path);
  const first = queue[0];
  if (first) {
    next.cursor = 0;
    player.playTrack(first, queue);
  }
}

function startList(): void {
  const next = store.exploring;
  if (next) {
    startSuggestions(next);
    return;
  }
  audition();
}

function cuedMix(): MixDocument | null {
  const shown = store.tab === "mixes" ? mixes.document : null;
  return shown?.file && player.mix?.id !== shown.id ? shown : null;
}

export function losing(): Losing {
  return {
    unsaved: store.unsaved,
    stick: usb.writing,
    mixing: mixes.busy && mixes.job.kind === "mix",
    updating: updater.running,
  };
}

export function keysDriveDeck(): boolean {
  return !player.playing || !cuedMix();
}

export function deckCanPlay(): boolean {
  if (player.playing || cuedMix()) {
    return true;
  }
  const next = store.exploring;
  return next ? Boolean(next.suggestions?.length) : store.playable.length > 0;
}

export function playOrPause(): void {
  const mix = cuedMix();
  if (mix) {
    player.playMix(mix);
    return;
  }
  if (player.playing) {
    player.toggle();
    return;
  }
  startList();
}

export function skip(offset: number): void {
  const mix = cuedMix();
  if (mix) {
    player.playMix(mix);
  }
  if (player.playing) {
    player.step(offset);
    return;
  }
  startList();
}

function alreadyQueued(queue: string[]): string[] {
  const playing = player.playing;
  const kept = new Set(playing?.kind === "track" ? playing.queue : []);
  return queue.filter((path) => kept.has(path));
}

export function reorder(order: Order): void {
  store.setOrder(order);
  const from = player.from;
  const queue = from && from.tab === store.orderTab ? store.queue(from) : null;
  if (queue) {
    player.requeue(from?.tab === "tracks" ? alreadyQueued(queue) : queue);
  }
}

function mixFromRun(): void {
  const run = store.playlist;
  if (run && !mixes.busy) {
    store.dialog = { kind: "make-mix", run: { id: run.id, name: run.name } };
  }
}

export function takeOut(id: string, paths: string[]): void {
  const run = store.runs.find((each) => each.id === id);
  if (run?.tracks.every((path) => paths.includes(path))) {
    store.dialog = { kind: "empty-run", id, paths };
    return;
  }
  void store.removeFromRun(id, paths);
}

export async function startUpdate(retry = false): Promise<void> {
  if (await updater.start(retry)) {
    usb.outdate();
  }
}

function update(retry = false): void {
  if (updater.running || usb.running) {
    return;
  }
  if (store.dirty && updater.rebuildsCrates) {
    store.dialog = { kind: "update-unsaved", retry };
    return;
  }
  void startUpdate(retry);
}

export function quit({ unprompted = false }: QuitRequest = {}): void {
  if (quitReason(losing())) {
    store.dialog = { kind: "quit", unprompted };
    return;
  }
  quitApp();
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

function sortedCrateId(): string | null {
  const id = crateId();
  return id === UNSORTED ? null : id;
}

function runId(): string | null {
  return store.tab === "runs" ? (store.playlist?.id ?? null) : null;
}

function mixId(): string | null {
  return store.tab === "mixes" ? (mixes.opened?.id ?? null) : null;
}

export async function deleteMix(id: string): Promise<void> {
  await mixes.remove(id);
  if (player.mix?.id === id && !mixes.list.some((mix) => mix.id === id)) {
    player.stop();
  }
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
  edit: () => openFor(sortedCrateId(), (id) => (store.dialog = { kind: "edit-crate", id })),
  crate: () => {
    const path = store.tab === "crates" ? null : store.cursorPath;
    const crate = path ? store.crateOf(path) : undefined;
    if (path && crate) {
      store.showInCrate(path, crate.id);
    }
  },
  rename: () => openFor(runId(), (id) => (store.dialog = { kind: "rename-run", id })),
  mix: () => {
    const routes: Partial<Record<typeof store.tab, () => void>> = {
      runs: mixFromRun,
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
  dissolve: () => openFor(sortedCrateId(), (id) => (store.dialog = { kind: "dissolve", id })),
  resort: () => (store.dialog = { kind: "resort" }),
  delete: () => {
    openFor(runId(), (id) => (store.dialog = { kind: "delete-run", id }));
    openFor(mixId(), (id) => (store.dialog = { kind: "delete-mix", id }));
  },
  remove: () => {
    const id = runId();
    if (id && store.targets.length) {
      takeOut(id, store.targets);
    }
  },
  add: () => {
    if (store.listTab && store.targets.length) {
      store.dialog = { kind: "add-to-run", paths: store.targets };
    }
  },
  "save-run": () => {
    const mix = store.tab === "mixes" ? mixes.document : null;
    if (mix?.tracks.length) {
      store.dialog = { kind: "mix-run", name: mix.name, tracks: mix.tracks.map((track) => track.path) };
    }
  },
  undo: () => {
    if (store.tab === "runs") {
      void store.undoRunChange();
    }
  },
  save: () => {
    if (store.unsaved) {
      void store.saveChanges();
    }
  },
  update: () => update(),
  retry: () => {
    if (updater.facts?.analysis_errors) {
      update(true);
    }
  },
  stop: () => {
    const stops: Partial<Record<typeof store.tab, () => Promise<void>>> = {
      usb: () => usb.stop(),
      mixes: () => mixes.stop(),
    };
    void (stops[store.tab] ?? (() => updater.stop()))();
  },
  write: () => {
    const volume = usb.volume;
    if (usb.ready && volume) {
      store.dialog = {
        kind: "write-usb",
        target: volume.path,
        stick: volume.id,
        name: volume.name,
        dropping: usb.dropping,
      };
    }
  },
  check: () => void usb.start(true),
  eject: () => void usb.eject(),
  quit: () => quit(),
  audition,
  reveal: () => void reveal(),
  auto: () => {
    store.savePrefs({ auto: !prefs.auto });
    store.flash(prefs.auto ? "Auto-advance on" : "Auto-advance off");
  },
  shuffle: () => {
    store.savePrefs({ shuffle: !prefs.shuffle });
    store.flash(prefs.shuffle ? "Shuffle on" : "Shuffle off");
  },
};

export function run(command: Command): void {
  COMMANDS[command]();
}

const zooming = { queue: Promise.resolve() };

function inTurn(next: () => Promise<void>): Promise<void> {
  zooming.queue = zooming.queue.then(next);
  return zooming.queue;
}

async function zoomTo(level: Zoom): Promise<Zoom | null> {
  try {
    return await zoomApp(level);
  } catch (error) {
    store.flash(`Couldn't zoom: ${error instanceof Error ? error.message : String(error)}`, "error");
    return null;
  }
}

async function zoomStep(step: ZoomStep): Promise<void> {
  const asked = stepZoom(shown.zoom ?? 1, step);
  const applied = asked === null ? null : await zoomTo(asked);
  if (applied === null) {
    return;
  }
  if (applied !== asked) {
    store.flash(`This screen has room for up to ${percent(applied)}`, "error");
    return;
  }
  store.savePrefs({ zoom: applied });
  store.flash(applied === 1 ? "Zoom 100%" : `Zoom ${percent(applied)} · [⌘0] goes back to 100%`);
}

export function applyZoom(level: Zoom): Promise<void> {
  return inTurn(async () => {
    await zoomTo(level);
  });
}

export function zoom(step: ZoomStep): Promise<void> {
  return inTurn(() => zoomStep(step));
}
