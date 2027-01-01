import { SvelteSet } from "svelte/reactivity";
import { api, ApiError } from "./api";
import { ALL, artists, found, haystacks, words } from "./browse";
import {
  cratesByTrack,
  createCrate,
  dissolveCrate,
  editCrate,
  matchesFilter,
  mergeCrate,
  moveTracks,
  neighbour,
  UNSORTED,
  type CrateFields,
} from "./crates";
import { clipLabel, crateName, DEFAULT_CRATES } from "./format";
import { describeOrder, ordered, type Order } from "./order";
import { shifted } from "./runs";
import { changedPrefs, forgetLegacyPrefs, hasPrefs, legacyPrefs, prefs, validPrefs } from "./prefs.svelte";
import type {
  ClipLength,
  CrateCount,
  Library,
  Playlist,
  Prefs,
  Run,
  Settings,
  Suggestion,
  Track,
} from "./types";

export type Tab = "crates" | "tracks" | "tempo" | "roles" | "runs" | "mixes" | "library" | "usb";
export type ListTab = Exclude<Tab, "mixes" | "library" | "usb">;
export type OrderTab = Exclude<ListTab, "runs">;
export type ListRef = { tab: OrderTab; id: string };
export type Pane = "lists" | "tracks";
export type Tone = "ok" | "error";
export type Note = { text: string; tone: Tone; full?: string; restart?: boolean };

export const TABS: { id: Tab; label: string; hotkey: number; about?: string }[] = [
  { id: "crates", label: "Crates", hotkey: 0 },
  { id: "tracks", label: "Tracks", hotkey: 2, about: "Every track in your library, by artist" },
  { id: "tempo", label: "Tempo", hotkey: 0 },
  { id: "roles", label: "Roles", hotkey: 0 },
  { id: "runs", label: "Runs", hotkey: 1, about: "Chains of tracks you build with What goes next" },
  { id: "mixes", label: "Mixes", hotkey: 0, about: "DJ mixes made here or with crate mix" },
  { id: "library", label: "Library", hotkey: 0 },
  {
    id: "usb",
    label: "USB",
    hotkey: 1,
    about: "Write your crates to a USB stick",
  },
];

export function shortcut({ label, hotkey }: (typeof TABS)[number]): string {
  return `Alt+${label.charAt(hotkey).toUpperCase()}`;
}

const OTHER_TABS: readonly Tab[] = ["mixes", "library", "usb"];
const VOLUME_SETTLE_MS = 400;

function isListTab(tab: Tab): tab is ListTab {
  return !OTHER_TABS.includes(tab);
}

function isOrderTab(tab: Tab): tab is OrderTab {
  return isListTab(tab) && tab !== "runs";
}

export const HINTS: Partial<Record<ListTab, string>> = {
  tracks: "[/] searches every track. [G] opens a track's crate.",
  tempo: "Rebuilt from BPM, energy and key each time an update runs Cluster.",
  roles: "Rebuilt per dance family each time an update runs Cluster.",
};

export type Dialog =
  | { kind: "setup" }
  | { kind: "help" }
  | { kind: "phone" }
  | { kind: "move"; paths: string[] }
  | { kind: "merge"; source: string }
  | { kind: "new-crate"; paths: string[] }
  | { kind: "edit-crate"; id: string }
  | { kind: "dissolve"; id: string }
  | { kind: "resort" }
  | { kind: "save-run" }
  | { kind: "close-next" }
  | { kind: "rename-run"; id: string }
  | { kind: "delete-run"; id: string }
  | { kind: "empty-run"; id: string; paths: string[] }
  | { kind: "add-to-run"; paths: string[] }
  | { kind: "new-run"; paths: string[] }
  | { kind: "mix-run"; name: string; tracks: string[] }
  | { kind: "make-mix"; run?: Pick<Playlist, "id" | "name"> }
  | { kind: "delete-mix"; id: string }
  | { kind: "update-unsaved"; retry: boolean }
  | { kind: "write-usb"; target: string; stick: string; name: string; dropping: number }
  | { kind: "quit"; unprompted: boolean };

type RunChange = { run: Playlist; index: number };

export type Extending = { id: string; from: number; after: string[] };

export type Next = {
  trail: string[];
  suggestions: Suggestion[] | null;
  cursor: number;
  error: string | null;
  extending: Extending | null;
};

function describeRun(run: Run): Playlist {
  return {
    ...run,
    folder: "Runs",
    description: `${run.tracks.length} ${run.tracks.length === 1 ? "track" : "tracks"}, in the order you built them`,
  };
}

export function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

export function failure(error: unknown, fallback: string): string {
  return error instanceof ApiError && error.status
    ? `${fallback}: ${error.message}`
    : `${fallback}. Is Crate still running?`;
}

export class Store {
  library = $state.raw<Library | null>(null);
  loadError = $state<string | null>(null);
  crates = $state.raw<Playlist[]>([]);
  runs = $state.raw<Playlist[]>([]);
  tab = $state<Tab>("crates");
  current = $state<Record<ListTab, string | null>>({
    crates: null,
    tracks: null,
    tempo: null,
    roles: null,
    runs: null,
  });
  cursor = $state(0);
  orders = $state<Record<OrderTab, Order>>({ crates: null, tracks: null, tempo: null, roles: null });
  pane = $state<Pane>("tracks");
  filter = $state("");
  search = $state("");
  dirty = $state(false);
  runsUnsaved = $state(false);
  saving = $state(false);
  message = $state<Note | null>(null);
  pinned = $state<(Note & { until: Tab }) | null>(null);
  dialog = $state<Dialog | null>(null);
  next = $state<Next | null>(null);
  settings = $state<Settings>({ clip: 30 });
  readonly marked = new SvelteSet<string>();
  #deletedRuns: readonly string[] = [];
  #runsRequest = 0;
  #runsSaving: Promise<void> = Promise.resolve();
  #runChanges = $state.raw<readonly RunChange[]>([]);
  #messageTimer: ReturnType<typeof setTimeout> | undefined;
  #prefsLoaded = $state(false);
  #savingPrefs = false;
  #unsavedPrefs: Partial<Prefs> = {};
  #failedPrefs: Partial<Prefs> = {};
  #prefsTimer: ReturnType<typeof setTimeout> | undefined;
  #tracksPath: string | null = null;
  #ordered = $derived(ordered(this.playlist?.tracks ?? [], this.order, this.tracks));
  #artists = $derived(artists(this.tracks));
  #haystacks = $derived(haystacks(this.tracks));
  #found = $derived(found(this.#artists, this.#haystacks, this.search));
  #crateOf = $derived(cratesByTrack(this.crates));

  get prefsLoaded(): boolean {
    return this.#prefsLoaded;
  }

  get tracks(): Record<string, Track> {
    return this.library?.tracks ?? {};
  }

  get families(): string[] {
    return this.library?.families ?? [];
  }

  get defaultFamily(): string | null {
    return this.library?.default_family ?? null;
  }

  get listTab(): ListTab | null {
    return isListTab(this.tab) ? this.tab : null;
  }

  get orderTab(): OrderTab | null {
    return isOrderTab(this.tab) ? this.tab : null;
  }

  get order(): Order {
    const tab = this.orderTab;
    return tab ? this.orders[tab] : null;
  }

  get exploring(): Next | null {
    return this.listTab ? this.next : null;
  }

  get editable(): boolean {
    return this.tab === "crates";
  }

  get markable(): boolean {
    return this.tab === "crates" || this.tab === "runs";
  }

  get undoable(): boolean {
    return this.#runChanges.length > 0;
  }

  get unsaved(): boolean {
    return this.dirty || this.runsUnsaved;
  }

  playlists(tab: ListTab): Playlist[] {
    const sources: Record<ListTab, () => Playlist[]> = {
      crates: () => this.crates,
      tracks: () => this.#found,
      tempo: () => this.library?.mixes ?? [],
      roles: () => this.library?.roles ?? [],
      runs: () => this.runs,
    };
    return sources[tab]();
  }

  get visible(): Playlist[] {
    const tab = this.listTab;
    if (tab === "tracks") {
      return this.#found;
    }
    return tab ? this.playlists(tab).filter((playlist) => matchesFilter(playlist, this.filter)) : [];
  }

  get query(): string {
    return this.tab === "tracks" ? this.search : this.filter;
  }

  setQuery(text: string): void {
    if (this.tab !== "tracks") {
      this.filter = text;
      return;
    }
    const path = this.cursorPath;
    this.search = text;
    if (words(text).length) {
      this.open(ALL);
    }
    this.cursor = this.#placeOf(path);
  }

  get playlist(): Playlist | null {
    const tab = this.listTab;
    if (!tab) {
      return null;
    }
    const all = this.playlists(tab);
    return all.find((playlist) => playlist.id === this.current[tab]) ?? this.visible[0] ?? all[0] ?? null;
  }

  get paths(): string[] {
    return this.#ordered;
  }

  get playable(): string[] {
    return this.paths.filter((path) => path in this.tracks);
  }

  get listRef(): ListRef | null {
    const tab = this.orderTab;
    const playlist = this.playlist;
    return tab && playlist ? { tab, id: playlist.id } : null;
  }

  list(ref: ListRef): Playlist | undefined {
    return this.#unfiltered(ref.tab).find((each) => each.id === ref.id);
  }

  total(tab: ListTab): number {
    return this.#unfiltered(tab).length;
  }

  #unfiltered(tab: ListTab): Playlist[] {
    return tab === "tracks" ? this.#artists : this.playlists(tab);
  }

  queue(from: ListRef): string[] | null {
    const playlist = this.list(from);
    return playlist
      ? ordered(playlist.tracks, this.orders[from.tab], this.tracks).filter((path) => path in this.tracks)
      : null;
  }

  get cursorPath(): string | null {
    return this.paths[this.cursor] ?? null;
  }

  crateOf(path: string): Playlist | undefined {
    return this.#crateOf.get(path);
  }

  get targets(): string[] {
    const marked = this.paths.filter((path) => this.marked.has(path));
    if (marked.length) {
      return marked;
    }
    return this.cursorPath ? [this.cursorPath] : [];
  }

  async loadRuns(): Promise<void> {
    try {
      const library = await api.library();
      if (!this.runsUnsaved) {
        this.runs = (library.runs ?? []).map(describeRun);
      }
    } catch {
      return;
    }
  }

  async load(): Promise<void> {
    try {
      const [library] = await Promise.all([api.library(), this.#loadSettings()]);
      this.library = library;
      this.crates = library.vibes;
      if (!this.runsUnsaved) {
        this.runs = (library.runs ?? []).map(describeRun);
      }
      this.loadError = null;
    } catch (error) {
      this.loadError =
        error instanceof ApiError && error.status
          ? `Crate couldn't read your library: ${error.message}`
          : "Crate isn't answering. Is it still running?";
    }
  }

  flash(
    text: string,
    tone: Tone = "ok",
    until: Tab | null = null,
    more: Omit<Note, "text" | "tone"> = {},
  ): void {
    clearTimeout(this.#messageTimer);
    this.message = { text, tone, ...more };
    if (until && until !== this.tab) {
      this.pinned = { text, tone, until };
    }
    this.#messageTimer = setTimeout(() => {
      this.message = null;
    }, 6000);
  }

  setTab(tab: Tab): void {
    if (tab === this.tab) {
      return;
    }
    if (this.tab === "tracks") {
      this.#tracksPath = this.cursorPath;
    }
    this.tab = tab;
    this.filter = "";
    this.cursor = tab === "tracks" ? this.#placeOf(this.#tracksPath) : 0;
    this.marked.clear();
    const pinned = this.pinned;
    if (pinned?.until === tab) {
      this.pinned = null;
      this.flash(pinned.text, pinned.tone);
    }
  }

  open(id: string): void {
    const tab = this.listTab;
    if (!tab || this.current[tab] === id) {
      return;
    }
    this.current[tab] = id;
    this.cursor = 0;
    this.marked.clear();
  }

  showInCrate(path: string, id: string): void {
    this.setTab("crates");
    this.open(id);
    this.pane = "tracks";
    this.moveCursor(this.paths.indexOf(path));
  }

  step(offset: number): void {
    const visible = this.visible;
    const index = visible.findIndex((playlist) => playlist.id === this.playlist?.id);
    const target = visible[Math.max(0, Math.min(visible.length - 1, index + offset))];
    if (target) {
      this.open(target.id);
    }
  }

  setOrder(order: Order): void {
    const tab = this.orderTab;
    if (!tab) {
      return;
    }
    const path = this.cursorPath;
    this.orders[tab] = order;
    this.cursor = this.#placeOf(path);
    this.flash(order ? `Ordered ${describeOrder(order)}` : "Back to the list's own order");
  }

  #placeOf(path: string | null): number {
    return path ? Math.max(0, this.paths.indexOf(path)) : 0;
  }

  moveCursor(index: number): void {
    this.cursor = Math.max(0, Math.min(this.paths.length - 1, index));
  }

  toggleMark(path: string): void {
    if (!this.marked.delete(path)) {
      this.marked.add(path);
    }
  }

  markRange(from: number, to: number): void {
    this.paths.slice(Math.min(from, to), Math.max(from, to) + 1).forEach((path) => this.marked.add(path));
  }

  markAll(): void {
    const all = this.paths.every((path) => this.marked.has(path));
    this.marked.clear();
    if (!all) {
      this.paths.forEach((path) => this.marked.add(path));
    }
  }

  #changeCrates(crates: Playlist[], select: string | null, message: string): void {
    this.crates = crates;
    this.current.crates = select;
    this.marked.clear();
    this.moveCursor(this.cursor);
    this.dirty = true;
    this.flash(message);
  }

  #crateLabel(id: string): string {
    const crate = this.crates.find((each) => each.id === id);
    return crate ? crateName(crate) : "Unsorted";
  }

  moveTo(paths: string[], targetId: string): void {
    const keep = this.playlist?.id ?? null;
    const moved = moveTracks(this.crates, paths, targetId, this.tracks, keep);
    this.#changeCrates(
      moved,
      keep,
      `Moved ${plural(paths.length, "track")} to ${this.#crateLabel(targetId)}`,
    );
  }

  merge(sourceId: string, targetId: string): void {
    const label = this.#crateLabel(sourceId);
    this.#changeCrates(
      mergeCrate(this.crates, sourceId, targetId, this.tracks),
      targetId,
      `Merged ${label} into ${this.#crateLabel(targetId)}`,
    );
  }

  dissolve(id: string): void {
    if (id === UNSORTED) {
      return;
    }
    const label = this.#crateLabel(id);
    const after = dissolveCrate(this.crates, id, this.tracks);
    this.cursor = 0;
    this.#changeCrates(after, neighbour(this.crates, after, id), `Dissolved ${label} into Unsorted`);
  }

  createCrate(paths: string[], fields: CrateFields): void {
    const id = `mine-${Date.now()}`;
    this.cursor = 0;
    this.#changeCrates(
      createCrate(this.crates, paths, id, fields, this.tracks),
      id,
      `Made ${fields.name.trim() || "New crate"}`,
    );
  }

  editCrate(id: string, fields: CrateFields): void {
    const edited = editCrate(this.crates, id, fields);
    if (edited === this.crates) {
      return;
    }
    this.#changeCrates(edited, id, "Crate updated");
  }

  async save(): Promise<void> {
    if (this.saving) {
      return;
    }
    this.saving = true;
    try {
      const result = await api.saveCrates(this.crates);
      this.dirty = false;
      this.flash(`Saved ${plural(result.saved, "crate")}`);
    } catch (error) {
      this.flash(failure(error, "Couldn't save"), "error");
    } finally {
      this.saving = false;
    }
  }

  #persistRuns(runs: Playlist[], deleted: string[], message: string): Promise<void> {
    this.runs = runs;
    this.#deletedRuns = [
      ...this.#deletedRuns,
      ...deleted.filter((id) => !this.#deletedRuns.includes(id)),
    ].filter((id) => !runs.some((run) => run.id === id));
    this.#runsRequest += 1;
    const request = this.#runsRequest;
    this.#runsSaving = this.#runsSaving.then(() => this.#sendRuns(request, message));
    return this.#runsSaving;
  }

  async #sendRuns(request: number, message: string): Promise<void> {
    if (request !== this.#runsRequest) {
      return;
    }
    const runs = this.runs;
    const sending = this.#deletedRuns.filter((id) => !runs.some((run) => run.id === id));
    try {
      const result = await api.saveRuns(
        runs.map(({ id, name, tracks }) => ({ id, name, tracks })),
        sending,
      );
      this.#deletedRuns = this.#deletedRuns.filter((id) => !sending.includes(id));
      if (request === this.#runsRequest) {
        this.runs = result.runs.map(describeRun);
        this.runsUnsaved = false;
        this.flash(message);
      }
    } catch (error) {
      if (request === this.#runsRequest) {
        this.runsUnsaved = true;
        this.flash(failure(error, "Couldn't save your runs"), "error");
      }
    }
  }

  async saveChanges(): Promise<void> {
    await Promise.all([
      this.dirty ? this.save() : undefined,
      this.runsUnsaved ? this.#persistRuns(this.runs, [], "Saved your runs") : undefined,
    ]);
  }

  renameRun(id: string, name: string): Promise<void> {
    const trimmed = name.trim();
    const runs = this.runs.map((run) => (run.id === id && trimmed ? { ...run, name: trimmed } : run));
    return this.#persistRuns(runs, [], "Run renamed");
  }

  deleteRun(id: string): Promise<void> {
    const name = this.runs.find((run) => run.id === id)?.name ?? "run";
    const after = this.runs.filter((run) => run.id !== id);
    this.current.runs = neighbour(this.runs, after, id);
    this.cursor = 0;
    this.#runChanges = this.#runChanges.filter((change) => change.run.id !== id);
    return this.#persistRuns(after, [id], `Deleted ${name}`);
  }

  #changeRun(run: Playlist, tracks: string[], message: string): Promise<void> {
    this.#runChanges = [...this.#runChanges, { run, index: this.runs.indexOf(run) }];
    const after = tracks.length
      ? this.runs.map((each) => (each.id === run.id ? describeRun({ ...run, tracks }) : each))
      : this.runs.filter((each) => each.id !== run.id);
    if (!tracks.length) {
      this.current.runs = neighbour(this.runs, after, run.id);
    }
    this.runs = after;
    this.moveCursor(this.cursor);
    const undoing = this.tab === "runs" ? " · [F7] undoes it" : "";
    return this.#persistRuns(after, tracks.length ? [] : [run.id], `${message}${undoing}`);
  }

  moveInRun(id: string, paths: string[], offset: -1 | 1): Promise<void> {
    const run = this.runs.find((each) => each.id === id);
    const tracks = run ? shifted(run.tracks, paths, offset) : [];
    if (!run || tracks.every((path, index) => path === run.tracks[index])) {
      return Promise.resolve();
    }
    const path = this.cursorPath;
    const direction = offset < 0 ? "up" : "down";
    const saving = this.#changeRun(
      run,
      tracks,
      `Moved ${plural(paths.length, "track")} ${direction} in ${run.name}`,
    );
    this.moveCursor(path ? this.paths.indexOf(path) : this.cursor);
    return saving;
  }

  addToRun(id: string, paths: string[]): Promise<void> {
    const run = this.runs.find((each) => each.id === id);
    if (!run) {
      return Promise.resolve();
    }
    const adding = paths.filter((path) => !run.tracks.includes(path));
    this.marked.clear();
    if (!adding.length) {
      this.flash(`${run.name} already has ${paths.length === 1 ? "this track" : "these tracks"}`, "error");
      return Promise.resolve();
    }
    return this.#changeRun(
      run,
      [...run.tracks, ...adding],
      `Added ${plural(adding.length, "track")} to ${run.name}`,
    );
  }

  removeFromRun(id: string, paths: string[]): Promise<void> {
    const run = this.runs.find((each) => each.id === id);
    if (!run) {
      return Promise.resolve();
    }
    const tracks = run.tracks.filter((path) => !paths.includes(path));
    paths.forEach((path) => this.marked.delete(path));
    return this.#changeRun(
      run,
      tracks,
      tracks.length
        ? `Took ${plural(run.tracks.length - tracks.length, "track")} out of ${run.name}`
        : `Deleted ${run.name}`,
    );
  }

  undoRunChange(): Promise<void> {
    const change = this.#runChanges.at(-1);
    if (!change) {
      return Promise.resolve();
    }
    this.#runChanges = this.#runChanges.slice(0, -1);
    const { run, index } = change;
    const kept = this.runs.find((each) => each.id === run.id);
    const after = kept
      ? this.runs.map((each) => (each === kept ? describeRun({ ...kept, tracks: run.tracks }) : each))
      : [...this.runs.slice(0, index), run, ...this.runs.slice(index)];
    this.current.runs = run.id;
    this.marked.clear();
    this.runs = after;
    this.moveCursor(this.cursor);
    return this.#persistRuns(after, [], `Undid the last change to ${(kept ?? run).name}`);
  }

  nameFrom(path: string | undefined): string {
    return `Run from ${this.tracks[path ?? ""]?.title || "here"}`;
  }

  get trailName(): string {
    return this.nameFrom(this.next?.trail[0]);
  }

  #addRun(name: string, tracks: string[]): Promise<void> {
    const run = describeRun({ id: `run-${Date.now()}`, name: name.trim(), tracks });
    this.setTab("runs");
    this.open(run.id);
    this.pane = "tracks";
    return this.#persistRuns([...this.runs, run], [], `Saved ${run.name}`);
  }

  saveTrailAsRun(name: string): Promise<void> {
    const trail = this.next?.trail ?? [];
    if (trail.length < 2 || !name.trim()) {
      return Promise.resolve();
    }
    this.next = null;
    return this.#addRun(name, [...trail]);
  }

  addTrailToRun(): Promise<void> {
    const next = this.next;
    const extending = next?.extending;
    if (!next || !extending || this.picked < 1) {
      return Promise.resolve();
    }
    const run = this.runs.find((each) => each.id === extending.id);
    if (!run) {
      this.dialog = { kind: "save-run" };
      return Promise.resolve();
    }
    const start = run.tracks.indexOf(next.trail[extending.from - 1] ?? "");
    const at = start < 0 ? run.tracks.length : start + 1;
    const adding = next.trail.slice(extending.from).filter((path) => !run.tracks.includes(path));
    this.next = null;
    this.setTab("runs");
    this.open(run.id);
    this.pane = "tracks";
    this.marked.clear();
    if (!adding.length) {
      this.flash(`${run.name} already has these tracks`, "error");
      return Promise.resolve();
    }
    const saving = this.#changeRun(
      run,
      [...run.tracks.slice(0, at), ...adding, ...run.tracks.slice(at)],
      `Added ${plural(adding.length, "track")} to ${run.name}`,
    );
    this.moveCursor(at);
    return saving;
  }

  saveRun(name: string, tracks: string[]): Promise<void> {
    if (!tracks.length || !name.trim()) {
      return Promise.resolve();
    }
    return this.#addRun(
      name,
      tracks.filter((path, index) => tracks.indexOf(path) === index),
    );
  }

  get picked(): number {
    const next = this.next;
    return next ? next.trail.length - (next.extending?.from ?? 1) : 0;
  }

  startNext(path: string): Promise<void> {
    const run = this.tab === "runs" ? this.playlist : null;
    const at = run ? run.tracks.indexOf(path) : -1;
    if (!run || at < 0) {
      return this.explore([path], null);
    }
    return this.explore(run.tracks.slice(0, at + 1), {
      id: run.id,
      from: at + 1,
      after: run.tracks.slice(at + 1),
    });
  }

  async explore(trail: string[], extending: Extending | null = this.next?.extending ?? null): Promise<void> {
    const path = trail.at(-1);
    if (!path) {
      this.next = null;
      return;
    }
    this.next = { trail, suggestions: null, cursor: 0, error: null, extending };
    try {
      const result = await api.next(path, [...trail, ...(extending?.after ?? [])]);
      if (this.next?.trail.at(-1) === path) {
        this.next = { ...this.next, suggestions: result.suggestions };
      }
    } catch (error) {
      if (this.next?.trail.at(-1) === path) {
        this.next = { ...this.next, suggestions: [], error: failure(error, "Couldn't find what goes next") };
      }
    }
  }

  closeNext(): void {
    if (this.picked > 0) {
      this.dialog = { kind: "close-next" };
      return;
    }
    this.next = null;
  }

  follow(path: string): Promise<void> {
    return this.explore([...(this.next?.trail ?? []), path]);
  }

  back(): Promise<void> {
    return this.explore((this.next?.trail ?? []).slice(0, -1));
  }

  async saveClip(clip: ClipLength): Promise<void> {
    if (clip === this.settings.clip) {
      return;
    }
    try {
      this.settings = await api.saveSettings({ clip });
      this.flash(
        clip === "full"
          ? "Tracks play in full from the next one"
          : `Clips play for ${clipLabel(clip)} from the next track`,
      );
    } catch (error) {
      this.flash(failure(error, "Couldn't save the clip length"), "error");
    }
  }

  async saveCrates(crates: CrateCount): Promise<void> {
    if (crates === (this.settings.crates ?? DEFAULT_CRATES)) {
      return;
    }
    try {
      this.settings = await api.saveSettings({ crates });
      this.flash(`A sort from scratch makes about ${crates} crates`);
    } catch (error) {
      this.flash(failure(error, "Couldn't save the number of crates"), "error");
    }
  }

  savePrefs(changes: Partial<Prefs>): void {
    const changed = changedPrefs(changes);
    if (!Object.keys(changed).length) {
      return;
    }
    Object.assign(prefs, changed);
    this.#unsavedPrefs = { ...this.#unsavedPrefs, ...changed };
    clearTimeout(this.#prefsTimer);
    if ("volume" in changed) {
      this.#prefsTimer = setTimeout(() => void this.#sendPrefs(), VOLUME_SETTLE_MS);
      return;
    }
    void this.#sendPrefs();
  }

  async #loadSettings(): Promise<void> {
    const settings = await api.settings();
    this.settings = settings;
    this.#adoptPrefs(settings);
  }

  #adoptPrefs(settings: Settings): void {
    if (this.#prefsLoaded) {
      return;
    }
    const legacy = hasPrefs(settings) ? null : legacyPrefs();
    Object.assign(prefs, validPrefs({ ...settings, ...legacy, ...this.#unsavedPrefs }));
    this.#prefsLoaded = true;
    if (legacy) {
      this.#unsavedPrefs = { ...prefs };
    }
    void this.#sendPrefs();
  }

  async #sendPrefs(): Promise<void> {
    const unsaved = this.#unsavedPrefs;
    if (!this.#prefsLoaded || this.#savingPrefs || !Object.keys(unsaved).length) {
      return;
    }
    const changes = { ...this.#failedPrefs, ...unsaved };
    this.#unsavedPrefs = {};
    this.#savingPrefs = true;
    try {
      await api.saveSettings(changes);
      this.#failedPrefs = {};
      forgetLegacyPrefs();
    } catch (error) {
      this.#failedPrefs = changes;
      this.flash(failure(error, "Couldn't save your settings"), "error");
    } finally {
      this.#savingPrefs = false;
      void this.#sendPrefs();
    }
  }
}

export const store = new Store();
