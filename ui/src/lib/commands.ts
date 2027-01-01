import type { Pane, Tab } from "./store.svelte";

export type Action =
  | "help"
  | "setup"
  | "next"
  | "edit"
  | "crate"
  | "rename"
  | "mix"
  | "move"
  | "merge"
  | "new"
  | "dissolve"
  | "resort"
  | "delete"
  | "remove"
  | "undo"
  | "save"
  | "update"
  | "retry"
  | "stop"
  | "write"
  | "check"
  | "eject"
  | "quit";

export type FKey = { key: number; label: string; action: Action; enabled: boolean };

export type Context = {
  tab: Tab;
  pane: Pane;
  dirty: boolean;
  hasPlaylist: boolean;
  hasTrack: boolean;
  hasCrate: boolean;
  playable: boolean;
  unsorted: boolean;
  desktop: boolean;
  updating: boolean;
  built: boolean;
  welcome: boolean;
  exploring: boolean;
  mixing: boolean;
  hasMix: boolean;
  stick: boolean;
  stickReady: boolean;
  writing: boolean;
  undoable: boolean;
  failed: boolean;
};

type Slot = { label: string; action: Action; enabled?: (context: Context) => boolean };

const HELP: Slot = { label: "Help", action: "help" };
const SETUP: Slot = { label: "Setup", action: "setup" };
const NEXT: Slot = { label: "What next", action: "next", enabled: (context) => context.playable };
const SAVE: Slot = { label: "Save", action: "save", enabled: (context) => context.dirty };
const QUIT: Slot = { label: "Quit", action: "quit", enabled: (context) => context.desktop };
const UNDO: Slot = { label: "Undo", action: "undo", enabled: (context) => context.undoable };
const RUN_MIX: Slot = {
  label: "Mix",
  action: "mix",
  enabled: (context) => context.hasPlaylist && !context.mixing,
};
const RESORT: Slot = {
  label: "Re-sort",
  action: "resort",
  enabled: (context) => context.built && !context.dirty && !context.updating && !context.writing,
};
const EDIT: Slot = {
  label: "Edit",
  action: "edit",
  enabled: (context) => context.hasPlaylist && !context.unsorted,
};
const CRATE: Slot = { label: "Crate", action: "crate", enabled: (context) => context.hasCrate };

const CRATES: Record<Pane, (Slot | null)[]> = {
  lists: [
    HELP,
    SETUP,
    NEXT,
    EDIT,
    RESORT,
    { label: "Merge", action: "merge", enabled: (context) => context.hasPlaylist },
    { label: "New", action: "new", enabled: (context) => context.hasTrack },
    { label: "Dissolve", action: "dissolve", enabled: (context) => context.hasPlaylist && !context.unsorted },
    SAVE,
    QUIT,
  ],
  tracks: [
    HELP,
    SETUP,
    NEXT,
    EDIT,
    RESORT,
    { label: "Move", action: "move", enabled: (context) => context.hasTrack },
    { label: "New", action: "new", enabled: (context) => context.hasTrack },
    null,
    SAVE,
    QUIT,
  ],
};

const RUNS: Record<Pane, (Slot | null)[]> = {
  lists: [
    HELP,
    SETUP,
    NEXT,
    { label: "Rename", action: "rename", enabled: (context) => context.hasPlaylist },
    RUN_MIX,
    null,
    UNDO,
    { label: "Delete", action: "delete", enabled: (context) => context.hasPlaylist },
    SAVE,
    QUIT,
  ],
  tracks: [
    HELP,
    SETUP,
    NEXT,
    { label: "Rename", action: "rename", enabled: (context) => context.hasPlaylist },
    RUN_MIX,
    null,
    UNDO,
    { label: "Remove", action: "remove", enabled: (context) => context.hasTrack },
    SAVE,
    QUIT,
  ],
};

const READ_ONLY: (Slot | null)[] = [HELP, SETUP, NEXT, CRATE, null, null, null, null, SAVE, QUIT];
const MIXES: (Slot | null)[] = [
  HELP,
  SETUP,
  null,
  null,
  { label: "Mix", action: "mix" },
  { label: "Stop", action: "stop", enabled: (context) => context.mixing },
  null,
  { label: "Delete", action: "delete", enabled: (context) => context.hasMix },
  SAVE,
  QUIT,
];

const LIBRARY: (Slot | null)[] = [
  HELP,
  SETUP,
  null,
  null,
  { label: "Update", action: "update", enabled: (context) => !context.updating && !context.writing },
  {
    label: "Retry",
    action: "retry",
    enabled: (context) => context.failed && !context.updating && !context.writing,
  },
  null,
  { label: "Stop", action: "stop", enabled: (context) => context.updating },
  SAVE,
  QUIT,
];

const USB: (Slot | null)[] = [
  HELP,
  SETUP,
  null,
  null,
  { label: "Write", action: "write", enabled: (context) => context.stickReady },
  { label: "Check", action: "check", enabled: (context) => context.stickReady },
  { label: "Eject", action: "eject", enabled: (context) => context.stick && !context.writing },
  { label: "Stop", action: "stop", enabled: (context) => context.writing },
  SAVE,
  QUIT,
];

const LAYOUTS: Record<Tab, (pane: Pane) => (Slot | null)[]> = {
  crates: (pane) => CRATES[pane],
  tracks: () => READ_ONLY,
  tempo: () => READ_ONLY,
  roles: () => READ_ONLY,
  runs: (pane) => RUNS[pane],
  mixes: () => MIXES,
  library: () => LIBRARY,
  usb: () => USB,
};

const WELCOME: (Slot | null)[] = [HELP, SETUP, null, null, null, null, null, null, null, QUIT];
const EXPLORING: (Slot | null)[] = [HELP, SETUP, null, null, null, null, null, null, SAVE, QUIT];

function layout(context: Context): (Slot | null)[] {
  if (context.welcome) {
    return WELCOME;
  }
  if (context.exploring) {
    return EXPLORING;
  }
  return LAYOUTS[context.tab](context.pane);
}

export function fkeys(context: Context): (FKey | null)[] {
  return layout(context).map((slot, index) =>
    slot
      ? { key: index + 1, label: slot.label, action: slot.action, enabled: slot.enabled?.(context) ?? true }
      : null,
  );
}
