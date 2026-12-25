import type {
  GridsJob,
  GridsStatus,
  ClipLength,
  DeckState,
  DeletedMix,
  Library,
  LibraryStatus,
  MixDocument,
  MixJob,
  MixOptions,
  MixSummary,
  PickedFolder,
  PipelineStatus,
  Playlist,
  RemoteSetup,
  RemoteState,
  RemoteWaiting,
  ResortPreview,
  ResortState,
  Run,
  Settings,
  SetupStatus,
  StepName,
  Suggestion,
  TokenSaved,
  UsbFormat,
  UsbJob,
  UsbStatus,
} from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly explained: boolean;

  constructor(status: number, message: string, explained = false) {
    super(message);
    this.status = status;
    this.explained = explained;
  }
}

type ErrorBody = { error?: string | null };

function address(path: string): URL {
  return new URL(path, window.location.href);
}

async function parse<T>(response: Response): Promise<T> {
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const reason = (body as ErrorBody | null)?.error;
    const explained = typeof reason === "string";
    throw new ApiError(
      response.status,
      explained ? reason : `${response.status} ${response.statusText}`,
      explained,
    );
  }
  return body as T;
}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(address(path)).catch(() => {
    throw new ApiError(0, "The crate server isn't answering");
  });
  return parse<T>(response);
}

type Sending = { keepalive?: boolean };

const KEEPALIVE_BYTES = 60_000;

async function post<T>(path: string, payload: unknown, { keepalive = false }: Sending = {}): Promise<T> {
  const body = JSON.stringify(payload);
  const response = await fetch(address(path), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body,
    keepalive: keepalive && new Blob([body]).size <= KEEPALIVE_BYTES,
  }).catch(() => {
    throw new ApiError(0, "The crate server isn't answering");
  });
  return parse<T>(response);
}

export function snippetUrl(path: string, clip: ClipLength): string {
  return `/snippet?path=${encodeURIComponent(path)}&length=${clip}`;
}

export function mixFileUrl(id: string, name: string): string {
  return `/mixes/${encodeURIComponent(id)}/${name}`;
}

export const api = {
  library: () => get<Library>("/api/library"),
  remote: () => get<RemoteSetup>("/api/remote"),
  switchRemote: (on: boolean) => post<RemoteSetup>("/api/remote", { on }),
  forgetPhones: () => post<RemoteSetup>("/api/remote/forget", {}),
  remoteCommands: () => get<RemoteWaiting>("/api/remote/commands"),
  reportRemote: (state: RemoteState) => post<{ sent: boolean }>("/api/remote/state", state),
  settings: () => get<Settings>("/api/settings"),
  saveSettings: (changes: Partial<Settings>) => post<Settings>("/api/settings", changes),
  deck: () => get<DeckState | null>("/api/deck"),
  saveDeck: (deck: DeckState | null) => post<DeckState | null>("/api/deck", deck),
  leaveDeck: (deck: DeckState | null) => post<DeckState | null>("/api/deck", deck, { keepalive: true }),
  saveCrates: (vibes: Playlist[]) => post<{ saved: number }>("/api/save", { vibes }),
  resort: () => get<ResortState>("/api/resort"),
  previewResort: () => post<ResortPreview>("/api/resort", {}),
  applyResort: ({ token, vibes, merge_coherence }: ResortPreview) =>
    post<{ saved: number }>("/api/resort/apply", { token, vibes, merge_coherence }),
  undoResort: () => post<{ saved: number }>("/api/resort/undo", {}),
  saveRuns: (runs: Run[], deleted: string[]) =>
    post<{ saved: number; runs: Run[] }>("/api/runs", { runs, deleted }),
  next: (path: string, run: string[]) =>
    get<{ path: string; suggestions: Suggestion[] }>(
      `/api/next?${new URLSearchParams([["path", path], ...run.map((each) => ["run", each])])}`,
    ),
  mixes: () => get<MixSummary[]>("/api/mixes"),
  mix: (id: string) => get<MixDocument>(`/api/mixes/${encodeURIComponent(id)}`),
  mixJob: () => get<MixJob>("/api/mixes/job"),
  startMix: (options: Partial<MixOptions>) => post<MixJob>("/api/mixes", options),
  stopMix: () => post<MixJob>("/api/mixes/stop", {}),
  prepareMixes: (family: string) => post<MixJob>("/api/mixes/prepare", { family }),
  deleteMix: (id: string) => post<DeletedMix>("/api/mixes/delete", { id }),
  status: () => get<LibraryStatus>("/api/status"),
  pipeline: () => get<PipelineStatus>("/api/pipeline"),
  startPipeline: (steps: StepName[], retry = false) =>
    post<PipelineStatus>("/api/pipeline", retry ? { steps, retry } : { steps }),
  stopPipeline: () => post<PipelineStatus>("/api/pipeline/stop", {}),
  grids: () => get<GridsStatus>("/api/grids"),
  startGrids: () => post<GridsJob>("/api/grids", {}),
  stopGrids: () => post<GridsJob>("/api/grids/stop", {}),
  setup: () => get<SetupStatus>("/api/setup"),
  saveRoots: (roots: string[]) => post<SetupStatus>("/api/setup/roots", { roots }),
  saveToken: (token: string) => post<TokenSaved>("/api/setup/discogs", { token }),
  downloadModels: () => post<SetupStatus>("/api/setup/models", {}),
  pickFolder: () => post<PickedFolder>("/api/pick-folder", {}),
  reveal: (path: string) => post<{ revealed: string }>("/api/reveal", { path }),
  usb: () => get<UsbStatus>("/api/usb"),
  version: () => get<{ version: string }>("/api/version"),
  startUsb: (target: string, format: UsbFormat, check: boolean, prune: number, stick: string | null) =>
    post<UsbJob>("/api/usb", { target, format, check, prune, stick }),
  stopUsb: () => post<UsbJob>("/api/usb/stop", {}),
  eject: (target: string) => post<{ ejected: string }>("/api/usb/eject", { target }),
};
