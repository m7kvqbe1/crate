export type Track = {
  artist: string;
  title: string;
  bpm: number;
  tempo: number | null;
  key: string | null;
  energy: number;
  styles: string[];
  style_source: "discogs" | "genre";
  heard: string[];
  family: string | null;
  folder: string;
  duration: number;
};

export type Playlist = {
  id: string;
  name: string;
  folder: string;
  description: string;
  tracks: string[];
  new?: boolean;
  auto_name?: boolean;
  auto_folder?: boolean;
};

export type Library = {
  vibes: Playlist[];
  mixes: Playlist[];
  roles?: Playlist[];
  runs?: Playlist[];
  tracks: Record<string, Track>;
  families?: string[];
  default_family?: string | null;
};

export type Run = {
  id: string;
  name: string;
  tracks: string[];
};

export type Suggestion = {
  path: string;
  score: number;
  sound: number;
  key: string;
  tempo: string;
  energy: string;
};

export type ClipLength = 15 | 30 | 60 | 120 | "full";

export type Zoom = 1 | 1.25 | 1.5 | 1.75 | 2;

export type CrateCount = 20 | 30 | 40 | 50 | 60 | 80;

export type Prefs = {
  auto: boolean;
  textMouse: boolean;
  volume: number;
  muted: boolean;
  zoom: Zoom;
  shuffle: boolean;
};

export type FirstStep = "play" | "tidy" | "decks";

export type Settings = Partial<Prefs> & {
  clip: ClipLength;
  crates?: CrateCount;
  firstSteps?: FirstStep[] | "hidden";
  discogs?: boolean;
  newVersions?: boolean;
  newVersionChecked?: string;
  phone?: boolean;
};

export type DeckState =
  | { kind: "track"; path: string; queue: string[]; clip: ClipLength; at: number }
  | { kind: "mix"; id: string; at: number };

export type JobState = "idle" | "running" | "done" | "failed" | "stopped";

export type JobKind = "mix" | "prepare";

export type MixJob = {
  kind: JobKind;
  state: JobState;
  stage: string;
  share: number;
  mix: string | null;
  error: string | null;
};

export type MixSummary = {
  id: string;
  name: string;
  created: string | null;
  seconds: number | null;
  tracks: number;
  clipped: boolean;
  file: string | null;
};

export type DeletedMix = { deleted: string; mixes: MixSummary[] };

export type Arc = "journey" | "rise" | "peak" | "warm-up" | "closing" | "flat";

export type MixOptions = {
  family: string | null;
  minutes: number;
  arc: Arc;
  start: string | null;
  run: string | null;
  seed: number;
  name: string | null;
  preview: boolean;
  plan_only: boolean;
  stems: boolean;
  loudness: number;
  save_run: boolean;
};

export type MixTrack = {
  index: number;
  path: string;
  artist: string;
  title: string;
  key: string | null;
  played_key: string | null;
  shift: number;
  bpm: number;
  tempo: number;
  stretch: number;
  enters: number;
  start: number;
  leaves: number;
  phase: string;
  energy: number;
  reason: string;
};

export type Check = {
  index: number;
  alignment_ms: number | null;
  drift_ms: number | null;
  double_bass_beats: number | null;
  loudness_dev_lu: number | null;
  peak_dbtp: number | null;
  beat_rms_ms: number | null;
  notes: string[];
  bass_hole_bars?: number;
  heard_bars?: number;
  key_clash?: number | null;
};

export type Transition = {
  index: number;
  kind: string;
  label: string | null;
  origin: number;
  swap: number;
  end: number;
  bars: number | null;
  reasons: string[];
  check: Check | null;
};

export type MixReport = {
  seconds: number;
  lufs: number;
  peak_dbtp: number;
  transitions: Check[];
};

export type MixDocument = {
  id: string;
  name: string;
  created: string | null;
  options: Partial<MixOptions>;
  seconds: number | null;
  file: string | null;
  folder: string;
  clipped: boolean;
  tracks: MixTrack[];
  transitions: Transition[];
  report: MixReport | null;
};

export type StepName = "scan" | "discogs" | "analyse" | "cluster" | "export";

export type StepState = "waiting" | "running" | "done" | "failed" | "skipped" | "stopped";

export type PipelineState = "idle" | "running" | "done" | "failed" | "stopped";

export type PipelineStep<Name extends string = StepName> = {
  name: Name;
  label: string;
  state: StepState;
  share: number | null;
  message: string | null;
  summary: string | null;
  started: string | null;
  finished: string | null;
};

export type GridsJob = {
  state: PipelineState;
  steps: PipelineStep<"grids">[];
  log: string[];
  error: string | null;
};

export type GridsStatus = GridsJob & { waiting: number };

export type ResortCount = { crates: number; unsorted: number };

export type ResortNamed = { name: string; folder: string; tracks: number };

export type ResortPreview = {
  token: string;
  vibes: Playlist[];
  merge_coherence: number;
  before: ResortCount;
  after: ResortCount;
  staying: number;
  carried: ResortNamed[];
  dropped: ResortNamed[];
};

export type ResortUndo = { made: string; crates: number; changed: boolean };

export type ResortState = { undo: ResortUndo | null };

export type PipelineStatus = {
  state: PipelineState;
  steps: PipelineStep[];
  log: string[];
  error: string | null;
};

export type LibraryStatus = {
  tracks: number;
  releases: number;
  releases_with_styles: number;
  analysed: number;
  analysis_errors: number;
  playlists: boolean;
  last_export: string | null;
  rekordbox: string;
  analysis_failures?: AnalysisFailure[];
};

export type AnalysisFailure = { path: string; error: string };

export type MusicFolder = { path: string; exists: boolean; tracks: number };

export type ModelFile = { name: string; present: boolean; bytes: number | null };

export type Download = {
  state: JobState;
  done: number;
  total: number;
  current: string | null;
  error: string | null;
};

export type SetupStatus = {
  roots: MusicFolder[];
  discogs: { configured: boolean; masked: string | null };
  models: { ready: boolean; analysis_ready: boolean; files: ModelFile[]; job: Download };
  ffmpeg: { ready: boolean; missing: string[]; message: string };
  library: { tracks: number; analysed: number; playlists: boolean };
  first_run: boolean;
};

export type TokenSaved = SetupStatus & { warning?: string };

export type PickedFolder = { path: string } | { cancelled: true };

export type UsbFormat = "aiff" | "mp3";

export type Volume = {
  id: string;
  path: string;
  name: string;
  filesystem: string;
  size: number;
  free: number;
  usable: boolean;
  reason: string | null;
  warnings: string[];
  needed: Record<UsbFormat, number>;
};

export type UsbPlan = {
  stick: string;
  format: UsbFormat;
  tracks: number;
  playlists: number;
  copy: number;
  transcode: number;
  keep: number;
  remove: number;
  cleared: number;
  backup: number;
  bytes_needed: number;
  free: number;
  warnings: string[];
  problems: string[];
  dropping: number;
};

export type UsbJob = {
  state: PipelineState;
  check: boolean;
  target: string | null;
  format: UsbFormat | null;
  stick: string | null;
  step: string | null;
  done: number;
  total: number;
  current: string | null;
  started: string | null;
  finished: string | null;
  error: string | null;
  dropping: number;
  plan: UsbPlan | null;
  warnings: string[];
  left_off: number;
  log: string[];
};

export type LastWrite = { target: string; name: string; finished: string; tracks: number; format: UsbFormat };

export type UsbStatus = {
  volumes: Volume[];
  playlists: boolean;
  estimates: Record<UsbFormat, number>;
  last: LastWrite | null;
  job: UsbJob;
};

export type RemoteCommand =
  | { action: "toggle" }
  | { action: "next" }
  | { action: "previous" }
  | { action: "seek"; seconds: number }
  | { action: "volume"; level: number }
  | { action: "crate"; id: string }
  | { action: "mix"; id: string };

export type RemoteInfo = { urls: string[]; code: string };

export type RemoteSetup = { enabled: boolean; urls: string[]; code: string | null; phones: number };

export type RemoteWaiting = RemoteSetup & { commands: RemoteCommand[] };

export type NowPlaying = {
  kind: "track" | "mix";
  list: string | null;
  listId: string | null;
  title: string;
  artist: string;
  index: number | null;
  of: number | null;
};

export type RemoteState = {
  playing: NowPlaying | null;
  paused: boolean;
  time: number;
  duration: number;
  volume: number;
  muted: boolean;
  error: string | null;
  crates: { id: string; name: string; tracks: number }[];
};
