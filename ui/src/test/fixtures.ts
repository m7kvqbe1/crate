import type {
  GridsStatus,
  Library,
  LibraryStatus,
  MixDocument,
  MixJob,
  MixSummary,
  PipelineStatus,
  PipelineStep,
  Playlist,
  ResortPreview,
  Settings,
  SetupStatus,
  StepName,
  Suggestion,
  Track,
  UsbJob,
  UsbPlan,
  UsbStatus,
  Volume,
} from "../lib/types";

export function track(overrides: Partial<Track> = {}): Track {
  return {
    artist: "Artist",
    title: "Title",
    bpm: 120,
    tempo: null,
    key: "8A",
    energy: 0.5,
    styles: [],
    style_source: "discogs",
    heard: [],
    family: "House",
    folder: "Tunes",
    duration: 360,
    ...overrides,
  };
}

const tracks: Record<string, Track> = {
  "/music/a.mp3": track({
    artist: "Moodymann",
    title: "Shades of Jae",
    bpm: 118.2,
    tempo: 118.2,
    key: "8A",
    energy: 0.31,
    styles: ["Deep House"],
    heard: ["Deep House", "Soul"],
  }),
  "/music/b.mp3": track({
    artist: "Theo Parrish",
    title: "Falling Up",
    bpm: 121.4,
    tempo: 121.4,
    key: "9A",
    energy: 0.55,
  }),
  "/music/c.mp3": track({
    artist: "Kerri Chandler",
    title: "Rain",
    bpm: 124,
    tempo: 124,
    key: "10A",
    energy: 0.72,
    styles: ["Deep House"],
    style_source: "genre",
  }),
  "/music/d.mp3": track({
    artist: "Robert Hood",
    title: "Minus",
    bpm: 132,
    tempo: 132,
    key: "5A",
    energy: 0.9,
    family: "Techno",
    styles: ["Minimal Techno"],
  }),
  "/music/e.mp3": track({
    artist: "Basic Channel",
    title: "Phylyps",
    bpm: 128.5,
    tempo: 128.5,
    key: "4A",
    energy: 0.6,
    family: "Techno",
  }),
};

function playlist(id: string, folder: string, name: string, paths: string[], description = ""): Playlist {
  return { id, name, folder, description, tracks: paths };
}

export function library(): Library {
  return {
    vibes: [
      playlist(
        "vibe-1",
        "Deep House",
        "Deep House · Soulful, Jazzy · 118–124",
        ["/music/a.mp3", "/music/b.mp3", "/music/c.mp3"],
        "3 tracks, mid energy. Styles: Deep House 100%, Soul 40%",
      ),
      playlist(
        "vibe-2",
        "Techno",
        "Techno · Minimal · 128–132",
        ["/music/e.mp3", "/music/d.mp3"],
        "2 tracks, high energy.",
      ),
    ],
    mixes: [
      playlist(
        "mix-120",
        "Mix",
        "120–123 BPM",
        ["/music/a.mp3", "/music/b.mp3"],
        "2 tracks, ordered by Camelot key",
      ),
    ],
    roles: [
      playlist("role-House-peak", "House", "Peak time", ["/music/c.mp3"], "1 tracks: the most driving"),
    ],
    runs: [
      playlist(
        "run-1",
        "Runs",
        "Run from Shades of Jae",
        ["/music/a.mp3", "/music/c.mp3"],
        "2 tracks, in the order you built them",
      ),
    ],
    tracks,
    families: ["House", "Techno"],
    default_family: "House",
  };
}

export function settings(overrides: Partial<Settings> = {}): Settings {
  return { clip: 30, ...overrides };
}

export function suggestions(): Suggestion[] {
  return [
    {
      path: "/music/c.mp3",
      score: 0.91,
      sound: 0.88,
      key: "+1 energy boost",
      tempo: "+2.1%",
      energy: "lifts",
    },
    { path: "/music/b.mp3", score: 0.74, sound: 0.7, key: "same key", tempo: "+0.8%", energy: "holds" },
  ];
}

export function idleJob(overrides: Partial<MixJob> = {}): MixJob {
  return { state: "idle", stage: "", share: 0, mix: null, error: null, kind: "mix", ...overrides };
}

export function mixSummaries(): MixSummary[] {
  return [
    {
      id: "20261215-0556-house-journey",
      name: "House journey",
      created: "2026-12-15T05:56:41",
      seconds: 3651.7,
      tracks: 2,
      verdict: "fair",
      file: "mix.mp3",
    },
    {
      id: "20261102-2100-techno-peak",
      name: "Techno peak",
      created: "2026-11-02T21:00:00",
      seconds: 1800,
      tracks: 2,
      verdict: null,
      file: null,
    },
  ];
}

export function mixDocument(): MixDocument {
  return {
    id: "20261215-0556-house-journey",
    name: "House journey",
    created: "2026-12-15T05:56:41",
    options: { family: "House", minutes: 60, arc: "journey" },
    seconds: 480,
    file: "mix.mp3",
    folder: "/Users/dj/.crate/mixes/20261215-0556-house-journey",
    tracks: [
      {
        index: 1,
        path: "/music/a.mp3",
        artist: "Moodymann",
        title: "Shades of Jae",
        key: "8A",
        played_key: "8A",
        shift: 0,
        bpm: 118.2,
        tempo: 122,
        stretch: 3.2,
        enters: 0,
        start: 0,
        leaves: 260,
        phase: "warm-up",
        energy: 0.31,
        reason: "start",
      },
      {
        index: 2,
        path: "/music/c.mp3",
        artist: "Kerri Chandler",
        title: "Rain",
        key: "10A",
        played_key: "9A",
        shift: -1,
        bpm: 124,
        tempo: 122,
        stretch: -1.6,
        enters: 230,
        start: 245,
        leaves: 480,
        phase: "build",
        energy: 0.72,
        reason: "lifts the energy a notch",
      },
    ],
    transitions: [
      {
        index: 1,
        kind: "blend",
        label: "bass swap",
        origin: 230,
        swap: 245,
        end: 260,
        bars: 16,
        reasons: ["A's outro starts after the swap"],
        check: {
          index: 1,
          alignment_ms: -0.35,
          drift_ms: 0.22,
          double_bass_beats: 0,
          loudness_dev_lu: 1.13,
          peak_dbtp: -1.24,
          beat_rms_ms: 6.37,
          verdict: "good",
          notes: [],
        },
      },
    ],
    report: { seconds: 480, lufs: -14.16, peak_dbtp: -0.93, transitions: [], verdict: "fair" },
  };
}

const STEP_LABELS: Record<StepName, string> = {
  scan: "Scan",
  discogs: "Discogs",
  analyse: "Analyse",
  cluster: "Cluster",
  export: "Export",
};

export function libraryStatus(overrides: Partial<LibraryStatus> = {}): LibraryStatus {
  return {
    tracks: 3412,
    releases: 1850,
    releases_with_styles: 1620,
    analysed: 3390,
    analysis_errors: 2,
    playlists: true,
    last_export: "2026-12-15T19:00:00",
    rekordbox: "~/Music/crate/rekordbox.xml",
    analysis_failures: [
      { path: "/music/Loose/01 Intro.flac", error: "shorter than 10 seconds" },
      { path: "/music/Loose/02 Broken.m4a", error: "decoder crashed" },
    ],
    ...overrides,
  };
}

export function pipelineStep(name: StepName, overrides: Partial<PipelineStep> = {}): PipelineStep {
  return {
    name,
    label: STEP_LABELS[name],
    state: "waiting",
    share: null,
    message: null,
    summary: null,
    started: null,
    finished: null,
    ...overrides,
  };
}

export function resortPreview(overrides: Partial<ResortPreview> = {}): ResortPreview {
  return {
    token: "abc",
    vibes: [
      playlist("curated-0", "Mine", "Sunday", ["/music/a.flac", "/music/b.flac"]),
      playlist("vibe-1", "Techno", "Dub Techno · 120–126", ["/music/c.flac"]),
      playlist("unsorted", "Unsorted", "Unsorted", ["/music/d.flac"]),
    ],
    merge_coherence: 0.78,
    before: { crates: 3, unsorted: 0 },
    after: { crates: 2, unsorted: 1 },
    staying: 0.6,
    carried: [{ name: "Sunday", folder: "Mine", tracks: 2 }],
    dropped: [{ name: "Late Night", folder: "Mine", tracks: 1 }],
    ...overrides,
  };
}

export function gridsStatus(overrides: Partial<GridsStatus> = {}): GridsStatus {
  return { state: "idle", steps: [], log: [], error: null, waiting: 0, ...overrides };
}

export function gridsStep(overrides: Partial<PipelineStep<"grids">> = {}): PipelineStep<"grids"> {
  return {
    name: "grids",
    label: "Beat grids",
    state: "running",
    share: null,
    message: null,
    summary: null,
    started: null,
    finished: null,
    ...overrides,
  };
}

export function pipelineStatus(overrides: Partial<PipelineStatus> = {}): PipelineStatus {
  return { state: "idle", steps: [], log: [], error: null, ...overrides };
}

export function setupStatus(overrides: Partial<SetupStatus> = {}): SetupStatus {
  return {
    roots: [{ path: "/Users/dj/Music/Tunes", exists: true, tracks: 3104 }],
    discogs: { configured: true, masked: "••••a1b2" },
    models: {
      ready: true,
      analysis_ready: true,
      files: [
        { name: "discogs-effnet-bsdynamic-1.onnx", present: true, bytes: 18_000_000 },
        { name: "discogs-effnet-bsdynamic-1.json", present: true, bytes: 9_000 },
      ],
      job: { state: "idle", done: 0, total: 0, current: null, error: null },
    },
    ffmpeg: {
      ready: true,
      missing: [],
      message: "Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg",
    },
    library: { tracks: 3412, analysed: 3390, playlists: true },
    first_run: false,
    ...overrides,
  };
}

export function stickVolume(overrides: Partial<Volume> = {}): Volume {
  return {
    id: "6E5F-1A2B",
    path: "/Volumes/TOMDJ",
    name: "TOMDJ",
    filesystem: "FAT32",
    size: 64_000_000_000,
    free: 41_200_000_000,
    usable: true,
    reason: null,
    warnings: [],
    needed: { aiff: 38_000_000_000, mp3: 14_200_000_000 },
    ...overrides,
  };
}

export function usbJob(overrides: Partial<UsbJob> = {}): UsbJob {
  return {
    state: "idle",
    check: false,
    target: null,
    format: null,
    stick: null,
    step: null,
    done: 0,
    total: 0,
    current: null,
    started: null,
    finished: null,
    error: null,
    dropping: 0,
    plan: null,
    warnings: [],
    left_off: 0,
    log: [],
    ...overrides,
  };
}

export function usbPlan(overrides: Partial<UsbPlan> = {}): UsbPlan {
  return {
    stick: "6E5F-1A2B",
    format: "aiff",
    tracks: 4264,
    playlists: 131,
    copy: 1645,
    transcode: 2587,
    keep: 32,
    remove: 3,
    cleared: 0,
    backup: 0,
    bytes_needed: 37_400_000_000,
    free: 41_200_000_000,
    warnings: [],
    problems: [],
    dropping: 0,
    ...overrides,
  };
}

export function usbStatus(overrides: Partial<UsbStatus> = {}): UsbStatus {
  return {
    volumes: [stickVolume()],
    playlists: true,
    estimates: { aiff: 199_000_000_000, mp3: 69_600_000_000 },
    last: null,
    job: usbJob(),
    ...overrides,
  };
}

export function seeded(seed: number): () => number {
  const state = { value: seed };
  return () => {
    state.value = (state.value * 1103515245 + 12345) % 2147483648;
    return state.value / 2147483648;
  };
}
