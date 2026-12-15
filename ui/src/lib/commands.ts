import type { Pane, Tab } from "./store.svelte";

export type Action =
  | "help"
  | "setup"
  | "next"
  | "edit"
  | "rename"
  | "mix"
  | "move"
  | "merge"
  | "new"
  | "dissolve"
  | "delete"
  | "remove"
  | "save"
  | "update"
  | "stop"
  | "quit";

export type FKey = { key: number; label: string; action: Action; enabled: boolean };

export type Context = {
  tab: Tab;
  pane: Pane;
  dirty: boolean;
  hasPlaylist: boolean;
  hasTrack: boolean;
  unsorted: boolean;
  desktop: boolean;
  updating: boolean;
  welcome: boolean;
};

type Slot = { label: string; action: Action; enabled?: (context: Context) => boolean };

const HELP: Slot = { label: "Help", action: "help" };
const SETUP: Slot = { label: "Setup", action: "setup" };
const NEXT: Slot = { label: "Next", action: "next", enabled: (context) => context.hasTrack };
const QUIT: Slot = { label: "Quit", action: "quit", enabled: (context) => context.desktop };

const CRATES: Record<Pane, (Slot | null)[]> = {
  lists: [
    HELP,
    SETUP,
    NEXT,
    { label: "Edit", action: "edit", enabled: (context) => context.hasPlaylist },
    null,
    { label: "Merge", action: "merge", enabled: (context) => context.hasPlaylist },
    { label: "New", action: "new" },
    { label: "Dissolve", action: "dissolve", enabled: (context) => context.hasPlaylist && !context.unsorted },
    { label: "Save", action: "save", enabled: (context) => context.dirty },
    QUIT,
  ],
  tracks: [
    HELP,
    SETUP,
    NEXT,
    { label: "Edit", action: "edit", enabled: (context) => context.hasPlaylist },
    null,
    { label: "Move", action: "move", enabled: (context) => context.hasTrack },
    { label: "New", action: "new", enabled: (context) => context.hasTrack },
    null,
    { label: "Save", action: "save", enabled: (context) => context.dirty },
    QUIT,
  ],
};

const RUNS: Record<Pane, (Slot | null)[]> = {
  lists: [
    HELP,
    SETUP,
    NEXT,
    { label: "Rename", action: "rename", enabled: (context) => context.hasPlaylist },
    { label: "Mix", action: "mix", enabled: (context) => context.hasPlaylist },
    null,
    null,
    { label: "Delete", action: "delete", enabled: (context) => context.hasPlaylist },
    null,
    QUIT,
  ],
  tracks: [
    HELP,
    SETUP,
    NEXT,
    { label: "Rename", action: "rename", enabled: (context) => context.hasPlaylist },
    { label: "Mix", action: "mix", enabled: (context) => context.hasPlaylist },
    null,
    null,
    { label: "Remove", action: "remove", enabled: (context) => context.hasTrack },
    null,
    QUIT,
  ],
};

const READ_ONLY: (Slot | null)[] = [HELP, SETUP, NEXT, null, null, null, null, null, null, QUIT];
const MIXES: (Slot | null)[] = [
  HELP,
  SETUP,
  null,
  null,
  { label: "Mix", action: "mix" },
  null,
  null,
  null,
  null,
  QUIT,
];

const LIBRARY: (Slot | null)[] = [
  HELP,
  SETUP,
  null,
  null,
  { label: "Update", action: "update", enabled: (context) => !context.updating },
  null,
  null,
  { label: "Stop", action: "stop", enabled: (context) => context.updating },
  null,
  QUIT,
];

const LAYOUTS: Record<Tab, (pane: Pane) => (Slot | null)[]> = {
  crates: (pane) => CRATES[pane],
  tempo: () => READ_ONLY,
  roles: () => READ_ONLY,
  runs: (pane) => RUNS[pane],
  mixes: () => MIXES,
  library: () => LIBRARY,
};

const WELCOME: (Slot | null)[] = [HELP, SETUP, null, null, null, null, null, null, null, QUIT];

export function fkeys(context: Context): (FKey | null)[] {
  const layout = context.welcome ? WELCOME : LAYOUTS[context.tab](context.pane);
  return layout.map((slot, index) =>
    slot
      ? { key: index + 1, label: slot.label, action: slot.action, enabled: slot.enabled?.(context) ?? true }
      : null,
  );
}
