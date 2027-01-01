import { act, fireEvent, screen, waitFor, within, type MatcherFunction } from "@testing-library/svelte";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { afterEach, describe as group, expect, it, vi, type Mock } from "vitest";
import { SAVE_EVERY_MS } from "./lib/deck.svelte";
import type {
  DeckState,
  MixOptions,
  MixSummary,
  Playlist,
  RemoteSetup,
  RemoteState,
  ResortPreview,
  Run,
  Settings,
  StepName,
  Track,
  UsbFormat,
  UsbStatus,
  Zoom,
} from "./lib/types";
import help from "./lib/help.json";
import { keyWidth } from "./lib/keycaps";
import { DAY_MS, HOUR_MS } from "./lib/news";
import { centred, ROW } from "./lib/rows";
import { TIP_MS } from "./lib/tips";
import type { KeyMap } from "./lib/keys";
import type { ZoomStep } from "./lib/zoom";
import {
  idleJob,
  library,
  libraryStatus,
  mixDocument,
  mixSummaries,
  pipelineStatus,
  pipelineStep,
  resortPreview,
  settings,
  setupStatus,
  gridsStatus,
  gridsStep,
  stickVolume,
  suggestions,
  track,
  usbJob,
  usbPlan,
  usbStatus,
} from "./test/fixtures";
import { server } from "./test/server";

type Saved = { vibes: Playlist[] };
type SavedRuns = { runs: Run[]; deleted: string[] };

function reads(text: string): MatcherFunction {
  return (_content, element) =>
    element?.textContent === text && ![...element.children].some((child) => child.textContent === text);
}

function capture<T>(method: "post", path: string, reply: (body: T) => object): T[] {
  const bodies: T[] = [];
  server.use(
    http[method](path, async ({ request }) => {
      const body = (await request.json()) as T;
      bodies.push(body);
      return HttpResponse.json(reply(body));
    }),
  );
  return bodies;
}

function savedSettings(initial: Partial<Settings> = {}): Settings {
  const saved = settings(initial);
  server.use(
    http.get("/api/settings", () => HttpResponse.json(saved)),
    http.post("/api/settings", async ({ request }) =>
      HttpResponse.json(Object.assign(saved, (await request.json()) as Partial<Settings>)),
    ),
  );
  return saved;
}

function signal(): { promise: Promise<void>; fire: () => void } {
  const resolvers: (() => void)[] = [];
  const promise = new Promise<void>((resolve) => resolvers.push(resolve));
  return { promise, fire: () => resolvers.forEach((resolve) => resolve()) };
}

const cleanups: (() => void)[] = [];
const clearRealTimeout = globalThis.clearTimeout;

async function mountApp(before: () => Promise<void> = async () => {}) {
  vi.resetModules();
  await before();
  const [{ render, cleanup }, { default: App }] = await Promise.all([
    import("@testing-library/svelte"),
    import("./App.svelte"),
  ]);
  const timers = vi.spyOn(globalThis, "setTimeout");
  cleanups.push(cleanup, () =>
    timers.mock.results.forEach((result) => {
      if (result.type === "return") {
        clearRealTimeout(result.value);
      }
    }),
  );
  const user = userEvent.setup();
  render(App);
  return user;
}

async function renderApp() {
  const user = await mountApp();
  await screen.findByRole("option", { name: "Moodymann — Shades of Jae" });
  return user;
}

async function renderLongCrate(count: number) {
  const base = library();
  const paths = Array.from({ length: count }, (_, index) => `/music/long/${index + 1}.mp3`);
  const added = Object.fromEntries(
    paths.map((path, index) => [path, track({ artist: `Artist ${index + 1}`, title: `Title ${index + 1}` })]),
  );
  const vibes = base.vibes.map((crate) => (crate.id === "vibe-1" ? { ...crate, tracks: paths } : crate));
  server.use(
    http.get("/api/library", () =>
      HttpResponse.json({ ...base, vibes, tracks: { ...base.tracks, ...added } }),
    ),
  );
  const user = await mountApp();
  await screen.findByRole("option", { name: "Artist 1 — Title 1" });
  return user;
}

function list(): HTMLElement {
  return screen.getByRole("listbox", { name: "Crates" });
}

const TRACK_LIST = /^Tracks(, |$)/;
const HOMEBREW = "Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg";
const REINSTALL = "Crate can't find the ffmpeg it comes with. Reinstall Crate from the latest release";

function tracks(): string[] {
  return within(screen.getByRole("listbox", { name: TRACK_LIST }))
    .getAllByRole("option")
    .map((row) => row.getAttribute("aria-label") ?? "");
}

type User = Awaited<ReturnType<typeof mountApp>>;

const NOTHING_LOADED = /plays from the top|Open a crate/;

function deck(): HTMLElement {
  return screen.getByRole("region", { name: "Deck" });
}

function sized(element: HTMLElement, width: number): HTMLElement {
  vi.spyOn(element, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, width, 16));
  return element;
}

function highlighted(): string | null {
  return (
    within(screen.getByRole("listbox", { name: TRACK_LIST }))
      .getAllByRole("option")
      .find((row) => row.getAttribute("aria-selected") === "true")
      ?.getAttribute("aria-label") ?? null
  );
}

afterEach(() => {
  cleanups.splice(0).forEach((cleanup) => cleanup());
  vi.restoreAllMocks();
  vi.useRealTimers();
  localStorage.clear();
  Reflect.deleteProperty(window, "__TAURI__");
});

group("menu bar", () => {
  it.each([
    ["Tracks", "Every track in your library, by artist (Alt+A)"],
    ["Runs", "Chains of tracks you build with What goes next (Alt+U)"],
    ["Mixes", "DJ mixes made here or with crate mix (Alt+M)"],
  ])("says what the %s tab holds on hover", async (name, title) => {
    await renderApp();
    expect(
      within(screen.getByRole("navigation", { name: "Sections" })).getByRole("button", { name }),
    ).toHaveAttribute("title", title);
  });

  it("gives every tab's Alt shortcut in capitals", async () => {
    await renderApp();
    expect(
      within(screen.getByRole("navigation", { name: "Sections" }))
        .getAllByRole("button")
        .map((item) => item.getAttribute("aria-keyshortcuts")),
    ).toEqual(["Alt+C", "Alt+A", "Alt+T", "Alt+R", "Alt+U", "Alt+M", "Alt+L", "Alt+S"]);
  });
});

const KEY_NAMES: Record<string, string> = {
  " ": "Space",
  ArrowUp: "↑",
  ArrowDown: "↓",
  ArrowLeft: "←",
  ArrowRight: "→",
  PageUp: "PgUp",
  PageDown: "PgDn",
  Escape: "Esc",
  Insert: "Ins",
  Delete: "Del",
};

const SHOWN_AS: [RegExp, (key: string) => string][] = [
  [/^Alt\+(Arrow\w+)$/, (key) => `Alt+${KEY_NAMES[key] ?? key}`],
  [/^Alt\+(.)$/, () => "Alt+letter"],
  [/^Meta\+(.)$/, (key) => `⌘${key.toUpperCase()}`],
  [/^Ctrl\+(.)$/, (key) => `Ctrl+${key.toUpperCase()}`],
  [/^([A-Z])$/, (key) => `Shift+${key}`],
  [/^([a-z])$/, (key) => key.toUpperCase()],
  [/^Shift\+(.+)$/, (key) => `Shift+${KEY_NAMES[key] ?? key}`],
  [/^(.*)$/, (key) => KEY_NAMES[key] ?? key],
];

function shown(name: string): string {
  const rule = SHOWN_AS.find(([pattern]) => pattern.test(name));
  return rule ? rule[1](rule[0].exec(name)?.[1] ?? "") : name;
}

function unlisted(names: Set<string>): string[] {
  const listed = new Set(
    help.sections.flatMap((section) => section.keys.flatMap((row) => row.keys.split(/\s+/))),
  );
  return [...new Set([...names].map(shown))].filter((key) => !listed.has(key)).sort();
}

async function watchKeys(): Promise<{ user: User; collect: () => void; names: Set<string> }> {
  const maps: (() => KeyMap)[] = [];
  const user = await mountApp(async () => {
    const { keys, PRIORITY } = await import("./lib/keys");
    const push = keys.push.bind(keys);
    vi.spyOn(keys, "push").mockImplementation((map, priority, modal) => {
      if (priority < PRIORITY.dialog) {
        maps.push(map);
      }
      return push(map, priority, modal);
    });
  });
  const names = new Set<string>();
  const collect = () => maps.forEach((map) => Object.keys(map()).forEach((name) => names.add(name)));
  return { user, collect, names };
}

group("help", () => {
  it("lists every key the main window answers to", async () => {
    const { user, collect, names } = await watchKeys();
    await screen.findByRole("option", { name: "Moodymann — Shades of Jae" });
    const steps: [string, string][] = [
      ["", "Crates"],
      ["{Tab}", "Crates"],
      ["{F3}", "What goes next"],
      ["{Escape}{Alt>}a{/Alt}", "Artists"],
      ["{Tab}", "Artists"],
      ["{Alt>}u{/Alt}", "Runs"],
      ["{Tab}", "Runs"],
      ["{Alt>}m{/Alt}", "Mix"],
      ["{Tab}", "Mix"],
      ["{Alt>}l{/Alt}", "Library"],
      ["{Alt>}s{/Alt}", "Sticks"],
    ];
    for (const [step, region] of steps) {
      if (step) {
        await user.keyboard(step);
      }
      await screen.findByRole("region", { name: region });
      collect();
    }
    expect(unlisted(names)).toEqual([]);
  });

  it("lists the Welcome screen's keys", async () => {
    server.use(
      http.get("/api/setup", () => HttpResponse.json(setupStatus({ first_run: true }))),
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({ state: "done", steps: [pipelineStep("cluster", { state: "done" })] }),
        ),
      ),
    );
    const { collect, names } = await watchKeys();
    await screen.findByRole("button", { name: "Open my crates" });
    collect();
    expect(unlisted(names)).toEqual([]);
  });
});

group("crates", () => {
  async function openUnsorted(): Promise<User> {
    const base = library();
    const unsorted = {
      id: "unsorted",
      name: "Unsorted",
      folder: "Unsorted",
      description: "",
      tracks: ["/music/d.mp3"],
    };
    const vibes = base.vibes.map((crate) =>
      crate.id === "vibe-2" ? { ...crate, tracks: ["/music/e.mp3"] } : crate,
    );
    server.use(http.get("/api/library", () => HttpResponse.json({ ...base, vibes: [...vibes, unsorted] })));
    const user = await renderApp();
    await user.click(within(list()).getByRole("option", { name: /Unsorted/ }));
    return user;
  }

  it("lists crates by folder with their live size and tempo range", async () => {
    await renderApp();
    expect(within(list()).getByRole("option", { name: /Soulful, Jazzy/ })).toHaveTextContent(/118–124.*3$/);
    expect(within(list()).getByRole("option", { name: /Minimal/ })).toHaveTextContent(/Minimal.*2$/);
    expect(screen.getByText("Deep House ›")).toBeInTheDocument();
    expect(tracks()).toEqual([
      "Moodymann — Shades of Jae",
      "Theo Parrish — Falling Up",
      "Kerri Chandler — Rain",
    ]);
  });

  it("shows a crate whose styles repeat a name", async () => {
    const base = library();
    const vibes = base.vibes.map((crate) =>
      crate.id === "vibe-1"
        ? { ...crate, description: "3 tracks, mid energy. Styles: Deep House 100%, Soul 40%, Deep House 30%" }
        : crate,
    );
    server.use(http.get("/api/library", () => HttpResponse.json({ ...base, vibes })));
    await renderApp();
    const styles = await screen.findByLabelText("Styles");
    expect(within(styles).getAllByText("Deep House")).toHaveLength(1);
    expect(within(styles).getByText("Soul")).toBeInTheDocument();
  });

  it("tags crates the last update proposed as new", async () => {
    const fresh = library();
    fresh.vibes = fresh.vibes.map((crate) => (crate.id === "vibe-2" ? { ...crate, new: true } : crate));
    server.use(http.get("/api/library", () => HttpResponse.json(fresh)));
    const user = await renderApp();
    expect(within(list()).getByRole("option", { name: /Minimal/ })).toHaveTextContent(/Minimal\s*new/);
    expect(within(list()).getByRole("option", { name: /Soulful/ })).not.toHaveTextContent("new");
    await user.keyboard("{F6}");
    const dialog = screen.getByRole("dialog", { name: "Move track to" });
    expect(within(dialog).getByRole("option", { name: /Minimal/ })).toHaveTextContent("new");
    await user.keyboard("{Escape}{Tab}{ArrowDown}");
    expect(screen.getByTitle("Techno › Minimal")).toHaveTextContent("new");
  });

  it("shows each track's Discogs styles before the ones only heard", async () => {
    await renderApp();
    const row = within(screen.getByRole("listbox", { name: "Tracks" })).getByRole("option", {
      name: "Moodymann — Shades of Jae",
    });
    expect(
      within(row)
        .getAllByTitle("From Discogs")
        .map((tag) => tag.textContent),
    ).toEqual(["Deep House"]);
    expect(
      within(row)
        .getAllByTitle("Heard in the audio")
        .map((tag) => tag.textContent),
    ).toEqual(["Soul"]);
  });

  it("says when a track's styles come from its genre tag", async () => {
    await renderApp();
    const row = within(screen.getByRole("listbox", { name: "Tracks" })).getByRole("option", {
      name: "Kerri Chandler — Rain",
    });
    expect(
      within(row)
        .getAllByTitle("From the genre tag")
        .map((tag) => tag.textContent),
    ).toEqual(["Deep House"]);
    expect(within(row).queryByTitle("From Discogs")).not.toBeInTheDocument();
  });

  it.each([
    ["Moodymann — Shades of Jae", "Shades of Jae", "Folder Tunes Discogs Deep House Family House"],
    ["Kerri Chandler — Rain", "Rain", "Folder Tunes Genre Deep House Family House"],
  ])("says under the tracks where %s's styles come from", async (name, title, line) => {
    const user = await renderApp();
    await user.click(within(screen.getByRole("listbox", { name: "Tracks" })).getByRole("option", { name }));
    expect(screen.getByRole("button", { name: `Show ${title} in Finder` }).parentElement).toHaveTextContent(
      line,
    );
  });

  it("shows full names and the track's folder on hover", async () => {
    const user = await renderApp();
    const row = within(screen.getByRole("listbox", { name: "Tracks" })).getByRole("option", {
      name: "Moodymann — Shades of Jae",
    });
    expect(row).toHaveAttribute("title", "Moodymann — Shades of Jae\nFolder: Tunes");
    expect(within(list()).getByTitle("Soulful, Jazzy")).toBeInTheDocument();
    expect(screen.getByTitle("Deep House › Soulful, Jazzy")).toBeInTheDocument();
    await user.keyboard("{F6}");
    expect(
      within(screen.getByRole("dialog", { name: "Move track to" })).getByTitle("Minimal"),
    ).toBeInTheDocument();
  });

  it("gives the energy as a number on hover", async () => {
    await renderApp();
    const row = within(screen.getByRole("listbox", { name: "Tracks" })).getByRole("option", {
      name: "Kerri Chandler — Rain",
    });
    expect(within(row).getByRole("meter", { name: "Energy" })).toHaveAttribute("title", "Energy 0.72");
  });

  it("plays the highlighted track at the saved clip length", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{ArrowDown}{Enter}");
    expect(highlighted()).toBe("Theo Parrish — Falling Up");
    expect(play).toHaveBeenCalledTimes(1);
    expect((play.mock.contexts[0] as HTMLAudioElement).src).toMatch(
      /\/snippet\?path=%2Fmusic%2Fb\.mp3&length=30$/,
    );
    expect(
      within(screen.getByRole("region", { name: "Deck" })).getByRole("button", { name: "Pause" }),
    ).toBeInTheDocument();
  });

  it("auditions the crate from the top wherever the highlight is", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{ArrowDown}{ArrowDown}a");
    expect((play.mock.contexts[0] as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fa\.mp3/);
    expect(highlighted()).toBe("Moodymann — Shades of Jae");
  });

  it("auditions from the first track that can play when the top one has left the library", async () => {
    const gone = library();
    gone.vibes = gone.vibes.map((crate) =>
      crate.id === "vibe-1" ? { ...crate, tracks: ["/music/Gone.flac", ...crate.tracks] } : crate,
    );
    server.use(http.get("/api/library", () => HttpResponse.json(gone)));
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{End}a");
    expect((play.mock.contexts[0] as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fa\.mp3/);
    expect(highlighted()).toBe("Moodymann — Shades of Jae");
  });

  it.each<[string, (user: User) => Promise<void>]>([
    ["Space", (user) => user.keyboard(" ")],
    ["n", (user) => user.keyboard("n")],
    ["p", (user) => user.keyboard("p")],
    ["The Deck's play button", (user) => user.click(within(deck()).getByRole("button", { name: "Play" }))],
    ["The Deck's next button", (user) => user.click(within(deck()).getByRole("button", { name: "Next" }))],
  ])("%s starts the crate from the top when nothing is loaded", async (_label, press) => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{ArrowDown}");
    await press(user);
    expect(play).toHaveBeenCalledTimes(1);
    expect((play.mock.contexts[0] as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fa\.mp3/);
  });

  it("presses the button in focus with Space instead of playing", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    const shuffle = within(deck()).getByRole("button", { name: "Shuffle" });
    shuffle.focus();
    await user.keyboard(" ");
    expect(shuffle).toHaveAttribute("aria-pressed", "true");
    expect(play).not.toHaveBeenCalled();
  });

  it("moves marked tracks to another crate and saves them", async () => {
    const saved = capture<Saved>("post", "/api/save", (body) => ({ saved: body.vibes.length }));
    const user = await renderApp();
    await user.keyboard("xx{F6}");
    const dialog = screen.getByRole("dialog", { name: "Move 2 tracks to" });
    await user.type(within(dialog).getByRole("combobox"), "minimal");
    await user.keyboard("{ArrowDown}{Enter}");
    expect(screen.getByRole("status")).toHaveTextContent("Moved 2 tracks to Minimal");
    expect(tracks()).toEqual(["Kerri Chandler — Rain"]);
    await user.keyboard("{F9}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Saved 2 crates"));
    expect(saved[0]?.vibes.map((crate) => [crate.id, crate.tracks])).toEqual([
      ["vibe-1", ["/music/c.mp3"]],
      ["vibe-2", ["/music/a.mp3", "/music/b.mp3", "/music/e.mp3", "/music/d.mp3"]],
    ]);
  });

  it("keeps a long crate's scroll place after moving a track out of it", async () => {
    const user = await renderLongCrate(60);
    await user.click(screen.getByRole("option", { name: "Artist 40 — Title 40" }));
    const scrolled = vi.spyOn(Element.prototype, "scrollTop", "set");
    await user.keyboard("{F6}");
    await user.type(
      within(screen.getByRole("dialog", { name: "Move track to" })).getByRole("combobox"),
      "minimal",
    );
    await user.keyboard("{ArrowDown}{Enter}");
    expect(screen.getByRole("status")).toHaveTextContent("Moved 1 track to Minimal");
    expect(scrolled).not.toHaveBeenCalled();
    await user.keyboard("{Tab}{ArrowDown}");
    expect(scrolled).toHaveBeenLastCalledWith(0);
  });

  it("draws only the rows in view of a long crate", async () => {
    await renderLongCrate(400);
    const rows = within(screen.getByRole("listbox", { name: TRACK_LIST })).getAllByRole("option");
    expect(rows.length).toBeLessThanOrEqual(70);
    expect(rows.map((row) => row.getAttribute("aria-setsize"))).toEqual(rows.map(() => "400"));
  });

  it("draws the last track of a long crate when End highlights it", async () => {
    const user = await renderLongCrate(400);
    const listbox = screen.getByRole("listbox", { name: TRACK_LIST });
    await user.keyboard("{End}");
    expect(highlighted()).toBe("Artist 400 — Title 400");
    expect(listbox).toHaveAttribute("aria-activedescendant", "row-399");
    expect(screen.getByRole("option", { name: "Artist 400 — Title 400" })).toHaveAttribute(
      "aria-posinset",
      "400",
    );
    expect(within(listbox).getAllByRole("option").length).toBeLessThanOrEqual(70);
    await user.keyboard("{Home}");
    expect(highlighted()).toBe("Artist 1 — Title 1");
    expect(listbox).toHaveAttribute("aria-activedescendant", "row-0");
  });

  it("brings a far track fully into view once it is drawn", async () => {
    const user = await renderLongCrate(400);
    const placed = vi.spyOn(Element.prototype, "scrollIntoView");
    await user.keyboard("{End}");
    expect(placed).toHaveBeenCalledWith({ block: "nearest" });
    expect(placed.mock.contexts).toContain(screen.getByRole("option", { name: "Artist 400 — Title 400" }));
  });

  it("scrolls a long crate by the list's own height", async () => {
    vi.spyOn(Element.prototype, "clientHeight", "get").mockReturnValue(320);
    const user = await renderLongCrate(400);
    const listbox = screen.getByRole("listbox", { name: TRACK_LIST });
    await user.keyboard("{End}");
    expect(listbox.scrollTop).toBe(400 * ROW - 320);
  });

  it("draws the rows a long crate is scrolled to and keeps room for the rest", async () => {
    await renderLongCrate(400);
    const listbox = screen.getByRole("listbox", { name: TRACK_LIST });
    listbox.scrollTop = 200 * ROW;
    await fireEvent.scroll(listbox);
    expect(listbox).not.toHaveAttribute("aria-activedescendant");
    const labels = within(listbox)
      .getAllByRole("option")
      .map((row) => row.getAttribute("aria-label"));
    const spacers = [...listbox.querySelectorAll<HTMLElement>(":scope > [aria-hidden=true]")];
    expect(labels).toContain("Artist 201 — Title 201");
    expect(labels).not.toContain("Artist 1 — Title 1");
    expect(
      spacers.reduce((height, spacer) => height + parseFloat(spacer.style.height), labels.length * ROW),
    ).toBe(400 * ROW);
  });

  it("marks a row far down a long crate with the mouse", async () => {
    const user = await renderLongCrate(400);
    await user.keyboard("{End}");
    const row = screen.getByRole("option", { name: "Artist 398 — Title 398" });
    await user.click(within(row).getByRole("button", { name: "Mark" }));
    expect(within(row).getByRole("button", { name: "Mark" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("region", { name: "Crate" })).toHaveTextContent("398 / 400 · 1 marked");
  });

  it("keeps the highlighted row drawn after merging a long crate", async () => {
    const user = await renderLongCrate(400);
    await user.keyboard("{End}{Tab}m");
    await user.keyboard("{Enter}");
    expect(screen.getByRole("status")).toHaveTextContent("Merged Soulful, Jazzy into Minimal");
    expect(highlighted()).not.toBeNull();
    expect(screen.getByRole("listbox", { name: TRACK_LIST })).toHaveAttribute(
      "aria-activedescendant",
      "row-399",
    );
  });

  it("doesn't re-centre a long crate as the highlight moves", async () => {
    const user = await renderLongCrate(400);
    await user.click(screen.getByRole("option", { name: "Artist 40 — Title 40" }));
    const scrolled = vi.spyOn(Element.prototype, "scrollTop", "set");
    await user.keyboard("{ArrowDown}{ArrowDown}");
    expect(scrolled).not.toHaveBeenCalled();
  });

  it("saves crate changes from another tab", async () => {
    const saved = capture<Saved>("post", "/api/save", (body) => ({ saved: body.vibes.length }));
    const user = await renderApp();
    await user.keyboard("{F7}");
    await user.type(screen.getByLabelText("Name"), "Keep{Enter}");
    await user.keyboard("{Alt>}t{/Alt}");
    expect(screen.getByRole("status")).toHaveTextContent("Made Keep");
    await user.click(screen.getByRole("button", { name: "9Save" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Saved 3 crates"));
    expect(saved[0]?.vibes.map((crate) => crate.name)).toContain("Keep");
    expect(screen.getByRole("button", { name: "9Save" })).toBeDisabled();
  });

  it.each([
    ["Tracks", "a", "/ searches every track. G opens a track's crate."],
    ["Tempo", "t", "Rebuilt from BPM, energy and key each time an update runs Cluster."],
    ["Roles", "r", "Rebuilt per dance family each time an update runs Cluster."],
  ])("gives the %s tab its hint above the tracks", async (_tab, key, hint) => {
    const user = await renderApp();
    await user.keyboard(`{Alt>}${key}{/Alt}`);
    expect(await screen.findByText(reads(hint))).toBeInTheDocument();
  });

  it("shows the keys in the Tracks tab's hint as keycaps", async () => {
    const user = await renderApp();
    await user.keyboard("{Alt>}a{/Alt}");
    const hint = await screen.findByText(reads("/ searches every track. G opens a track's crate."));
    expect([...hint.querySelectorAll("kbd")].map((key) => key.textContent)).toEqual(["/", "G"]);
  });

  it("marks and clears tracks with the mouse", async () => {
    const user = await renderApp();
    const row = (name: string) =>
      within(screen.getByRole("listbox", { name: "Tracks" })).getByRole("option", { name });
    await user.click(within(row("Theo Parrish — Falling Up")).getByRole("button", { name: "Mark" }));
    expect(row("Theo Parrish — Falling Up")).toHaveTextContent("√");
    expect(highlighted()).toBe("Theo Parrish — Falling Up");
    await user.click(screen.getByRole("button", { name: "Clear the marks" }));
    expect(row("Theo Parrish — Falling Up")).not.toHaveTextContent("√");
    await user.click(screen.getByRole("button", { name: "Mark every track" }));
    expect(screen.getByRole("region", { name: "Crate" })).toHaveTextContent("3 marked");
  });

  it("lists tracks that have left the library so they can still be moved", async () => {
    const gone = library();
    gone.vibes = gone.vibes.map((crate) =>
      crate.id === "vibe-1" ? { ...crate, tracks: [...crate.tracks, "/music/Gone.flac"] } : crate,
    );
    server.use(http.get("/api/library", () => HttpResponse.json(gone)));
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    expect(tracks()).toEqual([
      "Moodymann — Shades of Jae",
      "Theo Parrish — Falling Up",
      "Kerri Chandler — Rain",
      "Gone.flac (not in your library)",
    ]);
    expect(screen.getByRole("region", { name: "Crate" })).toHaveTextContent("4 tracks, mid energy");
    await user.keyboard("{End}{Enter}");
    expect(play).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "3What next" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "What goes next" })).toBeDisabled();
    await user.keyboard("{ArrowUp}{Enter}n");
    expect(play).toHaveBeenCalledTimes(1);
    await user.keyboard("{End}a");
    expect(play).toHaveBeenCalledTimes(2);
    expect((play.mock.contexts[1] as HTMLAudioElement).src).toContain("%2Fmusic%2Fa.mp3");
    await user.keyboard("{End}{F6}");
    const dialog = screen.getByRole("dialog", { name: "Move track to" });
    await user.type(within(dialog).getByRole("combobox"), "minimal");
    await user.keyboard("{ArrowDown}{Enter}");
    expect(within(list()).getByRole("option", { name: /Minimal/ })).toHaveTextContent(/3$/);
  });

  it("makes a new crate from the highlighted track", async () => {
    const user = await renderApp();
    await user.keyboard("{ArrowDown}{F7}");
    const dialog = screen.getByRole("dialog", { name: "New crate" });
    expect(within(dialog).getByText("1 track goes into it.")).toBeInTheDocument();
    await user.type(within(dialog).getByLabelText("Name"), "Late night");
    await user.keyboard("{Enter}");
    expect(within(list()).getByRole("option", { name: /Late night/, selected: true })).toHaveTextContent(
      /1$/,
    );
    expect(tracks()).toEqual(["Theo Parrish — Falling Up"]);
    expect(screen.getByRole("status")).toHaveTextContent("Made Late night");
    expect(screen.getByRole("button", { name: "9Save" })).toBeEnabled();
  });

  it.each([
    ["the crate's own folder", () => renderApp(), "Deep House"],
    ["Unfiled from Unsorted", openUnsorted, "Unfiled"],
  ])("starts a new crate in %s", async (_label, open, folder) => {
    const user = await open();
    await user.keyboard("{F7}");
    expect(within(screen.getByRole("dialog", { name: "New crate" })).getByLabelText("Folder")).toHaveValue(
      folder,
    );
  });

  it("dims New in the list of crates when the open crate has no tracks", async () => {
    const user = await renderApp();
    await user.keyboard("{Control>}a{/Control}{F6}");
    await user.type(
      within(screen.getByRole("dialog", { name: "Move 3 tracks to" })).getByRole("combobox"),
      "minimal",
    );
    await user.keyboard("{ArrowDown}{Enter}{Tab}");
    expect(screen.getByText("No tracks here.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "7New" })).toBeDisabled();
  });

  it("dissolves a crate into Unsorted once you confirm", async () => {
    const user = await renderApp();
    await user.keyboard("{Tab}{F8}");
    const dialog = screen.getByRole("dialog", { name: "Dissolve" });
    expect(dialog).toHaveTextContent("Its 3 tracks move to Unsorted.");
    await user.click(within(dialog).getByRole("button", { name: "Dissolve" }));
    expect(within(list()).queryByRole("option", { name: /Soulful/ })).not.toBeInTheDocument();
    expect(within(list()).getByRole("option", { name: /Unsorted/ })).toHaveTextContent(/3$/);
  });

  it("merges a crate into another from the list", async () => {
    const user = await renderApp();
    await user.keyboard("{Tab}m");
    await user.keyboard("{Enter}");
    expect(within(list()).getAllByRole("option")).toHaveLength(1);
    expect(tracks()).toHaveLength(5);
  });

  it("renames a crate and moves it to another folder", async () => {
    const user = await renderApp();
    await user.keyboard("e");
    const dialog = screen.getByRole("dialog", { name: "Edit crate" });
    const name = within(dialog).getByLabelText("Name");
    expect(name).toHaveValue("Soulful, Jazzy");
    await user.clear(name);
    await user.type(name, "Sunday");
    await user.click(within(dialog).getByRole("button", { name: "Techno" }));
    await user.keyboard("{Enter}");
    expect(within(list()).getByRole("option", { name: /Sunday/ })).toBeInTheDocument();
    expect(screen.getByText("Techno ›")).toBeInTheDocument();
  });

  it("won't rename Unsorted, whose name isn't saved", async () => {
    const user = await openUnsorted();
    expect(screen.getByRole("button", { name: "4Edit" })).toBeDisabled();
    expect(
      within(screen.getByRole("region", { name: "Crate" })).getByRole("button", { name: "Edit" }),
    ).toBeDisabled();
    await user.keyboard("e{F4}{Tab}e{F4}");
    expect(screen.queryByRole("dialog", { name: "Edit crate" })).not.toBeInTheDocument();
  });

  it("keeps a crate's full name unless you rename it", async () => {
    const saved = capture<Saved>("post", "/api/save", (body) => ({ saved: body.vibes.length }));
    const user = await renderApp();
    await user.keyboard("e");
    expect(screen.getByRole("dialog", { name: "Edit crate" })).toHaveTextContent(
      "In rekordbox: Deep House · Soulful, Jazzy · 118–124",
    );
    await user.keyboard("{Enter}");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    await user.keyboard("e");
    await user.click(
      within(screen.getByRole("dialog", { name: "Edit crate" })).getByRole("button", { name: "Techno" }),
    );
    await user.keyboard("{Enter}{F9}");
    await waitFor(() => expect(saved).toHaveLength(1));
    expect(saved[0]?.vibes[0]).toMatchObject({
      name: "Deep House · Soulful, Jazzy · 118–124",
      folder: "Techno",
    });
  });

  it("shows the highlighted track in Finder", async () => {
    const revealed = capture<{ path: string }>("post", "/api/reveal", (body) => ({ revealed: body.path }));
    const user = await renderApp();
    await user.keyboard("f");
    await waitFor(() => expect(revealed).toEqual([{ path: "/music/a.mp3" }]));
    await user.click(screen.getByRole("button", { name: "Show Shades of Jae in Finder" }));
    await waitFor(() => expect(revealed).toHaveLength(2));
  });

  it("says when a track has gone before it can be shown in Finder", async () => {
    server.use(http.post("/api/reveal", () => HttpResponse.json({ error: "unknown path" }, { status: 404 })));
    const user = await renderApp();
    await user.keyboard("f");
    expect(await screen.findByText("That file isn't in your library any more.")).toBeInTheDocument();
  });

  it("filters the list as you type", async () => {
    const user = await renderApp();
    await user.keyboard("/");
    await user.keyboard("techno");
    expect(
      within(list())
        .getAllByRole("option")
        .map((item) => item.textContent),
    ).toEqual([expect.stringContaining("Minimal")]);
  });

  it.each([
    ["Enter", "Crates", renderApp, "techno", TRACK_LIST, "Robert Hood — Minus"],
    ["Tab", "Crates", renderApp, "techno", TRACK_LIST, "Robert Hood — Minus"],
    ["Enter", "Mixes", openMixes, "house", "Tracks in this mix", "Kerri Chandler — Rain"],
    ["Tab", "Mixes", openMixes, "house", "Tracks in this mix", "Kerri Chandler — Rain"],
  ])(
    "goes to the tracks when you press %s in the filter box on the %s tab",
    async (key, _tab, open, text, tracks, last) => {
      const user = await open();
      await user.keyboard("/");
      await user.keyboard(`${text}{${key}}x{End}`);
      expect(screen.getByLabelText("Filter:")).toHaveValue(text);
      const listbox = screen.getByRole("listbox", { name: tracks });
      expect(listbox).toHaveFocus();
      expect(within(listbox).getByRole("option", { selected: true })).toHaveAccessibleName(last);
    },
  );
});

group("re-sorting crates", () => {
  async function openResort(user: User): Promise<HTMLElement> {
    await waitFor(() => expect(screen.getByRole("button", { name: /Re-sort/ })).toBeEnabled());
    await user.keyboard("{F5}");
    return screen.getByRole("dialog", { name: "Re-sort crates" });
  }

  it("shows what a re-sort would change and saves it once you agree", async () => {
    const applied = capture<ResortPreview>("post", "/api/resort/apply", () => ({ saved: 2 }));
    const user = await renderApp();
    const dialog = await openResort(user);
    expect(await within(dialog).findByText("3 → 2")).toBeInTheDocument();
    expect(dialog).toHaveTextContent("Your names that stay: Sunday.");
    expect(dialog).toHaveTextContent("Your names that go, as their tracks spread out: Late Night.");
    const rows = within(within(dialog).getByRole("list", { name: "New crates" })).getAllByRole("listitem");
    expect(rows.map((row) => row.textContent)).toEqual(["Mine › Sunday 2", "Techno › Dub Techno 1"]);
    await user.click(within(dialog).getByRole("button", { name: "Re-sort" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(applied).toEqual([{ token: "abc", vibes: resortPreview().vibes, merge_coherence: 0.78 }]);
  });

  it("takes focus into the dialog while Re-sort waits for the preview, so Enter re-sorts once it comes", async () => {
    const sorted = signal();
    server.use(
      http.post("/api/resort", async () => {
        await sorted.promise;
        return HttpResponse.json(resortPreview());
      }),
    );
    const applied = capture<ResortPreview>("post", "/api/resort/apply", () => ({ saved: 2 }));
    const user = await renderApp();
    const dialog = await openResort(user);
    expect(dialog).toHaveFocus();
    sorted.fire();
    await within(dialog).findByText("3 → 2");
    await user.keyboard("{Enter}");
    await waitFor(() => expect(applied).toHaveLength(1));
  });

  it("says Re-sort is still sorting, and for how long, until the preview comes", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const sorted = signal();
    server.use(
      http.post("/api/resort", async () => {
        await sorted.promise;
        return HttpResponse.json(resortPreview());
      }),
    );
    const user = await renderApp();
    const dialog = await openResort(user);
    expect(within(dialog).getByRole("button", { name: "Sorting…" })).toBeDisabled();
    expect(dialog).toHaveTextContent(/Sorting your whole library from scratch… 00:0\d/);
    await vi.advanceTimersByTimeAsync(65_000);
    expect(dialog).toHaveTextContent(/Sorting your whole library from scratch… 01:0\d/);
    sorted.fire();
    expect(await within(dialog).findByRole("button", { name: "Re-sort" })).toBeEnabled();
    expect(dialog).not.toHaveTextContent("Sorting");
  });

  it("asks before undoing the last re-sort and says it loses what you've saved since", async () => {
    server.use(
      http.get("/api/resort", () =>
        HttpResponse.json({ undo: { made: "2026-12-25T10:00:00+00:00", crates: 3, changed: true } }),
      ),
    );
    const undone = capture<object>("post", "/api/resort/undo", () => ({ saved: 3 }));
    const user = await renderApp();
    const dialog = await openResort(user);
    expect(await within(dialog).findByText(/loses the changes you've saved since/)).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Undo" }));
    expect(dialog).toHaveTextContent(
      "Put back the 3 crates you had before re-sorting? You'll lose the changes you've saved since, and this can't be undone.",
    );
    expect(undone).toEqual([]);
    await user.click(within(dialog).getByRole("button", { name: "Undo" }));
    await waitFor(() => expect(undone).toHaveLength(1));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it.each([
    ["pressing Enter", (user: User) => user.keyboard("{Enter}")],
    ["pressing Esc", (user: User) => user.keyboard("{Escape}")],
    ["choosing Back", (user: User) => user.click(screen.getByRole("button", { name: "Back" }))],
  ])("keeps the preview and doesn't undo when you answer the question by %s", async (_, answer) => {
    server.use(
      http.get("/api/resort", () =>
        HttpResponse.json({ undo: { made: "2026-12-25T10:00:00+00:00", crates: 1, changed: false } }),
      ),
    );
    const undone = capture<object>("post", "/api/resort/undo", () => ({ saved: 1 }));
    const user = await renderApp();
    const dialog = await openResort(user);
    await within(dialog).findByText("3 → 2");
    await user.click(await within(dialog).findByRole("button", { name: "Undo" }));
    expect(dialog).toHaveTextContent("Put back the 1 crate you had before re-sorting? This can't be undone.");
    expect(within(dialog).getByRole("button", { name: "Back" })).toHaveFocus();
    await answer(user);
    expect(within(dialog).getByText("3 → 2")).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Undo" })).toHaveFocus();
    expect(undone).toEqual([]);
  });

  it("doesn't take the second click of a double-click on Undo as the answer", async () => {
    server.use(
      http.get("/api/resort", () =>
        HttpResponse.json({ undo: { made: "2026-12-25T10:00:00+00:00", crates: 3, changed: false } }),
      ),
    );
    const undone = capture<object>("post", "/api/resort/undo", () => ({ saved: 3 }));
    const user = await renderApp();
    const dialog = await openResort(user);
    await fireEvent.click(await within(dialog).findByRole("button", { name: "Undo" }), { detail: 1 });
    await fireEvent.click(within(dialog).getByRole("button", { name: "Undo" }), { detail: 2 });
    expect(dialog).toHaveTextContent("Put back the 3 crates you had before re-sorting?");
    expect(within(dialog).getByRole("button", { name: "Back" })).toBeEnabled();
    expect(undone).toEqual([]);
  });

  it("keeps the question up while an undo is on its way, even if you press Esc", async () => {
    const answered = signal();
    const undone: string[] = [];
    server.use(
      http.get("/api/resort", () =>
        HttpResponse.json({ undo: { made: "2026-12-25T10:00:00+00:00", crates: 3, changed: false } }),
      ),
      http.post("/api/resort/undo", async () => {
        undone.push("undo");
        await answered.promise;
        return HttpResponse.json({ saved: 3 });
      }),
    );
    const user = await renderApp();
    const dialog = await openResort(user);
    await user.click(await within(dialog).findByRole("button", { name: "Undo" }));
    await user.click(within(dialog).getByRole("button", { name: "Undo" }));
    await waitFor(() => expect(undone).toHaveLength(1));
    await user.keyboard("{Escape}");
    expect(dialog).toHaveTextContent("Put back the 3 crates you had before re-sorting?");
    answered.fire();
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("goes back, not on to re-sort, when you press Enter at the question with only the dialog focused", async () => {
    server.use(
      http.get("/api/resort", () =>
        HttpResponse.json({ undo: { made: "2026-12-25T10:00:00+00:00", crates: 3, changed: false } }),
      ),
    );
    const applied = capture<ResortPreview>("post", "/api/resort/apply", () => ({ saved: 2 }));
    const user = await renderApp();
    const dialog = await openResort(user);
    await within(dialog).findByText("3 → 2");
    await user.click(await within(dialog).findByRole("button", { name: "Undo" }));
    await user.click(within(dialog).getByText(/^Put back the 3 crates/));
    expect(dialog).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(within(dialog).getByText("3 → 2")).toBeInTheDocument();
    expect(applied).toEqual([]);
  });

  it("says why a re-sort can't go ahead and sorts again so the next try sends a fresh preview", async () => {
    const tokens = ["abc", "def"];
    const sent: string[] = [];
    server.use(
      http.post("/api/resort", () => HttpResponse.json({ ...resortPreview(), token: tokens.shift() ?? "" })),
      http.post("/api/resort/apply", async ({ request }) => {
        const { token } = (await request.json()) as ResortPreview;
        sent.push(token);
        return token === "abc"
          ? HttpResponse.json(
              { error: "your saved crates changed since this preview: re-sort again" },
              { status: 409 },
            )
          : HttpResponse.json({ saved: 2 });
      }),
    );
    const user = await renderApp();
    const dialog = await openResort(user);
    await within(dialog).findByText("3 → 2");
    await user.click(within(dialog).getByRole("button", { name: "Re-sort" }));
    expect(
      await within(dialog).findByText("Your saved crates changed since this preview: re-sort again"),
    ).toBeInTheDocument();
    await waitFor(() => expect(within(dialog).getByRole("button", { name: "Re-sort" })).toBeEnabled());
    await user.click(within(dialog).getByRole("button", { name: "Re-sort" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(sent).toEqual(["abc", "def"]);
  });

  it("waits for a first update before offering to re-sort", async () => {
    server.use(
      http.get("/api/setup", () =>
        HttpResponse.json(
          setupStatus({ first_run: true, library: { tracks: 3412, analysed: 3390, playlists: false } }),
        ),
      ),
    );
    const user = await mountApp();
    await user.click(await screen.findByRole("button", { name: "Skip setup for now" }));
    expect(await screen.findByRole("button", { name: /Re-sort/ })).toBeDisabled();
  });
});

group("ordering tracks", () => {
  function headings(): string[] {
    return screen.getAllByRole("button", { name: /^Order by / }).map((button) => button.textContent ?? "");
  }

  it("cycles a heading through A to Z, Z to A and the crate's own order", async () => {
    const user = await renderApp();
    const artist = screen.getByRole("button", { name: "Order by Artist" });
    await user.click(artist);
    expect(tracks()).toEqual([
      "Kerri Chandler — Rain",
      "Moodymann — Shades of Jae",
      "Theo Parrish — Falling Up",
    ]);
    expect(headings()).toEqual(["Artist▲", "Title", "BPM", "Key", "Energy"]);
    expect(screen.getByRole("listbox", { name: "Tracks, by artist, A to Z" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Ordered by artist, A to Z");
    await user.click(artist);
    expect(tracks()).toEqual([
      "Theo Parrish — Falling Up",
      "Moodymann — Shades of Jae",
      "Kerri Chandler — Rain",
    ]);
    expect(headings()).toEqual(["Artist▼", "Title", "BPM", "Key", "Energy"]);
    await user.click(artist);
    expect(tracks()).toEqual([
      "Moodymann — Shades of Jae",
      "Theo Parrish — Falling Up",
      "Kerri Chandler — Rain",
    ]);
    expect(headings()).toEqual(["Artist", "Title", "BPM", "Key", "Energy"]);
    expect(screen.getByRole("status")).toHaveTextContent("Back to the list's own order");
  });

  it("starts a different heading A to Z and numbers the rows in the new order", async () => {
    const user = await renderApp();
    await user.click(screen.getByRole("button", { name: "Order by Energy" }));
    await user.click(screen.getByRole("button", { name: "Order by Energy" }));
    await user.click(screen.getByRole("button", { name: "Order by Title" }));
    expect(headings()).toEqual(["Artist", "Title▲", "BPM", "Key", "Energy"]);
    const rows = within(screen.getByRole("listbox", { name: "Tracks, by title, A to Z" })).getAllByRole(
      "option",
    );
    expect(rows.map((row) => [row.getAttribute("aria-label"), row.textContent?.slice(0, 3)])).toEqual([
      ["Theo Parrish — Falling Up", "001"],
      ["Kerri Chandler — Rain", "002"],
      ["Moodymann — Shades of Jae", "003"],
    ]);
  });

  it("keeps each tab's order separately", async () => {
    const user = await renderApp();
    await user.click(screen.getByRole("button", { name: "Order by BPM" }));
    await user.click(screen.getByRole("button", { name: "Order by BPM" }));
    await user.keyboard("{Alt>}t{/Alt}");
    expect(headings()).toEqual(["Artist", "Title", "BPM", "Key", "Energy"]);
    expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Theo Parrish — Falling Up"]);
    await user.keyboard("{Alt>}c{/Alt}");
    expect(headings()).toEqual(["Artist", "Title", "BPM▼", "Key", "Energy"]);
    expect(tracks()).toEqual([
      "Kerri Chandler — Rain",
      "Theo Parrish — Falling Up",
      "Moodymann — Shades of Jae",
    ]);
  });

  it("keeps the highlight and marks on the same tracks and scrolls the highlight into view", async () => {
    const scrolled = vi.spyOn(Element.prototype, "scrollIntoView");
    const user = await renderApp();
    await user.keyboard("{ArrowDown}x");
    scrolled.mockClear();
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    expect(highlighted()).toBe("Kerri Chandler — Rain");
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    expect(highlighted()).toBe("Kerri Chandler — Rain");
    expect(tracks().at(-1)).toBe("Kerri Chandler — Rain");
    expect(scrolled.mock.contexts.at(-1)).toHaveAttribute("aria-label", "Kerri Chandler — Rain");
    expect(screen.getByRole("option", { name: "Theo Parrish — Falling Up" })).toHaveTextContent("√");
  });

  it("plays on through the playing crate in its new order without stopping", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const pause = vi.spyOn(HTMLMediaElement.prototype, "pause");
    const user = await renderApp();
    await user.keyboard("{Enter}");
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    expect([play, pause].map((spy) => spy.mock.calls.length)).toEqual([1, 0]);
    expect(within(deck()).getByRole("button", { name: "Pause" })).toBeInTheDocument();
    await user.keyboard("n");
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fc\.mp3/);
  });

  it("leaves the playing queue alone when ordering a different list", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}{Alt>}t{/Alt}");
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    await user.keyboard("n");
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fb\.mp3/);
  });

  it("plays on in the new order after ordering the tab from a different crate", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}{Tab}{ArrowDown}{Tab}");
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    await user.keyboard("{Tab}{ArrowUp}{Tab}");
    expect(tracks()).toEqual([
      "Theo Parrish — Falling Up",
      "Moodymann — Shades of Jae",
      "Kerri Chandler — Rain",
    ]);
    await user.keyboard("n");
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fc\.mp3/);
  });

  it("plays on through what's left of the crate after a track moves out of it", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}{ArrowDown}x{F6}");
    await user.type(
      within(screen.getByRole("dialog", { name: "Move track to" })).getByRole("combobox"),
      "minimal",
    );
    await user.keyboard("{ArrowDown}{Enter}");
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    await user.click(screen.getByRole("button", { name: "Order by Artist" }));
    expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Kerri Chandler — Rain"]);
    await user.keyboard("n");
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fc\.mp3/);
  });

  it("steps through the columns with O and reverses the order with Shift+O", async () => {
    const user = await renderApp();
    await user.keyboard("{Shift>}O{/Shift}");
    expect(headings()).toEqual(["Artist", "Title", "BPM", "Key", "Energy"]);
    await user.keyboard("oo");
    expect(headings()).toEqual(["Artist", "Title▲", "BPM", "Key", "Energy"]);
    await user.keyboard("{Shift>}O{/Shift}");
    expect(headings()).toEqual(["Artist", "Title▼", "BPM", "Key", "Energy"]);
    expect(tracks()).toEqual([
      "Moodymann — Shades of Jae",
      "Kerri Chandler — Rain",
      "Theo Parrish — Falling Up",
    ]);
    await user.keyboard("{Tab}ooo");
    expect(headings()).toEqual(["Artist", "Title", "BPM", "Key", "Energy▲"]);
    await user.keyboard("o");
    expect(headings()).toEqual(["Artist", "Title", "BPM", "Key", "Energy"]);
    expect(tracks()).toEqual([
      "Moodymann — Shades of Jae",
      "Theo Parrish — Falling Up",
      "Kerri Chandler — Rain",
    ]);
  });

  it("links Help to the manual in a new window", async () => {
    const user = await renderApp();
    await user.keyboard("?");
    const manual = within(screen.getByRole("dialog", { name: "Help" })).getByRole("link", {
      name: "cratemix.app/docs",
    });
    expect(manual).toHaveAttribute("href", "https://cratemix.app/docs/");
    expect(manual).toHaveAttribute("target", "_blank");
  });

  it("follows the manual link on Enter and keeps Help open", async () => {
    const user = await renderApp();
    await user.keyboard("?");
    const manual = within(screen.getByRole("dialog", { name: "Help" })).getByRole("link");
    const followed = vi.fn((event: Event) => event.preventDefault());
    manual.addEventListener("click", followed);
    manual.focus();
    await user.keyboard("{Enter}");
    expect(followed).toHaveBeenCalledOnce();
    expect(screen.getByRole("dialog", { name: "Help" })).toBeInTheDocument();
  });

  it("names the installed version in Help", async () => {
    server.use(http.get("/api/version", () => HttpResponse.json({ version: "1.12.0" })));
    const user = await renderApp();
    await user.keyboard("?");
    const help = within(screen.getByRole("dialog", { name: "Help" }));
    expect(await help.findByText("This is Crate 1.12.0.")).toBeInTheDocument();
    expect(help.getByText("Version")).toBeInTheDocument();
    expect(help.getByText("Manual")).toBeInTheDocument();
  });

  it("opens Help without a version when the engine can't say", async () => {
    const asked = signal();
    server.use(
      http.get("/api/version", () => {
        asked.fire();
        return HttpResponse.json({ error: "gone" }, { status: 500 });
      }),
    );
    const user = await renderApp();
    await user.keyboard("?");
    await asked.promise;
    await act(async () => {});
    const help = within(screen.getByRole("dialog", { name: "Help" }));
    expect(help.getByRole("link", { name: "cratemix.app/docs" })).toBeInTheDocument();
    expect(help.queryByText(/This is Crate/)).not.toBeInTheDocument();
    expect(help.queryByText("Version")).not.toBeInTheDocument();
    expect(help.getByText("Manual")).toBeInTheDocument();
  });

  it("lists the order keys in Help", async () => {
    const user = await renderApp();
    await user.keyboard("?");
    const help = within(screen.getByRole("dialog", { name: "Help" }));
    const rows = [...(help.getByText("Moving around").nextElementSibling?.children ?? [])].map(
      (cell) => cell.textContent,
    );
    expect(rows.slice(-6)).toEqual([
      "G",
      "Open the highlighted track's crate",
      "O",
      "Order by artist, title, BPM, key or energy",
      "Shift+O",
      "Reverse the order",
    ]);
  });

  it("ignores O on a tab with no list to order", async () => {
    server.use(http.get("/api/library", () => HttpResponse.json({ ...library(), roles: [] })));
    const user = await renderApp();
    await user.keyboard("{Alt>}r{/Alt}o");
    expect(screen.queryByText("Ordered by artist, A to Z")).not.toBeInTheDocument();
  });

  it("leaves a run in the order you built it", async () => {
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}");
    await screen.findByRole("option", { name: /Run from Shades of Jae/ });
    await user.keyboard("o");
    expect(screen.queryByRole("button", { name: /^Order by / })).not.toBeInTheDocument();
    expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Kerri Chandler — Rain"]);
  });
});

group("tracks", () => {
  function artistList(): HTMLElement {
    return screen.getByRole("listbox", { name: "Artists" });
  }

  function entries(): string[] {
    return [...artistList().children].map((entry) => entry.textContent?.replace(/\s+/g, " ").trim() ?? "");
  }

  function trackPane(): HTMLElement {
    return screen.getByRole("region", { name: "Tracks" });
  }

  async function openTracks(added: Record<string, Track> = {}): Promise<User> {
    const base = library();
    server.use(
      http.get("/api/library", () => HttpResponse.json({ ...base, tracks: { ...base.tracks, ...added } })),
    );
    const user = await renderApp();
    await user.keyboard("{Alt>}a{/Alt}");
    return user;
  }

  it("lists All tracks, then every artist A to Z, with Alt+A", async () => {
    await openTracks();
    expect(screen.getByRole("button", { name: "Tracks" })).toHaveAttribute("aria-current", "page");
    expect(entries()).toEqual([
      "All tracks 5",
      "■ Artists",
      "Basic Channel 1",
      "Kerri Chandler 1",
      "Moodymann 1",
      "Robert Hood 1",
      "Theo Parrish 1",
    ]);
    expect(within(trackPane()).getByTitle("All tracks").textContent).toMatch(/^All tracks\s*$/);
    expect(trackPane()).toHaveTextContent("5 tracks · 118–132 BPM");
    expect(tracks()).toEqual([
      "Basic Channel — Phylyps",
      "Kerri Chandler — Rain",
      "Moodymann — Shades of Jae",
      "Robert Hood — Minus",
      "Theo Parrish — Falling Up",
    ]);
  });

  it("opens an artist's tracks in folder order", async () => {
    const user = await openTracks({
      "/music/k/1.mp3": track({ artist: "Kiri Vale", title: "Three", folder: "Kiri Vale - Night" }),
      "/music/k/3.mp3": track({ artist: "Kiri Vale", title: "Two", folder: "Kiri Vale - Morning" }),
      "/music/k/2.mp3": track({ artist: "Kiri Vale", title: "One", folder: "Kiri Vale - Morning" }),
    });
    await user.click(within(artistList()).getByRole("option", { name: /^Kiri Vale/ }));
    expect(within(trackPane()).getByTitle("Artists › Kiri Vale")).toHaveTextContent("Artists › Kiri Vale");
    expect(tracks()).toEqual(["Kiri Vale — One", "Kiri Vale — Two", "Kiri Vale — Three"]);
  });

  it("shows each track's crate in place of its styles and follows unsaved moves", async () => {
    const user = await openTracks();
    const crate = () =>
      within(screen.getByRole("option", { name: "Moodymann — Shades of Jae" })).getByTitle(/›/);
    expect(screen.getByText("Crate", { selector: ".th" })).toBeInTheDocument();
    expect(screen.queryByText("Styles")).not.toBeInTheDocument();
    expect(crate()).toHaveAttribute("title", "Deep House › Soulful, Jazzy");
    expect(crate()).toHaveTextContent(/^Soulful, Jazzy$/);
    await user.keyboard("{Alt>}c{/Alt}{F6}");
    await user.type(
      within(screen.getByRole("dialog", { name: "Move track to" })).getByRole("combobox"),
      "minimal",
    );
    await user.keyboard("{ArrowDown}{Enter}{Alt>}a{/Alt}");
    expect(crate()).toHaveAttribute("title", "Techno › Minimal");
  });

  it("marks nothing and offers no Move, New or Remove", async () => {
    const user = await openTracks();
    await user.keyboard("x{Shift>}{ArrowDown}{/Shift}{Control>}a{/Control}");
    expect(trackPane()).not.toHaveTextContent(/marked|√/);
    expect(
      within(screen.getByRole("contentinfo", { name: "Function keys" }))
        .getAllByRole("button")
        .map((key) => key.textContent),
    ).toEqual(["1Help", "2Setup", "3What next", "4Crate", "5", "6", "7", "8", "9Save", "10Quit"]);
  });

  it("plays a track and queues the list in the order shown", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await openTracks();
    await user.keyboard("oo{Home}{Enter}");
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fb\.mp3/);
    await user.keyboard("n");
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fd\.mp3/);
  });

  it.each([
    [
      "every track, when the search came after it started",
      "oo{Home}{ArrowDown}{Enter}/rain{Escape}",
      ["Artist"],
      "b",
    ],
    ["only the tracks found, when it started from the search", "o/er{Enter}{Enter}", ["Title", "Title"], "d"],
  ])("plays on through %s in a new order", async (_label, keys, headings, next) => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await openTracks();
    await user.keyboard(keys);
    for (const heading of headings) {
      await user.click(screen.getByRole("button", { name: `Order by ${heading}` }));
    }
    await user.keyboard("n");
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(
      new RegExp(`path=%2Fmusic%2F${next}\\.mp3`),
    );
  });

  it("keeps the highlighted track when you come back", async () => {
    const user = await openTracks();
    await user.keyboard("{ArrowDown}{ArrowDown}{ArrowDown}");
    expect(highlighted()).toBe("Robert Hood — Minus");
    await user.keyboard("{Alt>}c{/Alt}{ArrowDown}");
    expect(highlighted()).toBe("Theo Parrish — Falling Up");
    await user.keyboard("{Alt>}a{/Alt}");
    expect(highlighted()).toBe("Robert Hood — Minus");
  });

  it("keeps the highlighted track when an update moves it down the list", async () => {
    const user = await openTracks();
    await user.keyboard("{ArrowDown}{ArrowDown}{ArrowDown}{Alt>}l{/Alt}");
    await screen.findByText("3,412");
    const base = library();
    server.use(
      http.get("/api/library", () =>
        HttpResponse.json({
          ...base,
          tracks: { "/music/0.mp3": track({ artist: "Aya Moss", title: "First" }), ...base.tracks },
        }),
      ),
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({ state: "done", steps: [pipelineStep("cluster", { state: "done" })] }),
        ),
      ),
    );
    await user.keyboard("{F5}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Library updated"));
    await user.keyboard("{Alt>}a{/Alt}");
    expect(tracks()[0]).toBe("Aya Moss — First");
    expect(highlighted()).toBe("Robert Hood — Minus");
  });

  it.each([
    ["Crates", "Filter:", "c"],
    ["Tracks", "Search:", "a"],
    ["Mixes", "Filter:", "m"],
  ])("labels the box on the %s tab %j", async (_tab, label, key) => {
    const user = await renderApp();
    await user.keyboard(`{Alt>}${key}{/Alt}`);
    expect(screen.getByLabelText(label)).toBe(document.getElementById("filter"));
  });

  it("searches every track as you type, and says when nothing matches", async () => {
    const user = await openTracks();
    await user.keyboard("/rain");
    expect(entries()).toEqual(["All tracks 1"]);
    expect(tracks()).toEqual(["Kerri Chandler — Rain"]);
    await user.keyboard("s");
    expect(entries()).toEqual(["All tracks 0"]);
    expect(trackPane()).toHaveTextContent("No tracks match that search.");
  });

  it("counts the rows a search shows out of the whole list", async () => {
    const user = await openTracks();
    const artists = screen.getByRole("region", { name: "Artists" });
    expect(within(artists).getByText("6 of 6")).toBeInTheDocument();
    await user.keyboard("/moody");
    expect(within(artists).getByText("2 of 6")).toBeInTheDocument();
  });

  it("says No tracks here in an empty crate after a search on Tracks", async () => {
    const user = await openTracks();
    await user.keyboard("/zzz{Escape}{Alt>}c{/Alt}{Tab}{Control>}a{/Control}{F6}");
    await user.type(
      within(screen.getByRole("dialog", { name: "Move 3 tracks to" })).getByRole("combobox"),
      "minimal",
    );
    await user.keyboard("{ArrowDown}{Enter}");
    expect(screen.getByText("No tracks here.")).toBeInTheDocument();
  });

  it("opens All tracks as you type, keeping the highlight while it matches, else going to row 1", async () => {
    const user = await openTracks();
    await user.click(within(artistList()).getByRole("option", { name: /^Robert Hood/ }));
    await user.keyboard("/o");
    expect(within(trackPane()).getByTitle("All tracks")).toBeInTheDocument();
    expect(tracks()).toEqual([
      "Moodymann — Shades of Jae",
      "Robert Hood — Minus",
      "Theo Parrish — Falling Up",
    ]);
    expect(highlighted()).toBe("Robert Hood — Minus");
    await user.keyboard(" a");
    expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Theo Parrish — Falling Up"]);
    expect(highlighted()).toBe("Moodymann — Shades of Jae");
  });

  it("leaves the search box with Esc, then clears the search with Esc, keeping the highlight", async () => {
    const user = await openTracks();
    await user.keyboard("/o{Enter}{ArrowDown}/{Escape}");
    expect(artistList()).toHaveFocus();
    expect(screen.getByLabelText("Search:")).toHaveValue("o");
    expect(tracks()).toHaveLength(3);
    await user.keyboard("{Escape}");
    expect(screen.getByLabelText("Search:")).toHaveValue("");
    expect(tracks()).toHaveLength(5);
    expect(highlighted()).toBe("Robert Hood — Minus");
  });

  it.each([
    ["G", "g"],
    ["Alt+C", "{Alt>}c{/Alt}"],
  ])("keeps the search, All tracks and the highlight after %s and Alt+A", async (_how, away) => {
    const user = await openTracks();
    await user.keyboard(`/o{Enter}{ArrowDown}${away}{Alt>}a{/Alt}`);
    expect(screen.getByLabelText("Search:")).toHaveValue("o");
    expect(within(trackPane()).getByTitle("All tracks")).toBeInTheDocument();
    expect(tracks()).toHaveLength(3);
    expect(highlighted()).toBe("Robert Hood — Minus");
  });

  it.each([
    ["plays the next search result with N", ""],
    ["queues only the search results again when O orders them", "ooo"],
    ["keeps the search results queued when O orders another tab", "/{Escape}{Escape}{Alt>}c{/Alt}o"],
  ])("%s", async (_, keys) => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await openTracks();
    await user.keyboard("/r{Enter}{Enter}");
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fc\.mp3/);
    await user.keyboard(`${keys}n`);
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fd\.mp3/);
  });

  it.each([
    ["⌘F from Crates", [0, 4], "{Alt>}c{/Alt}{Meta>}f{/Meta}"],
    ["Ctrl+F from Crates", [0, 4], "{Alt>}c{/Alt}{Control>}f{/Control}"],
    ["/", [4, 4], "/"],
    ["/ after ⌘F and Esc", [4, 4], "{Meta>}f{/Meta}{Escape}/"],
    ["⌘F in the search box", [0, 4], "/{Meta>}f{/Meta}"],
    ["Ctrl+F in the search box", [4, 4], "/{Control>}f{/Control}"],
  ])("goes to the search box with %s, its selection at %j", async (_how, selection, keys) => {
    const user = await openTracks();
    await user.keyboard(`/rain{Enter}${keys}`);
    const box = screen.getByLabelText<HTMLInputElement>("Search:");
    expect(screen.getByRole("button", { name: "Tracks" })).toHaveAttribute("aria-current", "page");
    expect(box).toHaveFocus();
    expect([box.selectionStart, box.selectionEnd]).toEqual(selection);
  });

  it("goes to the search box with ⌘F from the Welcome screen", async () => {
    const listed = signal();
    server.use(
      http.get("/api/setup", async () => {
        await listed.promise;
        return HttpResponse.json(setupStatus({ first_run: true }));
      }),
    );
    const user = await renderApp();
    listed.fire();
    await screen.findByRole("region", { name: "Welcome to Crate" });
    await user.keyboard("{Meta>}f{/Meta}");
    expect(screen.queryByRole("region", { name: "Welcome to Crate" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Search:")).toHaveFocus();
  });

  it.each([
    ["⌘F", "while What goes next is open", renderApp, "Crates", "{F3}", { metaKey: true }],
    ["Ctrl+F", "while What goes next is open", renderApp, "Crates", "{F3}", { ctrlKey: true }],
    ["Ctrl+F", "while you type in the filter", renderApp, "Crates", "/techno", { ctrlKey: true }],
    ["⌘F", "while you type in the Mixes filter", openMixes, "Mixes", "/house", { metaKey: true }],
    ["⌘F", "while a dialog is open", renderApp, "Crates", "?", { metaKey: true }],
  ])("leaves %s to the browser %s", async (_key, _when, open, tab, keys, modifier) => {
    const user = await open();
    await user.keyboard(keys);
    const focused = document.activeElement as HTMLElement;
    expect(await fireEvent.keyDown(focused, { key: "f", code: "KeyF", ...modifier })).toBe(true);
    expect(screen.getByRole("button", { name: tab })).toHaveAttribute("aria-current", "page");
    expect(focused).toHaveFocus();
  });

  it.each([
    ["Crates", "c"],
    ["Tempo", "t"],
    ["Roles", "r"],
    ["Runs", "u"],
  ])("points to the track search when the filter on %s matches nothing", async (name, key) => {
    const user = await renderApp();
    await user.keyboard(`{Alt>}${key}{/Alt}/zzz`);
    expect(screen.getByRole("listbox", { name })).toHaveTextContent(
      "Nothing matches that filter.⌘F searches every track.",
    );
    await user.keyboard("{Meta>}f{/Meta}");
    expect(screen.getByLabelText("Search:")).toHaveFocus();
  });

  it("says how to find tracks when the library has none", async () => {
    server.use(
      http.get("/api/library", () =>
        HttpResponse.json({ ...library(), vibes: [], mixes: [], roles: [], runs: [], tracks: {} }),
      ),
    );
    const user = await mountApp();
    await screen.findByRole("listbox", { name: "Crates" });
    await user.keyboard("{Alt>}a{/Alt}");
    expect(within(trackPane()).getByRole("paragraph")).toHaveTextContent(
      "No tracks yet. Press Alt+L and update the library.",
    );
    expect(artistList()).toHaveTextContent("Nothing here yet.");
  });

  it("numbers a list of a thousand tracks or more with four digits", async () => {
    const user = await renderLongCrate(1000);
    const listbox = () => screen.getByRole("listbox", { name: TRACK_LIST });
    const header = () =>
      screen.getByRole("button", { name: "Mark every track" }).parentElement as HTMLElement;
    const first = () => within(listbox()).getAllByRole("option")[0] as HTMLElement;
    expect(within(first()).getByText("0001")).toBeInTheDocument();
    expect(listbox().style.getPropertyValue("--number")).toBe("5ch");
    expect(header().style.getPropertyValue("--number")).toBe("5ch");
    await user.keyboard("{Alt>}a{/Alt}");
    expect(within(first()).getByText("0001")).toBeInTheDocument();
    await user.click(within(artistList()).getByRole("option", { name: /^Moodymann/ }));
    expect(within(first()).getByText("001")).toBeInTheDocument();
    expect(listbox().style.getPropertyValue("--number")).toBe("4ch");
  });

  it.each([
    ["G", "g"],
    ["G in the list of artists", "{Tab}g"],
    ["F4", "{F4}"],
  ])("opens the highlighted track's crate with %s, centred on the track", async (_how, keys) => {
    const user = await renderLongCrate(60);
    await user.click(within(list()).getByRole("option", { name: /Minimal/ }));
    await user.keyboard("{Alt>}a{/Alt}");
    await user.click(screen.getByRole("option", { name: "Artist 40 — Title 40" }));
    const scrolled = vi.spyOn(Element.prototype, "scrollTop", "set");
    await user.keyboard(keys);
    expect(screen.getByRole("button", { name: "Crates" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByTitle("Deep House › Soulful, Jazzy")).toBeInTheDocument();
    expect(highlighted()).toBe("Artist 40 — Title 40");
    expect(scrolled).toHaveBeenLastCalledWith(centred(39, window.innerHeight));
    expect(screen.getByRole("listbox", { name: TRACK_LIST })).toHaveFocus();
    await user.keyboard("{Alt>}a{/Alt}");
    expect(highlighted()).toBe("Artist 40 — Title 40");
  });

  it.each([
    ["Tracks", "a", "Basic Channel — Phylyps", "Techno › Minimal"],
    ["Tempo", "t", "Moodymann — Shades of Jae", "Deep House › Soulful, Jazzy"],
    ["Roles", "r", "Kerri Chandler — Rain", "Deep House › Soulful, Jazzy"],
    ["Runs", "u", "Moodymann — Shades of Jae", "Deep House › Soulful, Jazzy"],
  ])(
    "names the highlighted track's crate under the tracks on %s and opens it on a click",
    async (_tab, key, name, crate) => {
      const user = await renderApp();
      await user.keyboard(`{Alt>}${key}{/Alt}`);
      const shown = await screen.findByTitle("Open this crate (G)");
      expect(shown.parentElement).toHaveTextContent(`Crate ${crate}`);
      expect(shown.parentElement?.style.getPropertyValue("--crate")).toBe(`${crate.length}ch`);
      expect(highlighted()).toBe(name);
      await user.click(shown);
      expect(screen.getByRole("button", { name: "Crates" })).toHaveAttribute("aria-current", "page");
      expect(screen.getByTitle(crate)).toBeInTheDocument();
      expect(highlighted()).toBe(name);
      expect(screen.queryByTitle("Open this crate (G)")).not.toBeInTheDocument();
    },
  );

  it("dims F4 and ignores G for a track in no crate", async () => {
    const user = await openTracks({ "/music/z.mp3": track({ artist: "Zola Fenn", title: "Loose" }) });
    expect(screen.getByRole("button", { name: "4Crate" })).toBeEnabled();
    await user.keyboard("{End}");
    expect(highlighted()).toBe("Zola Fenn — Loose");
    expect(screen.getByRole("button", { name: "4Crate" })).toBeDisabled();
    expect(screen.queryByTitle("Open this crate (G)")).not.toBeInTheDocument();
    await user.keyboard("g{F4}");
    expect(screen.getByRole("button", { name: "Tracks" })).toHaveAttribute("aria-current", "page");
    expect(highlighted()).toBe("Zola Fenn — Loose");
  });

  it("does nothing with G on the Crates tab", async () => {
    const user = await renderApp();
    await user.keyboard("x{Tab}g");
    expect(screen.getByRole("region", { name: "Crate" })).toHaveTextContent("2 / 3 · 1 marked");
    expect(list()).toHaveFocus();
  });

  it("opens the crate a track was moved to before the move is saved", async () => {
    const user = await renderApp();
    await user.keyboard("{F6}");
    await user.type(
      within(screen.getByRole("dialog", { name: "Move track to" })).getByRole("combobox"),
      "minimal",
    );
    await user.keyboard("{ArrowDown}{Enter}{Alt>}a{/Alt}");
    await user.click(screen.getByRole("option", { name: "Moodymann — Shades of Jae" }));
    await user.keyboard("g");
    expect(screen.getByTitle("Techno › Minimal")).toBeInTheDocument();
    expect(highlighted()).toBe("Moodymann — Shades of Jae");
  });
});

group("what goes next", () => {
  it("follows a suggestion and saves the trail as a run under the name you type", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{F3}");
    const panel = await screen.findByRole("listbox", { name: "Suggestions" });
    await within(panel).findByRole("option", { name: "Kerri Chandler — Rain" });
    await user.keyboard("f");
    await waitFor(() =>
      expect(
        within(screen.getByLabelText("Your run so far"))
          .getAllByRole("button")
          .map((step) => step.textContent),
      ).toEqual(["1 Shades of Jae", "2 Rain"]),
    );
    await user.keyboard("s");
    const dialog = screen.getByRole("dialog", { name: "Save run" });
    expect(dialog).toHaveTextContent("2 tracks go into it, in the order you built them.");
    expect(within(dialog).getByLabelText("Name")).toHaveValue("Run from Shades of Jae");
    await user.keyboard("Sunrise{Enter}");
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]?.runs.at(-1)).toMatchObject({
      name: "Sunrise",
      tracks: ["/music/a.mp3", "/music/c.mp3"],
    });
    expect(screen.getByRole("button", { name: "Runs" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("status")).toHaveTextContent("Saved Sunrise");
  });

  it("keeps building the run when you cancel saving it", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{F3}");
    await within(await screen.findByRole("listbox", { name: "Suggestions" })).findByRole("option", {
      name: "Kerri Chandler — Rain",
    });
    await user.keyboard("f");
    const steps = () => within(screen.getByLabelText("Your run so far")).getAllByRole("button");
    await waitFor(() => expect(steps()).toHaveLength(2));
    await user.click(screen.getByRole("button", { name: "Save run…" }));
    await user.click(
      within(screen.getByRole("dialog", { name: "Save run" })).getByRole("button", { name: "Cancel" }),
    );
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(steps()).toHaveLength(2);
    await user.keyboard("t");
    expect(steps()).toHaveLength(1);
    expect(posted).toEqual([]);
  });

  it.each<[string, (user: User) => Promise<void>]>([
    [
      "the What goes next button",
      (user) => user.click(screen.getByRole("button", { name: "What goes next" })),
    ],
    ["W", (user) => user.keyboard("w")],
  ])("opens from %s", async (_label, press) => {
    const user = await renderApp();
    await press(user);
    expect(screen.getByLabelText("Your run so far")).toHaveTextContent(/1 Shades of Jae$/);
  });

  it("closes straight away with nothing added to the run", async () => {
    const user = await renderApp();
    await user.keyboard("{F3}");
    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "What goes next" })).not.toBeInTheDocument();
  });

  async function closeWithTwo(user: User): Promise<HTMLElement> {
    await user.keyboard("{F3}");
    await within(await screen.findByRole("listbox", { name: "Suggestions" })).findByRole("option", {
      name: "Kerri Chandler — Rain",
    });
    await user.click(screen.getByRole("button", { name: "Add to run ►" }));
    await waitFor(() =>
      expect(within(screen.getByLabelText("Your run so far")).getAllByRole("button")).toHaveLength(2),
    );
    await user.keyboard("{Escape}");
    const dialog = screen.getByRole("dialog", { name: "Close What goes next" });
    expect(dialog).toHaveTextContent("Save the 2 tracks in your run before closing?");
    return dialog;
  }

  it("asks before throwing away a run you've built", async () => {
    const user = await renderApp();
    await user.click(within(await closeWithTwo(user)).getByRole("button", { name: "Throw away" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "What goes next" })).not.toBeInTheDocument();
  });

  it("keeps building the run when you cancel closing", async () => {
    const user = await renderApp();
    await user.click(within(await closeWithTwo(user)).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(within(screen.getByLabelText("Your run so far")).getAllByRole("button")).toHaveLength(2);
  });

  it("saves the run from the question about closing", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await closeWithTwo(user);
    await user.keyboard("{Enter}");
    expect(screen.getByRole("dialog", { name: "Save run" })).toBeInTheDocument();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]?.runs.at(-1)?.tracks).toEqual(["/music/a.mp3", "/music/c.mp3"]);
    expect(screen.queryByRole("region", { name: "What goes next" })).not.toBeInTheDocument();
  });

  it("opens the saved run at its first track with nothing marked", async () => {
    const user = await renderApp();
    await user.keyboard("{Shift>}{ArrowDown}{/Shift}{F3}");
    const panel = await screen.findByRole("listbox", { name: "Suggestions" });
    await within(panel).findByRole("option", { name: "Kerri Chandler — Rain" });
    await user.keyboard("a");
    await waitFor(() =>
      expect(within(screen.getByLabelText("Your run so far")).getAllByRole("button")).toHaveLength(2),
    );
    await user.keyboard("s{Enter}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Saved Run from Falling Up"));
    expect(tracks()).toEqual(["Theo Parrish — Falling Up", "Kerri Chandler — Rain"]);
    expect(highlighted()).toBe("Theo Parrish — Falling Up");
    expect(screen.getByRole("region", { name: "Run" })).not.toHaveTextContent("marked");
  });

  it("keeps keys away from the run underneath", async () => {
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{F3}");
    await within(await screen.findByRole("listbox", { name: "Suggestions" })).findByRole("option", {
      name: "Kerri Chandler — Rain",
    });
    await user.keyboard("f");
    const steps = () => within(screen.getByLabelText("Your run so far")).getAllByRole("button");
    await waitFor(() => expect(steps()).toHaveLength(2));
    expect(screen.queryByRole("button", { name: "8Remove" })).not.toBeInTheDocument();
    await user.keyboard("{Delete}{Shift>}{ArrowDown}{/Shift}{F8}{F3}kr");
    expect(screen.getByRole("button", { name: "Runs" })).toHaveAttribute("aria-current", "page");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(steps()).toHaveLength(2);
    await user.keyboard("{Escape}");
    expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Kerri Chandler — Rain"]);
    expect(screen.getByRole("region", { name: "Run" })).not.toHaveTextContent("marked");
  });

  it.each<[string, (user: User) => Promise<void>]>([
    ["Space", (user) => user.keyboard(" ")],
    ["n", (user) => user.keyboard("n")],
    ["p", (user) => user.keyboard("p")],
    ["The Deck's play button", (user) => user.click(within(deck()).getByRole("button", { name: "Play" }))],
    ["The Deck's next button", (user) => user.click(within(deck()).getByRole("button", { name: "Next" }))],
  ])("%s starts the suggestions, not the crate underneath, when nothing is loaded", async (_label, press) => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{ArrowDown}{F3}");
    const panel = await screen.findByRole("listbox", { name: "Suggestions" });
    await within(panel).findByRole("option", { name: "Kerri Chandler — Rain" });
    await user.keyboard("{ArrowDown}");
    await press(user);
    expect(play).toHaveBeenCalledTimes(1);
    expect((play.mock.contexts[0] as HTMLAudioElement).src).toMatch(/path=%2Fmusic%2Fc\.mp3/);
    expect(within(panel).getByRole("option", { selected: true })).toHaveAccessibleName(
      "Kerri Chandler — Rain",
    );
    await user.keyboard("{Escape}");
    expect(highlighted()).toBe("Theo Parrish — Falling Up");
  });

  it("explains how suggestions are picked, labels your run and names each step on hover", async () => {
    const user = await renderApp();
    await user.keyboard("{F3}");
    const panel = screen.getByRole("region", { name: "What goes next" });
    expect(panel).toHaveTextContent(
      "Within ±6% pitch and a compatible key. → adds the highlighted track to your run.",
    );
    expect(screen.getByLabelText("Your run so far")).toHaveTextContent(/^Your run: ?1 Shades of Jae$/);
    await within(await screen.findByRole("listbox", { name: "Suggestions" })).findByRole("option", {
      name: "Kerri Chandler — Rain",
    });
    await user.keyboard("a");
    const steps = () => within(screen.getByLabelText("Your run so far")).getAllByRole("button");
    await waitFor(() => expect(steps()).toHaveLength(2));
    expect(panel).toHaveTextContent(
      "Within ±6% pitch and a compatible key. → adds, ← takes off, S saves the run.",
    );
    expect(steps().map((step) => step.title)).toEqual([
      "Back to Moodymann — Shades of Jae",
      "Kerri Chandler — Rain",
    ]);
  });

  it("leaves the run so far out of what goes next", async () => {
    const asked: string[][] = [];
    server.use(
      http.get("/api/next", ({ request }) => {
        const query = new URL(request.url).searchParams;
        asked.push(query.getAll("run"));
        return HttpResponse.json({ path: query.get("path"), suggestions: suggestions() });
      }),
    );
    const user = await renderApp();
    await user.keyboard("{F3}");
    await within(await screen.findByRole("listbox", { name: "Suggestions" })).findByRole("option", {
      name: "Kerri Chandler — Rain",
    });
    await user.keyboard("f");
    await waitFor(() => expect(asked).toHaveLength(2));
    expect(asked).toEqual([["/music/a.mp3"], ["/music/a.mp3", "/music/c.mp3"]]);
  });

  it("shows each suggestion's score, tempo, key, styles and folder", async () => {
    server.use(
      http.get("/api/next", () =>
        HttpResponse.json({
          path: "/music/c.mp3",
          suggestions: [
            { path: "/music/a.mp3", score: 0.8, sound: 0.76, key: "−1 key", tempo: "−4.7%", energy: "drops" },
          ],
        }),
      ),
    );
    const user = await renderApp();
    await user.keyboard("{End}{F3}");
    const panel = within(screen.getByRole("region", { name: "What goes next" }));
    const row = await panel.findByRole("option", { name: "Moodymann — Shades of Jae" });
    expect(row).toHaveTextContent(/Shades of Jae\s*118\.2\s*8A\s*0\.80\s*76%\s*−1 key\s*−4\.7%\s*drops/);
    expect(row).toHaveAttribute("title", "Moodymann — Shades of Jae\nFolder: Tunes");
    expect(panel.getByText("Styles").parentElement).toHaveTextContent(
      /Folder Tunes Styles Deep House\s*Soul Family House/,
    );
    expect(panel.getByTitle("From Discogs")).toHaveTextContent("Deep House");
    expect(panel.getByTitle("Heard in the audio")).toHaveTextContent("Soul");
  });

  it("keeps the run you're building while you look at another tab", async () => {
    const user = await renderApp();
    await user.keyboard("{F3}");
    await within(await screen.findByRole("listbox", { name: "Suggestions" })).findByRole("option", {
      name: "Kerri Chandler — Rain",
    });
    await user.keyboard("f");
    const steps = () => within(screen.getByLabelText("Your run so far")).getAllByRole("button");
    await waitFor(() => expect(steps()).toHaveLength(2));
    await user.keyboard("{Alt>}m{/Alt}");
    await screen.findByRole("listbox", { name: "Tracks in this mix" });
    expect(screen.getByRole("button", { name: "5Mix" })).toBeEnabled();
    await user.keyboard("{Alt>}l{/Alt}");
    expect(await screen.findByRole("button", { name: "5Update" })).toBeEnabled();
    await user.keyboard("{Alt>}c{/Alt}");
    expect(steps().map((step) => step.textContent)).toEqual(["1 Shades of Jae", "2 Rain"]);
    expect(screen.getByRole("button", { name: "5" })).toBeDisabled();
  });
});

group("adding to a saved run", () => {
  const steps = () =>
    within(screen.getByLabelText("Your run so far"))
      .getAllByRole("button")
      .map((step) => step.textContent);

  async function extendFrom(user: User, keys: string): Promise<void> {
    await user.keyboard(`{Alt>}u{/Alt}${keys}{F3}`);
    await within(await screen.findByRole("listbox", { name: "Suggestions" })).findByRole("option", {
      name: "Theo Parrish — Falling Up",
    });
  }

  it("shows the run from the highlighted track and leaves the whole run out of the suggestions", async () => {
    const asked: string[][] = [];
    server.use(
      http.get("/api/next", ({ request }) => {
        const query = new URL(request.url).searchParams;
        asked.push(query.getAll("run"));
        return HttpResponse.json({ path: query.get("path"), suggestions: suggestions() });
      }),
    );
    const user = await renderApp();
    await extendFrom(user, "");
    const panel = screen.getByRole("region", { name: "What goes next" });
    expect(screen.getByLabelText("Your run so far")).toHaveTextContent(
      /^Run from Shades of Jae: ?1 Shades of Jae ?► ?then 1 more$/,
    );
    expect(panel).toHaveTextContent("Picks go in after track 1. → adds, ← takes off, S saves to the run.");
    expect(asked).toEqual([["/music/a.mp3", "/music/c.mp3"]]);
    expect(screen.getByRole("button", { name: "◄ Take off" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Save to run" })).toBeDisabled();
  });

  it("puts what you pick after the highlighted track and saves it into the run", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await extendFrom(user, "x{ArrowUp}");
    await user.keyboard("{ArrowDown}a");
    await waitFor(() => expect(steps()).toEqual(["1 Shades of Jae", "2 Falling Up"]));
    await user.keyboard("t");
    await waitFor(() => expect(steps()).toEqual(["1 Shades of Jae"]));
    await user.keyboard("t");
    expect(steps()).toEqual(["1 Shades of Jae"]);
    await within(screen.getByRole("listbox", { name: "Suggestions" })).findByRole("option", {
      name: "Theo Parrish — Falling Up",
    });
    await user.keyboard("{ArrowDown}as");
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]?.runs).toEqual([
      expect.objectContaining({ id: "run-1", tracks: ["/music/a.mp3", "/music/b.mp3", "/music/c.mp3"] }),
    ]);
    expect(screen.queryByRole("region", { name: "What goes next" })).not.toBeInTheDocument();
    expect(tracks()).toEqual([
      "Moodymann — Shades of Jae",
      "Theo Parrish — Falling Up",
      "Kerri Chandler — Rain",
    ]);
    expect(highlighted()).toBe("Theo Parrish — Falling Up");
    expect(screen.getByRole("region", { name: "Run" })).not.toHaveTextContent("marked");
    expect(screen.getByRole("status")).toHaveTextContent(
      "Added 1 track to Run from Shades of Jae · F7 undoes it",
    );
    await user.keyboard("{F7}");
    await waitFor(() => expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Kerri Chandler — Rain"]));
  });

  it("closes straight away with nothing picked", async () => {
    const user = await renderApp();
    await extendFrom(user, "");
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "What goes next" })).not.toBeInTheDocument();
  });

  it("asks before throwing away what you picked, and can save it into the run", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await extendFrom(user, "{ArrowDown}");
    await user.keyboard("{ArrowDown}a");
    await waitFor(() => expect(steps()).toEqual(["2 Rain", "3 Falling Up"]));
    await user.keyboard("{Escape}");
    const dialog = screen.getByRole("dialog", { name: "Close What goes next" });
    expect(dialog).toHaveTextContent("Add the 1 track you picked to Run from Shades of Jae before closing?");
    await user.click(within(dialog).getByRole("button", { name: "Save to run" }));
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]?.runs[0]?.tracks).toEqual(["/music/a.mp3", "/music/c.mp3", "/music/b.mp3"]);
  });
});

group("runs", () => {
  it("says how tempo playlists are rebuilt and how runs are reordered", async () => {
    const user = await renderApp();
    await user.keyboard("{Alt>}t{/Alt}");
    expect(screen.getByTitle("Tempo › 120–123 BPM")).toBeInTheDocument();
    expect(screen.getByText(/^Rebuilt from BPM/)).toBeInTheDocument();
    await user.keyboard("{Alt>}u{/Alt}");
    expect(
      screen.getByText(reads("Alt+↑ and Alt+↓ move tracks. Changes save at once; F7 undoes.")),
    ).toBeInTheDocument();
  });

  it("says what a run is and how to build one when there are none", async () => {
    server.use(http.get("/api/library", () => HttpResponse.json({ ...library(), runs: [] })));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}");
    expect(
      within(screen.getByRole("region", { name: "Run" }))
        .getAllByRole("paragraph")
        .map((line) => line.textContent),
    ).toEqual([
      "No runs yet. A run is tracks in the order you'll play them.",
      "Press F3 on a track in Crates, or mark tracks and press U.",
    ]);
  });

  it("builds and saves a run with the keys the empty Runs tab gives", async () => {
    server.use(http.get("/api/library", () => HttpResponse.json({ ...library(), runs: [] })));
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{Alt>}c{/Alt}{F3}");
    const panel = within(await screen.findByRole("listbox", { name: "Suggestions" }));
    await panel.findByRole("option", { name: "Kerri Chandler — Rain" });
    const steps = () => within(screen.getByLabelText("Your run so far")).getAllByRole("button");
    await user.keyboard("{ArrowRight}");
    await waitFor(() => expect(steps()).toHaveLength(2));
    await user.keyboard("{ArrowLeft}");
    await waitFor(() => expect(steps()).toHaveLength(1));
    await panel.findByRole("option", { name: "Kerri Chandler — Rain" });
    await user.keyboard("{ArrowRight}");
    await waitFor(() => expect(steps()).toHaveLength(2));
    await user.keyboard("s{Enter}");
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]?.runs).toEqual([expect.objectContaining({ tracks: ["/music/a.mp3", "/music/c.mp3"] })]);
    expect(screen.getByRole("button", { name: "Runs" })).toHaveAttribute("aria-current", "page");
  });

  it("lists the keys for building a run in Help", async () => {
    const user = await renderApp();
    await user.keyboard("?");
    const help = within(screen.getByRole("dialog", { name: "Help" }));
    const rows = (heading: string) =>
      [...(help.getByText(heading).nextElementSibling?.children ?? [])].map((cell) => cell.textContent);
    expect(rows("Building runs")).toEqual([
      "F3  →  W",
      "What goes next after this track",
      "→  A",
      "Add the track to your run",
      "←  T  Backspace",
      "Take the last track off",
      "S",
      "Save the run, or save into the run you started from",
      "Esc",
      "Close, asking first if the run isn't saved",
      "U",
      "Add marked tracks to a run",
    ]);
    expect(rows("Listening")).not.toContain("What goes next after this track");
  });

  it("marks tracks in runs but not in tempo playlists", async () => {
    const user = await renderApp();
    await user.keyboard("{Alt>}t{/Alt}");
    const row = (name: string) =>
      within(screen.getByRole("listbox", { name: "Tracks" })).getByRole("option", { name });
    await user.keyboard("[ControlLeft>]");
    await user.click(row("Moodymann — Shades of Jae"));
    await user.keyboard("[/ControlLeft][ShiftLeft>]");
    await user.click(row("Theo Parrish — Falling Up"));
    await user.keyboard("[/ShiftLeft]");
    expect(highlighted()).toBe("Theo Parrish — Falling Up");
    expect(row("Moodymann — Shades of Jae")).not.toHaveTextContent("√");
    expect(row("Theo Parrish — Falling Up")).not.toHaveTextContent("√");
    await user.keyboard("{Alt>}u{/Alt}x");
    expect(row("Moodymann — Shades of Jae")).toHaveTextContent("√");
    await user.keyboard("{Control>}a{/Control}");
    expect(screen.getByRole("region", { name: "Run" })).toHaveTextContent("2 marked");
  });

  it("renames a run and saves it straight away", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{F4}");
    const name = within(screen.getByRole("dialog", { name: "Rename run" })).getByLabelText("Name");
    expect(name).toHaveValue("Run from Shades of Jae");
    await user.keyboard("Sunrise{Enter}");
    await waitFor(() =>
      expect(posted[0]?.runs).toEqual([expect.objectContaining({ id: "run-1", name: "Sunrise" })]),
    );
  });

  it("asks before taking the last track out of a run, which deletes it", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{Delete}");
    await waitFor(() => expect(posted[0]?.runs[0]?.tracks).toEqual(["/music/c.mp3"]));
    await user.keyboard("{Delete}");
    const dialog = screen.getByRole("dialog", { name: "Take out" });
    expect(dialog).toHaveTextContent(
      "Taking out its last track deletes Run from Shades of Jae. F7 puts it back. Take it out?",
    );
    await user.keyboard("{Escape}");
    expect(tracks()).toEqual(["Kerri Chandler — Rain"]);
    expect(posted).toHaveLength(1);
    await user.click(
      within(screen.getByRole("listbox", { name: "Tracks" })).getByRole("button", {
        name: "Take out of this run",
      }),
    );
    await user.click(
      within(screen.getByRole("dialog", { name: "Take out" })).getByRole("button", { name: "Delete run" }),
    );
    await waitFor(() => expect(posted[1]).toEqual({ runs: [], deleted: ["run-1"] }));
    expect(screen.getByRole("status")).toHaveTextContent("Deleted Run from Shades of Jae · F7 undoes it");
    expect(screen.getByText(/No runs yet/)).toBeInTheDocument();
  });

  it("puts tracks taken out of a run back with F7, even once the run is gone", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}");
    const undo = () => screen.getByRole("button", { name: "7Undo" });
    expect(undo()).toBeDisabled();
    await user.keyboard("{Delete}");
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(screen.getByRole("status")).toHaveTextContent(
      "Took 1 track out of Run from Shades of Jae · F7 undoes it",
    );
    await user.keyboard("{Delete}{Enter}");
    await waitFor(() => expect(posted).toHaveLength(2));
    await user.keyboard("{F7}");
    await waitFor(() =>
      expect(posted[2]).toEqual({
        runs: [{ id: "run-1", name: "Run from Shades of Jae", tracks: ["/music/c.mp3"] }],
        deleted: [],
      }),
    );
    expect(tracks()).toEqual(["Kerri Chandler — Rain"]);
    await user.keyboard("{Meta>}z{/Meta}");
    await waitFor(() => expect(posted[3]?.runs[0]?.tracks).toEqual(["/music/a.mp3", "/music/c.mp3"]));
    expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Kerri Chandler — Rain"]);
    expect(screen.getByRole("status")).toHaveTextContent("Undid the last change to Run from Shades of Jae");
    expect(undo()).toBeDisabled();
  });

  it.each(["{F7}", "{Meta>}z{/Meta}", "{Control>}z{/Control}"])(
    "undoes the last change to a run with %s",
    async (key) => {
      const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
        saved: body.runs.length,
        runs: body.runs,
      }));
      const user = await renderApp();
      await user.keyboard("{Alt>}u{/Alt}{Delete}");
      await waitFor(() => expect(posted).toHaveLength(1));
      await user.keyboard(key);
      await waitFor(() => expect(posted[1]?.runs[0]?.tracks).toEqual(["/music/a.mp3", "/music/c.mp3"]));
      expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Kerri Chandler — Rain"]);
    },
  );

  it("forgets what it could undo in a run once you delete the run", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{Delete}");
    await waitFor(() => expect(posted).toHaveLength(1));
    await user.keyboard("d{Enter}");
    await waitFor(() => expect(posted).toHaveLength(2));
    await user.keyboard("{F7}{Control>}z{/Control}");
    expect(posted).toHaveLength(2);
    expect(screen.getByText(/No runs yet/)).toBeInTheDocument();
  });

  it("moves the marked tracks, or the highlighted one, up and down a run", async () => {
    const run: Playlist = {
      id: "run-1",
      name: "Friday opener",
      folder: "Runs",
      description: "",
      tracks: ["/music/a.mp3", "/music/b.mp3", "/music/c.mp3"],
    };
    server.use(http.get("/api/library", () => HttpResponse.json({ ...library(), runs: [run] })));
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{ArrowDown}{Alt>}{ArrowUp}{/Alt}");
    await waitFor(() =>
      expect(posted[0]?.runs[0]?.tracks).toEqual(["/music/b.mp3", "/music/a.mp3", "/music/c.mp3"]),
    );
    expect(highlighted()).toBe("Theo Parrish — Falling Up");
    expect(screen.getByRole("status")).toHaveTextContent("Moved 1 track up in Friday opener · F7 undoes it");
    await user.keyboard("{Alt>}{ArrowUp}{/Alt}");
    expect(posted).toHaveLength(1);
    await user.keyboard("x{Alt>}{ArrowDown}{ArrowDown}{/Alt}");
    await waitFor(() => expect(posted).toHaveLength(3));
    expect(tracks()).toEqual([
      "Moodymann — Shades of Jae",
      "Kerri Chandler — Rain",
      "Theo Parrish — Falling Up",
    ]);
    await user.keyboard("{F7}");
    await waitFor(() =>
      expect(posted[3]?.runs[0]?.tracks).toEqual(["/music/a.mp3", "/music/b.mp3", "/music/c.mp3"]),
    );
  });

  it("saves quick moves in a run one after another, so the last move is the one kept", async () => {
    const run: Playlist = {
      id: "run-1",
      name: "Friday opener",
      folder: "Runs",
      description: "",
      tracks: ["/music/a.mp3", "/music/b.mp3", "/music/c.mp3"],
    };
    const first = signal();
    const posted: SavedRuns[] = [];
    server.use(
      http.get("/api/library", () => HttpResponse.json({ ...library(), runs: [run] })),
      http.post("/api/runs", async ({ request }) => {
        const body = (await request.json()) as SavedRuns;
        posted.push(body);
        if (posted.length === 1) {
          await first.promise;
        }
        return HttpResponse.json({ saved: body.runs.length, runs: body.runs });
      }),
    );
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{Alt>}{ArrowDown}{ArrowDown}{/Alt}");
    await waitFor(() => expect(posted).toHaveLength(1));
    await expect(waitFor(() => expect(posted).toHaveLength(2), { timeout: 200 })).rejects.toThrow();
    first.fire();
    await waitFor(() =>
      expect(posted[1]?.runs[0]?.tracks).toEqual(["/music/b.mp3", "/music/c.mp3", "/music/a.mp3"]),
    );
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Moved 1 track down in Friday opener"),
    );
    expect(tracks()).toEqual([
      "Theo Parrish — Falling Up",
      "Kerri Chandler — Rain",
      "Moodymann — Shades of Jae",
    ]);
    expect(posted).toHaveLength(2);
  });

  it("adds the marked tracks to a run you pick with U, and leaves out the ones already in it", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("xx{ArrowUp}{ArrowUp}u");
    const dialog = within(screen.getByRole("dialog", { name: "Add 2 tracks to" }));
    expect(dialog.getAllByRole("option").map((option) => option.textContent?.trim())).toEqual([
      "+ New run…",
      expect.stringMatching(/^Runs ›\s*Run from Shades of Jae\s*2$/),
    ]);
    await user.keyboard("{ArrowDown}{Enter}");
    await waitFor(() =>
      expect(posted[0]?.runs[0]?.tracks).toEqual(["/music/a.mp3", "/music/c.mp3", "/music/b.mp3"]),
    );
    expect(screen.getByRole("status")).toHaveTextContent("Added 1 track to Run from Shades of Jae");
    expect(screen.getByRole("button", { name: "Crates" })).toHaveAttribute("aria-current", "page");
    await user.keyboard("u{ArrowDown}{Enter}");
    expect(screen.getByRole("status")).toHaveTextContent("Run from Shades of Jae already has this track");
    expect(posted).toHaveLength(1);
  });

  it("adds a run's track to another run and keeps the first one open", async () => {
    const runs: Playlist[] = [
      {
        id: "run-1",
        name: "Early",
        folder: "Runs",
        description: "",
        tracks: ["/music/a.mp3", "/music/b.mp3"],
      },
      { id: "run-2", name: "Late", folder: "Runs", description: "", tracks: ["/music/c.mp3"] },
    ];
    server.use(http.get("/api/library", () => HttpResponse.json({ ...library(), runs })));
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{ArrowDown}u");
    const dialog = within(screen.getByRole("dialog", { name: "Add track to" }));
    expect(dialog.getAllByRole("option").map((option) => option.textContent?.trim())).toEqual([
      "+ New run…",
      expect.stringMatching(/^Runs ›\s*Late\s*1$/),
    ]);
    await user.keyboard("{ArrowDown}{Enter}");
    await waitFor(() => expect(posted[0]?.runs[1]?.tracks).toEqual(["/music/c.mp3", "/music/b.mp3"]));
    expect(screen.getByRole("status")).toHaveTextContent("Added 1 track to Late · F7 undoes it");
    expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Theo Parrish — Falling Up"]);
    await user.keyboard("{F7}");
    await waitFor(() => expect(posted[1]?.runs[1]?.tracks).toEqual(["/music/c.mp3"]));
  });

  it("makes a new run from the marked tracks with U", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{ArrowDown}u{Enter}");
    const name = within(screen.getByRole("dialog", { name: "New run" })).getByLabelText("Name");
    expect(name).toHaveValue("Run from Falling Up");
    await user.keyboard("Late{Enter}");
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]?.runs.map(({ name, tracks }) => ({ name, tracks }))).toEqual([
      { name: "Run from Shades of Jae", tracks: ["/music/a.mp3", "/music/c.mp3"] },
      { name: "Late", tracks: ["/music/b.mp3"] },
    ]);
    expect(screen.getByRole("button", { name: "Runs" })).toHaveAttribute("aria-current", "page");
    expect(tracks()).toEqual(["Theo Parrish — Falling Up"]);
  });

  it("lists run tracks that have left the library so they can be taken out", async () => {
    const run: Playlist = {
      id: "run-1",
      name: "Run from Shades of Jae",
      folder: "Runs",
      description: "",
      tracks: ["/music/a.mp3", "/music/Gone.flac", "/music/c.mp3"],
    };
    server.use(http.get("/api/library", () => HttpResponse.json({ ...library(), runs: [run] })));
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{ArrowDown}");
    expect(highlighted()).toBe("Gone.flac (not in your library)");
    expect(screen.getByRole("region", { name: "Run" })).toHaveTextContent(
      "3 tracks, in the order you built them",
    );
    await user.keyboard("{Delete}");
    await waitFor(() => expect(posted[0]?.runs[0]?.tracks).toEqual(["/music/a.mp3", "/music/c.mp3"]));
  });

  it("can't audition a run whose tracks have all left the library", async () => {
    const run: Playlist = {
      id: "run-1",
      name: "Run from Gone",
      folder: "Runs",
      description: "",
      tracks: ["/music/Gone.flac"],
    };
    server.use(http.get("/api/library", () => HttpResponse.json({ ...library(), runs: [run] })));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}");
    expect(highlighted()).toBe("Gone.flac (not in your library)");
    expect(screen.getByRole("button", { name: "Audition" })).toBeDisabled();
    for (const name of ["Previous", "Play", "Next"]) {
      expect(within(deck()).getByRole("button", { name })).toBeDisabled();
    }
  });

  it("takes out only the track whose ✕ you click", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}");
    const row = (name: string) =>
      within(screen.getByRole("listbox", { name: "Tracks" })).getByRole("option", { name });
    await user.click(within(row("Moodymann — Shades of Jae")).getByRole("button", { name: "Mark" }));
    await user.click(
      within(row("Kerri Chandler — Rain")).getByRole("button", { name: "Take out of this run" }),
    );
    await waitFor(() => expect(posted[0]?.runs[0]?.tracks).toEqual(["/music/a.mp3"]));
    expect(row("Moodymann — Shades of Jae")).toHaveTextContent("√");
  });

  it("says what the run buttons do on hover", async () => {
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}");
    expect(screen.getByRole("button", { name: "Make a mix from this run" })).toHaveAttribute(
      "title",
      "Render this run as one DJ mix, in this order (K)",
    );
    expect(
      within(screen.getByRole("listbox", { name: "Tracks" })).getAllByRole("button", {
        name: "Take out of this run",
      })[0],
    ).toHaveAttribute("title", "Take out of this run");
  });

  it("keeps saying runs aren't saved until F9 gets them through", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    server.use(
      http.post("/api/runs", () => HttpResponse.json({ error: "disk full" }, { status: 500 }), {
        once: true,
      }),
    );
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{Delete}");
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Couldn't save your runs: disk full"),
    );
    vi.advanceTimersByTime(6000);
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Runs not saved · F9 tries again"),
    );
    await user.keyboard("{Alt>}c{/Alt}{F9}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Saved your runs"));
    expect(posted).toEqual([{ runs: [expect.objectContaining({ tracks: ["/music/c.mp3"] })], deleted: [] }]);
    vi.advanceTimersByTime(6000);
    await waitFor(() => expect(screen.queryByRole("status")).not.toBeInTheDocument());
  });

  it("keeps a run that didn't save through a library update, so F9 saves your copy", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    server.use(
      http.post("/api/runs", () => HttpResponse.json({ error: "disk full" }, { status: 500 }), {
        once: true,
      }),
    );
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{Delete}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Couldn't save your runs"));
    await user.keyboard("{Alt>}l{/Alt}");
    await screen.findByText("3,412");
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "done",
            steps: [pipelineStep("cluster", { state: "done", summary: "Built 38 crates" })],
          }),
        ),
      ),
    );
    await user.keyboard("{F5}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Library updated"));
    await user.keyboard("{Alt>}u{/Alt}");
    expect(tracks()).toEqual(["Kerri Chandler — Rain"]);
    await user.keyboard("{F9}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Saved your runs"));
    expect(posted).toEqual([{ runs: [expect.objectContaining({ tracks: ["/music/c.mp3"] })], deleted: [] }]);
  });
});

async function openMixes() {
  const user = await renderApp();
  await user.keyboard("{Alt>}m{/Alt}");
  await screen.findByRole("listbox", { name: "Tracks in this mix" });
  return user;
}

function mixList(): HTMLElement {
  return screen.getByRole("listbox", { name: "Mixes" });
}

const SUNDAY: MixSummary = {
  id: "20261215-2000-sunday",
  name: "Sunday",
  created: "2026-12-15T20:00:00",
  seconds: 4200,
  tracks: 2,
  clipped: false,
  file: "mix.mp3",
};

group("mixes", () => {
  it("lists mixes by month and opens the newest", async () => {
    await openMixes();
    expect(screen.getByText("■ December 2026")).toBeInTheDocument();
    expect(screen.getByText("■ November 2026")).toBeInTheDocument();
    expect(within(mixList()).getByRole("option", { name: /House journey/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(
      within(screen.getByRole("listbox", { name: "Tracks in this mix" }))
        .getAllByRole("option")
        .map((row) => row.getAttribute("aria-label")),
    ).toEqual(["Moodymann — Shades of Jae", "Kerri Chandler — Rain"]);
    expect(
      screen.getByText(
        "15 Dec, 05:56 · 8 min · 2 tracks · House · journey arc · −14.2 LUFS · peak −0.9 dBTP",
      ),
    ).toBeInTheDocument();
    const handover = screen.getByText(/bass swap, 16 bars/);
    expect(handover).toHaveTextContent(/16 bars\s*A's outro starts after the swap$/);
    expect(handover).not.toHaveTextContent(/good|fair|poor/);
  });

  it("gives the arc of a mix made from a saved run", async () => {
    const mix = mixDocument();
    server.use(
      http.get("/api/mixes/:id", () =>
        HttpResponse.json({ ...mix, options: { ...mix.options, family: null, run: "run-1", arc: "peak" } }),
      ),
    );
    await openMixes();
    expect(
      screen.getByText(
        "15 Dec, 05:56 · 8 min · 2 tracks · from a saved run · peak arc · −14.2 LUFS · peak −0.9 dBTP",
      ),
    ).toBeInTheDocument();
  });

  it("says on each row when the mix was made, with its length and tracks on hover", async () => {
    await openMixes();
    const house = within(mixList()).getByRole("option", { name: /House journey/ });
    expect(house).toHaveTextContent(/House journey.*15 Dec, 05:56\s*61m/);
    expect(house).toHaveAttribute("title", "House journey\n15 Dec, 05:56 · 61 min · 2 tracks");
    expect(within(mixList()).getByRole("option", { name: /Techno peak/ })).toHaveTextContent(
      /Techno peak.*2 Nov, 21:00\s*30m/,
    );
  });

  it("rounds the mix's times to the second, as its tracklist does", async () => {
    const mix = mixDocument();
    server.use(
      http.get("/api/mixes/:id", () =>
        HttpResponse.json({
          ...mix,
          tracks: mix.tracks.map((track, index) => (index === 1 ? { ...track, start: 245.6 } : track)),
          transitions: mix.transitions.map((transition) => ({ ...transition, origin: 229.5 })),
        }),
      ),
    );
    await openMixes();
    expect(screen.getByRole("option", { name: "Kerri Chandler — Rain" })).toHaveTextContent("04:06");
    expect(screen.getByTitle("Jump to this transition")).toHaveTextContent("03:50");
  });

  it("names each track and transition on the timeline and shades the blends", async () => {
    await openMixes();
    const timeline = screen.getByRole("slider", { name: "Mix timeline" });
    const first = within(timeline).getByTitle(/^1\. Moodymann/);
    expect(first).toHaveAttribute("title", "1. Moodymann — Shades of Jae\n00:00 – 04:20");
    expect(first).toHaveTextContent(/^█+▒▒▒$/);
    const second = within(timeline).getByTitle(/^2\. Kerri Chandler/);
    expect(second).toHaveAttribute("title", "2. Kerri Chandler — Rain\n03:50 – 08:00");
    expect(second).toHaveTextContent(/^▒▒▒█+$/);
    expect(within(timeline).getByTitle(/^Shades of Jae → Rain/)).toHaveAttribute(
      "title",
      "Shades of Jae → Rain\nbass swap, 16 bars\n03:50 – 04:20\nA's outro starts after the swap",
    );
  });

  it.each([
    [[], false],
    [["bassline drops out for 7 bars after the swap"], true],
  ])("colours a transition's mark only when the check noted something: %j", async (notes, noted) => {
    const mix = mixDocument();
    server.use(
      http.get("/api/mixes/:id", () =>
        HttpResponse.json({
          ...mix,
          transitions: mix.transitions.map((transition) => ({
            ...transition,
            check: transition.check && { ...transition.check, notes },
          })),
        }),
      ),
    );
    await openMixes();
    const timeline = screen.getByRole("slider", { name: "Mix timeline" });
    const mark = within(timeline).getByTitle(/^Shades of Jae → Rain/);
    expect(mark.classList.contains("noted")).toBe(noted);
    expect(mark.title).not.toMatch(/good|fair|poor/);
  });

  it("warns when a mix may clip, and grades nothing else", async () => {
    server.use(
      http.get("/api/mixes", () =>
        HttpResponse.json(mixSummaries().map((mix, index) => ({ ...mix, clipped: index === 0 }))),
      ),
      http.get("/api/mixes/:id", () => HttpResponse.json({ ...mixDocument(), clipped: true })),
    );
    await openMixes();
    const house = within(mixList()).getByRole("option", { name: /House journey/ });
    expect(within(house).getByTitle("Peaks above −0.5 dBTP, so it may clip")).toHaveTextContent("!");
    expect(screen.getByText("[may clip]")).toHaveAttribute("title", "Peaks above −0.5 dBTP, so it may clip");
  });

  it("shows no flag on a mix that peaks within limits", async () => {
    await openMixes();
    const house = within(mixList()).getByRole("option", { name: /House journey/ });
    expect(house.querySelector(".badge")).not.toBeInTheDocument();
    expect(house.lastElementChild).toHaveClass("count");
    expect(screen.queryByText("[may clip]")).not.toBeInTheDocument();
    expect(screen.queryByText(/^\[(good|fair|poor)\]$/)).not.toBeInTheDocument();
  });

  it("draws the timeline of a mix that was only planned, without offering to play it", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    server.use(
      http.get("/api/mixes/20261102-2100-techno-peak", () =>
        HttpResponse.json({
          ...mixDocument(),
          id: "20261102-2100-techno-peak",
          name: "Techno peak",
          file: null,
          report: null,
        }),
      ),
    );
    const user = await openMixes();
    await user.click(within(mixList()).getByRole("option", { name: /Techno peak/ }));
    const plan = await screen.findByRole("img", { name: "Mix timeline" });
    expect(within(plan).getByTitle(/^2\. Kerri Chandler/)).toHaveTextContent(/^▒▒▒█+$/);
    expect(screen.queryByRole("slider", { name: "Mix timeline" })).not.toBeInTheDocument();
    expect(screen.queryAllByRole("button", { name: "Play from here" })).toHaveLength(0);
    expect(screen.queryAllByTitle("Jump to this transition")).toHaveLength(0);
    await user.click(plan);
    await user.keyboard("{ArrowRight}{Enter}");
    expect(play).not.toHaveBeenCalled();
  });

  it("swaps the phase column for why each track was picked, with W or its heading", async () => {
    const user = await openMixes();
    const rain = () => screen.getByRole("option", { name: "Kerri Chandler — Rain" });
    expect(rain()).toHaveTextContent(/build$/);
    await user.keyboard("w");
    expect(rain()).toHaveTextContent(/lifts the energy a notch$/);
    expect(screen.getByRole("option", { name: "Moodymann — Shades of Jae" })).toHaveTextContent(/start$/);
    await user.click(screen.getByTitle("Show each track's phase again (W)"));
    expect(rain()).toHaveTextContent(/build$/);
    await user.click(screen.getByTitle("Show why each track was picked (W)"));
    expect(rain()).toHaveTextContent(/lifts the energy a notch$/);
  });

  it("keeps a play button showing on the highlighted mix track", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await openMixes();
    const playButton = (name: string) =>
      within(screen.getByRole("option", { name })).getByRole("button", { name: "Play from here" });
    expect(playButton("Moodymann — Shades of Jae")).toHaveTextContent("►");
    await user.click(screen.getByRole("option", { name: "Kerri Chandler — Rain" }));
    expect(play).not.toHaveBeenCalled();
    expect(playButton("Moodymann — Shades of Jae").textContent).toBe("");
    expect(playButton("Kerri Chandler — Rain")).toHaveTextContent("►");
    expect(playButton("Kerri Chandler — Rain")).toHaveAttribute("title", "Play from here (Enter)");
    await user.click(playButton("Kerri Chandler — Rain"));
    expect((play.mock.contexts[0] as HTMLAudioElement).currentTime).toBe(245);
    expect(playButton("Kerri Chandler — Rain")).toHaveTextContent("♫");
  });

  it("plays the mix from the highlighted track", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await openMixes();
    await user.keyboard("{ArrowRight}{ArrowDown}{Enter}");
    expect(play).toHaveBeenCalledTimes(1);
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    expect(audio.src).toMatch(/\/mixes\/20261215-0556-house-journey\/mix\.mp3$/);
    expect(audio.currentTime).toBe(245);
    expect(screen.getByRole("region", { name: "Deck" })).toHaveTextContent(
      /House journey ▸ Kerri Chandler — Rain/,
    );
    expect(screen.getByText("Pitch").nextElementSibling).toHaveTextContent("−1 semitone");
  });

  it("jumps to the next track of the mix on screen with n", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await openMixes();
    await user.keyboard("n");
    const audio = play.mock.contexts.at(-1) as HTMLAudioElement;
    expect(audio.src).toMatch(/\/mixes\/20261215-0556-house-journey\/mix\.mp3$/);
    expect(audio.currentTime).toBe(245);
    expect(deck()).toHaveTextContent(/House journey ▸ Kerri Chandler — Rain/);
  });

  it("picks the mix on screen up where you left it with Space", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await openMixes();
    await user.keyboard("{ArrowRight}{ArrowDown}{Enter}");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    audio.dispatchEvent(new Event("timeupdate"));
    await user.keyboard("{Alt>}c{/Alt}{Enter}");
    expect(audio.src).toMatch(/\/snippet\?path=%2Fmusic%2Fa\.mp3/);
    await user.keyboard("{Alt>}m{/Alt}");
    expect(await screen.findByRole("slider", { name: "Mix timeline" })).toHaveAttribute(
      "aria-valuenow",
      "245",
    );
    await user.keyboard(" ");
    expect(audio.src).toMatch(/mix\.mp3$/);
    expect(audio.currentTime).toBe(245);
    expect(screen.getByRole("button", { name: "║ Pause" })).toBeInTheDocument();
    await user.keyboard(" ");
    expect(screen.getByRole("button", { name: "► Play" })).toBeInTheDocument();
  });

  it("makes a mix with the chosen settings and opens it when it's done", async () => {
    const started = capture<Partial<MixOptions>>("post", "/api/mixes", () =>
      idleJob({ state: "running", stage: "planning" }),
    );
    const user = await openMixes();
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    await user.click(within(dialog).getByRole("radio", { name: "Techno" }));
    await user.click(within(dialog).getByRole("button", { name: "Longer" }));
    await user.keyboard("{Alt>}a{/Alt}");
    expect(within(dialog).getByRole("radio", { name: /^Journey/ })).toHaveFocus();
    await user.click(within(dialog).getByRole("radio", { name: /^Peak/ }));
    await user.keyboard("{Alt>}s{/Alt}rain{Enter}");
    expect(within(dialog).getByRole("button", { name: "Let the arc choose the opener" })).toHaveFocus();
    expect(within(dialog).getByRole("radio", { name: "House" })).toBeChecked();
    await user.type(within(dialog).getByLabelText("Name"), "Sunday");
    await user.click(within(dialog).getByRole("checkbox", { name: /Quick preview/ }));
    await user.click(within(dialog).getByRole("checkbox", { name: /Plan only/ }));
    await user.click(within(dialog).getByRole("checkbox", { name: /Take a vocal out/ }));
    await user.click(within(dialog).getByRole("checkbox", { name: /Save the tracklist as a run/ }));
    await user.keyboard("{Alt>}o{/Alt}");
    expect(within(dialog).getByLabelText("Loudness")).toHaveFocus();
    await user.clear(within(dialog).getByLabelText("Loudness"));
    await user.type(within(dialog).getByLabelText("Loudness"), "-9");
    server.use(
      http.get("/api/mixes/job", () => HttpResponse.json(idleJob({ state: "done", mix: SUNDAY.id }))),
      http.get("/api/mixes", () => HttpResponse.json([SUNDAY, ...mixSummaries()])),
      http.get(`/api/mixes/${SUNDAY.id}`, () =>
        HttpResponse.json({ ...mixDocument(), id: SUNDAY.id, name: "Sunday" }),
      ),
    );
    await user.click(within(dialog).getByRole("button", { name: "Make the mix" }));
    expect(started).toEqual([
      {
        family: "House",
        minutes: 70,
        arc: "peak",
        start: "/music/c.mp3",
        seed: 0,
        preview: true,
        plan_only: true,
        stems: false,
        loudness: -9,
        save_run: true,
        name: "Sunday",
      },
    ]);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Made “Sunday”"));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await waitFor(() =>
      expect(within(mixList()).getByRole("option", { name: /Sunday/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    expect(within(mixList()).getByRole("option", { name: /Sunday/ })).toHaveTextContent(/new/);
  });

  it("lists the run a mix saved as soon as the mix is made", async () => {
    const user = await openMixes();
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    await user.click(within(dialog).getByRole("checkbox", { name: /Save the tracklist as a run/ }));
    const saved = {
      id: "mix-sunday",
      name: "Sunday",
      folder: "Runs",
      description: "",
      tracks: ["/music/c.mp3"],
    };
    server.use(
      http.get("/api/mixes/job", () => HttpResponse.json(idleJob({ state: "done", mix: SUNDAY.id }))),
      http.get("/api/mixes", () => HttpResponse.json([SUNDAY, ...mixSummaries()])),
      http.get("/api/library", () =>
        HttpResponse.json({ ...library(), runs: [...(library().runs ?? []), saved] }),
      ),
    );
    await user.click(within(dialog).getByRole("button", { name: "Make the mix" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Made “Sunday”"));
    await user.keyboard("{Alt>}u{/Alt}");
    expect(
      within(screen.getByRole("listbox", { name: "Runs" })).getByRole("option", { name: /Sunday/ }),
    ).toBeInTheDocument();
  });

  it("prepares the chosen family ahead and says what it found", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const job = { now: idleJob({ state: "running", stage: "analysing 3/40", share: 0.05, kind: "prepare" }) };
    const prepared = capture<{ family: string | null }>("post", "/api/mixes/prepare", () =>
      idleJob({ state: "running", stage: "starting", kind: "prepare" }),
    );
    const user = await openMixes();
    server.use(http.get("/api/mixes/job", () => HttpResponse.json(job.now)));
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    await user.click(within(dialog).getByRole("radio", { name: "Techno" }));
    await user.click(within(dialog).getByRole("button", { name: "Prepare Techno" }));
    expect(prepared).toEqual([{ family: "Techno" }]);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(await screen.findByText("Preparing Techno · Analysing 3/40")).toHaveAttribute("role", "status");
    job.now = idleJob({ state: "done", stage: "40 tracks: 38 ready, 2 unsteady", share: 1, kind: "prepare" });
    await vi.waitFor(async () => {
      await vi.advanceTimersByTimeAsync(2000);
      expect(screen.getByRole("status")).toHaveTextContent(
        "Prepared Techno · 40 tracks: 38 ready, 2 unsteady",
      );
    });
  });

  it("offers only the library's families and opens on its usual one", async () => {
    server.use(
      http.get("/api/library", () =>
        HttpResponse.json({ ...library(), families: ["Techno", "Trance"], default_family: "Trance" }),
      ),
    );
    const user = await openMixes();
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    const family = within(dialog).getByRole("radiogroup", { name: "Family" });
    expect(within(family).getAllByRole("radio")).toHaveLength(2);
    expect(within(family).getByRole("radio", { name: "Techno" })).not.toBeChecked();
    await user.keyboard("{Alt>}s{/Alt}rain{Enter}");
    expect(within(dialog).getByRole("radio", { name: "Trance" })).toBeChecked();
  });

  it.each(["Drum & Bass", "Hip-Hop & R&B"])(
    "keeps every ampersand of %s in its Prepare button",
    async (name) => {
      server.use(
        http.get("/api/library", () =>
          HttpResponse.json({ ...library(), families: [name], default_family: name }),
        ),
      );
      const user = await openMixes();
      await user.keyboard("{F5}");
      const dialog = screen.getByRole("dialog", { name: "Make a mix" });
      const prepare = within(dialog).getByRole("button", { name: `Prepare ${name}` });
      expect(prepare.querySelector("u")).toBeNull();
    },
  );

  it("says when no family has enough tracks to mix", async () => {
    server.use(
      http.get("/api/library", () => HttpResponse.json({ ...library(), families: [], default_family: null })),
    );
    const user = await openMixes();
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    expect(within(dialog).getByText("No dance family has enough tracks to mix yet.")).toBeInTheDocument();
    expect(within(dialog).queryByRole("radio", { name: "House" })).not.toBeInTheDocument();
  });

  it("follows a mix that's being made from the moment the app opens", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const answers = [idleJob({ state: "running", stage: "rendering" })];
    server.use(
      http.get("/api/mixes/job", () =>
        HttpResponse.json(answers.shift() ?? idleJob({ state: "done", mix: SUNDAY.id })),
      ),
      http.get("/api/mixes", () => HttpResponse.json([SUNDAY, ...mixSummaries()])),
      http.get(`/api/mixes/${SUNDAY.id}`, () =>
        HttpResponse.json({ ...mixDocument(), id: SUNDAY.id, name: "Sunday" }),
      ),
    );
    const user = await renderApp();
    await vi.waitFor(async () => {
      await vi.advanceTimersByTimeAsync(2000);
      expect(screen.getByRole("status")).toHaveTextContent("Made “Sunday”");
    });
    await user.keyboard("{Alt>}m{/Alt}");
    const sunday = await within(mixList()).findByRole("option", { name: /Sunday/ });
    expect(sunday).toHaveTextContent(/new/);
    expect(sunday).toHaveAttribute("aria-selected", "true");
  });

  it("keeps a mix's outcome on show until the Mixes tab is opened", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const answers = [idleJob({ state: "running", stage: "rendering" })];
    server.use(
      http.get("/api/mixes/job", () =>
        HttpResponse.json(
          answers.shift() ?? idleJob({ state: "failed", stage: "rendering", error: "disk full" }),
        ),
      ),
    );
    const user = await renderApp();
    await vi.waitFor(async () => {
      await vi.advanceTimersByTimeAsync(2000);
      expect(screen.getByRole("status")).toHaveTextContent("The mix failed: see Mixes");
    });
    await vi.advanceTimersByTimeAsync(10_000);
    expect(screen.getByRole("status")).toHaveTextContent("The mix failed: see Mixes");
    await user.keyboard("{Alt>}m{/Alt}");
    const make = await within(mixList()).findByRole("option", { name: /Make a mix/ });
    expect(make).toHaveTextContent("failed");
    expect(make).toHaveAttribute("title", "The last mix failed while rendering: disk full");
    expect(screen.getByRole("status")).toHaveTextContent("The mix failed: see Mixes");
    await vi.advanceTimersByTimeAsync(6000);
    await waitFor(() => expect(screen.queryByRole("status")).not.toBeInTheDocument());
  });

  it.each<[string, (user: User) => Promise<void>, string]>([
    [
      "unsaved crate changes",
      async (user) => {
        await user.keyboard("{F7}");
        await user.type(screen.getByLabelText("Name"), "Keep{Enter}");
      },
      "Unsaved changes · F9 saves",
    ],
    [
      "runs that didn't save",
      async (user) => {
        server.use(
          http.post("/api/runs", () => HttpResponse.json({ error: "disk full" }, { status: 500 }), {
            once: true,
          }),
        );
        await user.keyboard("{Alt>}u{/Alt}{Delete}");
        await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Couldn't save your runs"));
      },
      "Runs not saved · F9 tries again",
    ],
  ])("keeps flagging %s over a mix's outcome until F9 saves them", async (_label, leave, flag) => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const job = { now: idleJob({ state: "running", stage: "rendering" }) };
    server.use(
      http.get("/api/mixes/job", () => HttpResponse.json(job.now)),
      http.get("/api/mixes", () => HttpResponse.json([SUNDAY, ...mixSummaries()])),
    );
    const user = await renderApp();
    await leave(user);
    job.now = idleJob({ state: "done", mix: SUNDAY.id });
    await vi.waitFor(async () => {
      await vi.advanceTimersByTimeAsync(2000);
      expect(screen.getByRole("status")).toHaveTextContent("Made “Sunday”");
    });
    await vi.advanceTimersByTimeAsync(6000);
    expect(screen.getByRole("status")).toHaveTextContent(flag);
    await user.keyboard("{F9}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(/^Saved/));
    await vi.advanceTimersByTimeAsync(6000);
    expect(screen.getByRole("status")).toHaveTextContent("Made “Sunday”");
  });

  it("holds off making a mix from a run while another is being made", async () => {
    const started = capture<Partial<MixOptions>>("post", "/api/mixes", () =>
      idleJob({ state: "running", stage: "planning" }),
    );
    server.use(
      http.get("/api/mixes/job", () =>
        HttpResponse.json(idleJob({ state: "running", stage: "rendering", share: 0.5 })),
      ),
    );
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}");
    await waitFor(() => expect(screen.getByRole("button", { name: "5Mix" })).toBeDisabled());
    expect(screen.getByRole("button", { name: "Make a mix from this run" })).toBeDisabled();
    await user.keyboard("k{F5}");
    await user.click(screen.getByRole("button", { name: "Make a mix from this run" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Runs", current: "page" })).toBeInTheDocument();
    expect(started).toEqual([]);
  });

  it("keeps the form open when another mix is still being made", async () => {
    const busy = idleJob({ state: "running", stage: "rendering", share: 0.5 });
    const user = await openMixes();
    server.use(
      http.post("/api/mixes", () => HttpResponse.json(busy, { status: 409 })),
      http.get("/api/mixes/job", () => HttpResponse.json(busy)),
    );
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    await user.click(within(dialog).getByRole("button", { name: "Make the mix" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "Another mix is still being made. Wait for it to finish first.",
    );
    await waitFor(() =>
      expect(within(mixList()).getByRole("option", { name: /Make a mix/ })).toHaveTextContent("50%"),
    );
  });

  it("gives the tempo and key of each opener it finds and of the one picked", async () => {
    const user = await openMixes();
    await user.keyboard("{F5}{Alt>}s{/Alt}phylyps");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    expect(within(dialog).getByRole("option", { name: /Phylyps/ })).toHaveTextContent(
      "Basic Channel — Phylyps 128.5 BPM · 4A · Techno · Tunes",
    );
    await user.keyboard("{Enter}");
    expect(within(dialog).getByText("Basic Channel — Phylyps · 128.5 BPM · 4A")).toBeInTheDocument();
  });

  it("doesn't make a mix when Enter is pressed on an opener search that found nothing", async () => {
    const started = capture<Partial<MixOptions>>("post", "/api/mixes", () =>
      idleJob({ state: "running", stage: "planning" }),
    );
    const user = await openMixes();
    await user.keyboard("{F5}{Alt>}s{/Alt}rainn{Enter}");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    expect(within(dialog).getByText(reads("No tracks match. Esc clears the search."))).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(within(dialog).getByRole("searchbox", { name: "Search the library for an opener" })).toHaveValue(
      "",
    );
    expect(within(dialog).queryByText(/No tracks match/)).not.toBeInTheDocument();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(started).toEqual([expect.objectContaining({ start: null })]);
  });

  it("holds off making another mix until the one being made is done", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const started = capture<Partial<MixOptions>>("post", "/api/mixes", () =>
      idleJob({ state: "running", stage: "planning" }),
    );
    const job = { now: idleJob({ state: "running", stage: "rendering", share: 0.5 }) };
    const user = await openMixes();
    server.use(http.get("/api/mixes/job", () => HttpResponse.json(job.now)));
    await user.keyboard("{F5}{Enter}");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    const make = within(dialog).getByRole("button", { name: "Make the mix" });
    expect(make).toBeDisabled();
    expect(dialog).toHaveTextContent("Making House journey · Rendering · 50%. One mix at a time.");
    expect(within(dialog).getByText("Making House journey · Rendering")).toHaveAttribute("role", "status");
    await user.keyboard("{Enter}");
    job.now = idleJob({ state: "failed", stage: "rendering", error: "disk full" });
    await vi.waitFor(async () => {
      await vi.advanceTimersByTimeAsync(2000);
      expect(make).toBeEnabled();
    });
    expect(within(dialog).queryByText(/next one once it's done/)).not.toBeInTheDocument();
    expect(started).toHaveLength(1);
  });

  it.each<[string, (user: User) => Promise<void>]>([
    ["F6", (user) => user.keyboard("{F6}")],
    ["the Stop button", (user) => user.click(screen.getByRole("button", { name: "Stop" }))],
  ])("stops the mix being made with %s", async (_label, stop) => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const job = { now: idleJob({ state: "running", stage: "rendering", share: 0.5 }) };
    const stopped = capture<object>("post", "/api/mixes/stop", () => {
      job.now = { ...job.now, stage: "stopping" };
      return job.now;
    });
    const user = await openMixes();
    expect(screen.getByRole("button", { name: "6Stop" })).toBeDisabled();
    server.use(http.get("/api/mixes/job", () => HttpResponse.json(job.now)));
    await user.keyboard("{F5}{Enter}");
    await waitFor(() => expect(screen.getByRole("button", { name: "6Stop" })).toBeEnabled());
    await stop(user);
    await waitFor(() => expect(stopped).toEqual([{}]));
    expect(await screen.findByText("Making House journey · Stopping")).toHaveAttribute("role", "status");
    job.now = { ...job.now, state: "stopped" };
    await vi.waitFor(async () => {
      await vi.advanceTimersByTimeAsync(2000);
      expect(screen.getByRole("status")).toHaveTextContent("Stopped making House journey");
    });
    expect(screen.getByRole("button", { name: "6Stop" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Stop" })).not.toBeInTheDocument();
    expect(within(mixList()).getByRole("option", { name: /Make a mix/ })).not.toHaveTextContent(/failed|%/);
  });

  it("still shows a mix that finished just before Stop was pressed", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const job = { now: idleJob({ state: "running", stage: "rendering", share: 0.9 }) };
    const made = { list: mixSummaries() };
    const stopped = capture<object>("post", "/api/mixes/stop", () => job.now);
    const user = await openMixes();
    server.use(
      http.get("/api/mixes/job", () => HttpResponse.json(job.now)),
      http.get("/api/mixes", () => HttpResponse.json(made.list)),
    );
    await user.keyboard("{F5}{Enter}");
    await waitFor(() => expect(screen.getByRole("button", { name: "6Stop" })).toBeEnabled());
    job.now = idleJob({ state: "done", mix: SUNDAY.id });
    made.list = [SUNDAY, ...mixSummaries()];
    await user.keyboard("{F6}");
    await waitFor(() => expect(stopped).toEqual([{}]));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Made “Sunday”"));
    expect(within(mixList()).getByRole("option", { name: /Sunday/ })).toBeInTheDocument();
  });

  it("scrubs through the mix by dragging along the timeline", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await openMixes();
    const timeline = sized(screen.getByRole("slider", { name: "Mix timeline" }), 480);
    await user.pointer({ keys: "[MouseLeft>]", target: timeline, coords: { clientX: 120 } });
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    expect(audio.currentTime).toBe(120);
    await user.pointer({ target: timeline, coords: { clientX: 300 } });
    expect(audio.currentTime).toBe(300);
    await user.pointer({ keys: "[/MouseLeft]", target: timeline });
    expect(deck()).toHaveTextContent(/House journey ▸ Kerri Chandler — Rain/);
  });

  it("downloads the open mix's MP3, cue sheet and tracklist with 3, S and T", async () => {
    const clicked = vi.spyOn(HTMLElement.prototype, "click").mockImplementation(() => undefined);
    const user = await openMixes();
    expect(screen.getByRole("link", { name: "MP3" })).toHaveAttribute(
      "title",
      "Download the mix as an MP3 (3)",
    );
    expect(screen.getByRole("link", { name: "Cue sheet" })).toHaveAttribute(
      "href",
      expect.stringMatching(/\/mix\.cue$/),
    );
    await user.keyboard("3st");
    expect(clicked.mock.contexts.map((link) => (link as HTMLElement).getAttribute("download"))).toEqual([
      "House journey.mp3",
      "House journey.cue",
      "House journey.txt",
    ]);
  });

  it("shows the open mix in Finder", async () => {
    const revealed = capture<{ path: string }>("post", "/api/reveal", (body) => ({ revealed: body.path }));
    const user = await openMixes();
    await user.click(screen.getByRole("button", { name: "Show in Finder" }));
    await waitFor(() =>
      expect(revealed).toEqual([{ path: "/Users/dj/.crate/mixes/20261215-0556-house-journey/mix.mp3" }]),
    );
    await user.keyboard("f");
    await waitFor(() => expect(revealed).toHaveLength(2));
  });

  it("moves the open mix to the Bin once you confirm, then opens the next one down", async () => {
    const binned = capture<{ id: string }>("post", "/api/mixes/delete", (body) => ({
      deleted: body.id,
      mixes: mixSummaries().filter((mix) => mix.id !== body.id),
    }));
    const user = await openMixes();
    await user.keyboard("{ArrowRight}d");
    const dialog = screen.getByRole("dialog", { name: "Delete mix" });
    expect(dialog).toHaveTextContent(
      "Move House journey to the Bin? You can restore it until you empty the Bin.",
    );
    expect(within(dialog).getByRole("button", { name: "Move to Bin" })).toHaveFocus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(binned).toEqual([{ id: "20261215-0556-house-journey" }]));
    expect(await screen.findByRole("status")).toHaveTextContent("Moved House journey to the Bin");
    expect(within(mixList()).queryByRole("option", { name: /House journey/ })).not.toBeInTheDocument();
    expect(within(mixList()).getByRole("option", { name: /Techno peak/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(mixList()).toHaveFocus();
  });

  it.each([
    ["the mix above when the bottom one goes in the Bin", "{ArrowDown}d", /Techno peak/, /House journey/],
    ["Make a mix when the filter hides every other mix", "/house{F8}", /House journey/, /Make a mix/],
  ])("opens %s", async (_label, keys, binned, opened) => {
    const user = await openMixes();
    await user.keyboard(keys);
    await user.keyboard("{Enter}");
    await waitFor(() =>
      expect(within(mixList()).queryByRole("option", { name: binned })).not.toBeInTheDocument(),
    );
    expect(within(mixList()).getByRole("option", { name: opened })).toHaveAttribute("aria-selected", "true");
  });

  it("keeps the mix when you cancel", async () => {
    const binned = capture<{ id: string }>("post", "/api/mixes/delete", (body) => ({
      deleted: body.id,
      mixes: [],
    }));
    const user = await openMixes();
    const button = screen.getByRole("button", { name: "Delete" });
    expect(button).toHaveAttribute("title", "Move this mix to the Bin (D)");
    await user.click(button);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "Delete mix" })).not.toBeInTheDocument();
    expect(binned).toEqual([]);
    expect(within(mixList()).getByRole("option", { name: /House journey/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });

  it("stops the deck only when the mix playing goes in the Bin", async () => {
    const binned: { id: string }[] = capture<{ id: string }>("post", "/api/mixes/delete", (body) => ({
      deleted: body.id,
      mixes: mixSummaries().filter((mix) => !binned.some((each) => each.id === mix.id)),
    }));
    server.use(
      http.get("/api/mixes/20261102-2100-techno-peak", () =>
        HttpResponse.json({ ...mixDocument(), id: "20261102-2100-techno-peak", name: "Techno peak" }),
      ),
    );
    const user = await openMixes();
    await user.keyboard("{ArrowRight}{Enter}{ArrowLeft}{ArrowDown}d{Enter}");
    await waitFor(() =>
      expect(within(mixList()).getByRole("option", { name: /House journey/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    expect(deck()).toHaveTextContent(/House journey ▸ Moodymann/);
    await user.keyboard("{F8}");
    await user.click(
      within(screen.getByRole("dialog", { name: "Delete mix" })).getByRole("button", { name: "Move to Bin" }),
    );
    expect(await within(deck()).findByText(NOTHING_LOADED)).toBeInTheDocument();
    expect(binned).toEqual([{ id: "20261102-2100-techno-peak" }, { id: "20261215-0556-house-journey" }]);
  });

  it("says the first mix from a family takes longest", async () => {
    server.use(http.get("/api/mixes", () => HttpResponse.json([])));
    const user = await renderApp();
    await user.keyboard("{Alt>}m{/Alt}");
    expect(await screen.findByText("The first mix from a family takes longest.")).toBeInTheDocument();
  });

  it("offers to make a mix once the last one is in the Bin", async () => {
    server.use(
      http.get("/api/mixes", () => HttpResponse.json(mixSummaries().slice(0, 1))),
      http.post("/api/mixes/delete", () =>
        HttpResponse.json({ deleted: "20261215-0556-house-journey", mixes: [] }),
      ),
    );
    const user = await openMixes();
    expect(screen.getByRole("button", { name: "8Delete" })).toBeEnabled();
    await user.keyboard("d{Enter}");
    expect(await screen.findByRole("region", { name: "Make a mix" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "8Delete" })).toBeDisabled();
    await user.keyboard("d");
    expect(screen.queryByRole("dialog", { name: "Delete mix" })).not.toBeInTheDocument();
  });

  it.each([
    [
      500,
      "couldn't move it to the Bin: you don't have permission",
      "Couldn't move it to the Bin: you don't have permission",
    ],
    [409, "that mix is still being made", "That mix is still being made"],
  ])("keeps the mix and the deck playing when the Bin answers %s", async (status, error, said) => {
    server.use(http.post("/api/mixes/delete", () => HttpResponse.json({ error }, { status })));
    const user = await openMixes();
    await user.keyboard("{ArrowRight}{Enter}d{Enter}");
    expect(await screen.findByRole("status")).toHaveTextContent(said);
    expect(within(mixList()).getByRole("option", { name: /House journey/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(deck()).toHaveTextContent(/House journey ▸ Moodymann/);
  });

  it("drops a mix that had already gone from the mixes folder, and stops the deck playing it", async () => {
    server.use(
      http.post("/api/mixes/delete", () =>
        HttpResponse.json({ error: "that mix isn't there any more" }, { status: 404 }),
      ),
    );
    const user = await openMixes();
    server.use(http.get("/api/mixes", () => HttpResponse.json(mixSummaries().slice(1))));
    await user.keyboard("{ArrowRight}{Enter}");
    expect(deck()).toHaveTextContent(/House journey ▸ Moodymann/);
    await user.keyboard("d{Enter}");
    expect(await screen.findByRole("status")).toHaveTextContent("That mix isn't there any more");
    await waitFor(() =>
      expect(within(mixList()).getByRole("option", { name: /Techno peak/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
    expect(within(mixList()).queryByRole("option", { name: /House journey/ })).not.toBeInTheDocument();
    expect(await within(deck()).findByText(NOTHING_LOADED)).toBeInTheDocument();
  });

  it("lists the delete keys in Help", async () => {
    const user = await openMixes();
    await user.keyboard("?");
    const help = screen.getByRole("dialog", { name: "Help" });
    const section = within(help).getByText("Mixes").nextElementSibling as HTMLElement;
    expect(within(section).getByText("F8 D").nextElementSibling).toHaveTextContent("Move the mix to the Bin");
  });

  it("saves a mix's tracklist as a run under a name no other run has", async () => {
    server.use(
      http.get("/api/library", () =>
        HttpResponse.json({
          ...library(),
          runs: [
            { id: "run-1", name: "House journey", folder: "Runs", description: "", tracks: ["/music/b.mp3"] },
          ],
        }),
      ),
    );
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await openMixes();
    await user.click(screen.getByRole("button", { name: "Save as run" }));
    const dialog = screen.getByRole("dialog", { name: "Save as run" });
    expect(dialog).toHaveTextContent("2 tracks go into it, in the mix's order.");
    expect(within(dialog).getByLabelText("Name")).toHaveValue("House journey 2");
    await user.keyboard("{Enter}");
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]?.runs[1]).toEqual(
      expect.objectContaining({ name: "House journey 2", tracks: ["/music/a.mp3", "/music/c.mp3"] }),
    );
    expect(screen.getByRole("button", { name: "Runs" })).toHaveAttribute("aria-current", "page");
    expect(tracks()).toEqual(["Moodymann — Shades of Jae", "Kerri Chandler — Rain"]);
    await user.keyboard("{Alt>}m{/Alt}");
    await screen.findByRole("listbox", { name: "Tracks in this mix" });
    await user.keyboard("r");
    expect(screen.getByRole("dialog", { name: "Save as run" })).toBeInTheDocument();
  });

  it("makes a mix from a saved run along the arc you choose", async () => {
    const started = capture<Partial<MixOptions>>("post", "/api/mixes", () =>
      idleJob({ state: "running", stage: "planning" }),
    );
    const user = await openMixes();
    await user.keyboard("{F5}");
    await user.type(within(screen.getByRole("dialog")).getByLabelText("Name"), "Sunday");
    await user.keyboard("{Escape}{Alt>}u{/Alt}");
    server.use(
      http.get("/api/mixes/job", () => HttpResponse.json(idleJob({ state: "running", stage: "planning" }))),
    );
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Make a mix" });
    expect(dialog).toHaveTextContent("Run from Shades of Jae, in its own order");
    expect(within(dialog).queryByRole("radiogroup", { name: "Family" })).not.toBeInTheDocument();
    expect(within(dialog).queryByRole("group", { name: "Length" })).not.toBeInTheDocument();
    expect(within(dialog).queryByRole("searchbox")).not.toBeInTheDocument();
    expect(within(dialog).getByLabelText("Name")).toHaveValue("");
    expect(within(dialog).getByLabelText("Name")).toHaveAttribute("placeholder", "Run from Shades of Jae");
    expect(within(dialog).queryByRole("checkbox", { name: /Save the tracklist/ })).not.toBeInTheDocument();
    expect(within(dialog).queryByRole("button", { name: /Prepare/ })).not.toBeInTheDocument();
    await user.click(within(dialog).getByRole("radio", { name: /^Peak/ }));
    expect(screen.getByRole("button", { name: "Runs", current: "page" })).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Make the mix" }));
    await waitFor(() =>
      expect(started).toEqual([
        {
          run: "run-1",
          arc: "peak",
          seed: 0,
          preview: false,
          plan_only: false,
          stems: true,
          loudness: -14,
          name: null,
        },
      ]),
    );
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    const said = await screen.findByText("Making a mix of “Run from Shades of Jae” · Planning");
    expect(said).toHaveAttribute("role", "status");
    expect(said.parentElement).toHaveTextContent("Making a mix of “Run from Shades of Jae” · Planning · 0%");
    expect(within(mixList()).getByRole("option", { name: /Make a mix/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });
});

async function openLibrary() {
  const user = await renderApp();
  await user.keyboard("{Alt>}l{/Alt}");
  await screen.findByText("3,412");
  return user;
}

function facts(): Record<string, string> {
  const terms = [...document.querySelectorAll(".facts dt")];
  return Object.fromEntries(
    terms.map((term) => [term.textContent ?? "", term.nextElementSibling?.textContent ?? ""]),
  );
}

group("library", () => {
  it("says when it can't read the library's numbers", async () => {
    server.use(http.get("/api/status", () => HttpResponse.json({ error: "boom" }, { status: 500 })));
    const user = await renderApp();
    await user.keyboard("{Alt>}l{/Alt}");
    expect(
      await screen.findByText("Couldn't read the library's numbers. Is Crate still running?"),
    ).toBeInTheDocument();
  });

  it("shows what's in the library", async () => {
    await openLibrary();
    expect(facts()).toEqual({
      Tracks: "3,412",
      Analysed: "3,390",
      "Couldn't analyse": "2",
      Releases: "1,850",
      "With Discogs styles": "1,620",
      Crates: "Built",
      "rekordbox library": "15 Dec, 19:00",
    });
  });

  it.each([
    [2, []],
    [5, ["…and 3 more"]],
  ])("names the tracks that couldn't be analysed, of %i", async (errors, more) => {
    server.use(http.get("/api/status", () => HttpResponse.json(libraryStatus({ analysis_errors: errors }))));
    await openLibrary();
    const failed = screen.getByRole("list", { name: "Couldn't analyse" });
    expect(
      within(failed)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["01 Intro.flac shorter than 10 seconds", "02 Broken.m4a decoder crashed", ...more]);
    expect(within(failed).getByText("01 Intro.flac")).toHaveAttribute("title", "/music/Loose/01 Intro.flac");
    expect(within(failed).getByText("decoder crashed")).toHaveAttribute("title", "decoder crashed");
  });

  it("leaves out the tracks that couldn't be analysed when an older crate doesn't name them", async () => {
    const { analysis_failures, ...older } = libraryStatus();
    server.use(http.get("/api/status", () => HttpResponse.json(older)));
    await openLibrary();
    expect(analysis_failures).toHaveLength(2);
    expect(screen.queryByRole("list", { name: "Couldn't analyse" })).not.toBeInTheDocument();
  });

  it("offers the mixing models to a library that has only the analysis ones", async () => {
    const models = setupStatus().models;
    const beats = { name: "beat_this-final0.ckpt", present: false, bytes: null };
    server.use(
      http.get("/api/setup", () =>
        HttpResponse.json(
          setupStatus({ models: { ...models, ready: false, files: [...models.files, beats] } }),
        ),
      ),
    );
    await openLibrary();
    const section = await screen.findByRole("region", { name: "Models" });
    expect(within(section).getByText("1 of 2 models missing")).toBeInTheDocument();
    expect(
      within(section).getByText("Needed to analyse tracks and make mixes. They download once."),
    ).toBeInTheDocument();
    expect(within(section).getByRole("button", { name: "Download the models" })).toBeEnabled();
  });

  it("says where rekordbox finds the library", async () => {
    await openLibrary();
    expect(screen.getByText("~/Music/crate/rekordbox.xml")).toHaveClass("path");
  });

  it("leaves out where rekordbox looks when an older crate doesn't say", async () => {
    const { rekordbox, ...older } = libraryStatus();
    server.use(http.get("/api/status", () => HttpResponse.json(older)));
    await openLibrary();
    expect(rekordbox).toBeTruthy();
    expect(screen.queryByText(/rekordbox reads the library from/)).not.toBeInTheDocument();
  });

  it("updates the chosen steps, shows their progress and reloads the crates", async () => {
    const started = capture<{ steps: StepName[] }>("post", "/api/pipeline", (body) =>
      pipelineStatus({ state: "running", steps: body.steps.map((name) => pipelineStep(name)) }),
    );
    const user = await openLibrary();
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "running",
            steps: [
              pipelineStep("scan", { state: "running", share: 0.5, message: "Reading tags 120/240" }),
              pipelineStep("analyse"),
            ],
            log: ["Scanning /music"],
          }),
        ),
      ),
    );
    expect(screen.getByRole("checkbox", { name: "Discogs" })).not.toBeChecked();
    await user.click(screen.getByRole("checkbox", { name: "Cluster" }));
    await user.click(screen.getByRole("checkbox", { name: "Export" }));
    await user.click(screen.getByRole("checkbox", { name: "Cluster" }));
    await user.click(screen.getByRole("button", { name: "Update the library" }));
    expect(started).toEqual([{ steps: ["scan", "analyse", "cluster"] }]);
    expect(await screen.findByText("Reading tags 120/240")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByRole("log", { name: "Output" })).toHaveTextContent("Scanning /music");
    expect(screen.getByRole("checkbox", { name: "Scan" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "8Stop" })).toBeEnabled();
    const grown = library();
    grown.vibes = [
      ...grown.vibes,
      {
        id: "vibe-9",
        name: "Fresh · Disco · 120",
        folder: "Fresh",
        description: "1 tracks, mid energy",
        tracks: ["/music/b.mp3"],
      },
    ];
    server.use(
      http.get("/api/library", () => HttpResponse.json(grown)),
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "done",
            steps: [
              pipelineStep("scan", { state: "done", summary: "Found 3,412 tracks" }),
              pipelineStep("analyse", { state: "done", summary: "Analysed 12 tracks" }),
              pipelineStep("cluster", { state: "done", summary: "Built 38 crates" }),
            ],
          }),
        ),
      ),
    );
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Library updated"), {
      timeout: 3000,
    });
    expect(screen.getByText("Built 38 crates")).toBeInTheDocument();
    await user.keyboard("{Alt>}c{/Alt}");
    expect(await within(list()).findByRole("option", { name: /Disco/ })).toBeInTheDocument();
  });

  it("offers to save crate changes before rebuilding the crates", async () => {
    const saved = capture<Saved>("post", "/api/save", (body) => ({ saved: body.vibes.length }));
    const started = capture<{ steps: StepName[] }>("post", "/api/pipeline", (body) =>
      pipelineStatus({ state: "running", steps: body.steps.map((name) => pipelineStep(name)) }),
    );
    const user = await renderApp();
    await user.keyboard("{Tab}{F8}");
    await user.click(
      within(screen.getByRole("dialog", { name: "Dissolve" })).getByRole("button", { name: "Dissolve" }),
    );
    await user.keyboard("{Alt>}l{/Alt}");
    await screen.findByText("3,412");
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Update" });
    expect(dialog).toHaveTextContent("Save your crate changes first so the update keeps them?");
    expect(started).toEqual([]);
    await user.click(within(dialog).getByRole("button", { name: "Save and update" }));
    await waitFor(() => expect(started).toHaveLength(1));
    expect(saved).toHaveLength(1);
  });

  it.each([
    ["R", async (user: User) => user.keyboard("r")],
    ["F6", async (user: User) => user.keyboard("{F6}")],
    ["the button", async (user: User) => user.click(screen.getByRole("button", { name: "Retry them" }))],
  ])(
    "retries the tracks that couldn't be analysed with %s, analysing even when Analyse is unticked",
    async (_, retry) => {
      const started = capture<{ steps: StepName[]; retry?: boolean }>("post", "/api/pipeline", (body) =>
        pipelineStatus({ state: "running", steps: body.steps.map((name) => pipelineStep(name)) }),
      );
      const user = await openLibrary();
      await user.click(screen.getByRole("checkbox", { name: "Analyse" }));
      await user.click(screen.getByRole("checkbox", { name: "Export" }));
      await retry(user);
      await waitFor(() => expect(started).toEqual([{ steps: ["scan", "analyse", "cluster"], retry: true }]));
    },
  );

  it("can't retry when every track was analysed", async () => {
    const started = capture<{ steps: StepName[] }>("post", "/api/pipeline", () => pipelineStatus());
    server.use(
      http.get("/api/status", () =>
        HttpResponse.json(libraryStatus({ analysis_errors: 0, analysis_failures: [] })),
      ),
    );
    const user = await openLibrary();
    expect(screen.getByRole("button", { name: "6Retry" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Retry them" })).not.toBeInTheDocument();
    await user.keyboard("r{F6}");
    expect(started).toEqual([]);
  });

  it("offers to save crate changes before retrying the tracks that couldn't be analysed", async () => {
    capture<Saved>("post", "/api/save", (body) => ({ saved: body.vibes.length }));
    const started = capture<{ steps: StepName[]; retry?: boolean }>("post", "/api/pipeline", (body) =>
      pipelineStatus({ state: "running", steps: body.steps.map((name) => pipelineStep(name)) }),
    );
    const user = await renderApp();
    await user.keyboard("{Tab}{F8}");
    await user.click(
      within(screen.getByRole("dialog", { name: "Dissolve" })).getByRole("button", { name: "Dissolve" }),
    );
    await user.keyboard("{Alt>}l{/Alt}");
    await screen.findByText("3,412");
    await user.keyboard("r");
    const dialog = screen.getByRole("dialog", { name: "Update" });
    await user.click(within(dialog).getByRole("button", { name: "Save and update" }));
    await waitFor(() =>
      expect(started).toEqual([{ steps: ["scan", "analyse", "cluster", "export"], retry: true }]),
    );
  });

  it("stops an update", async () => {
    const stopped = capture<object>("post", "/api/pipeline/stop", () => pipelineStatus({ state: "stopped" }));
    const user = await openLibrary();
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "running",
            steps: [pipelineStep("analyse", { state: "running", share: 0.1 })],
          }),
        ),
      ),
    );
    await user.keyboard("{F5}");
    await screen.findByText("10%");
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "stopped",
            steps: [pipelineStep("analyse", { state: "stopped", share: 0.1 })],
          }),
        ),
      ),
    );
    await user.keyboard("{F8}");
    expect(stopped).toEqual([{}]);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Update stopped"));
    expect(screen.getByRole("button", { name: "Update the library" })).toBeEnabled();
  });

  it("shows the Discogs lookup and the analysis running side by side", async () => {
    const user = await openLibrary();
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "running",
            steps: [
              pipelineStep("scan", { state: "done", summary: "Found 3,412 tracks" }),
              pipelineStep("discogs", { state: "running", share: 0.25, message: "Looking up 450/1,800" }),
              pipelineStep("analyse", { state: "running", share: 0.5, message: "Analysing 1,706/3,412" }),
              pipelineStep("cluster"),
            ],
          }),
        ),
      ),
    );
    await user.keyboard("{F5}");
    expect(await screen.findByText("Looking up 450/1,800")).toBeInTheDocument();
    expect(screen.getByText("Analysing 1,706/3,412")).toBeInTheDocument();
    expect(screen.getByText("25%")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByText("Discogs running:")).toBeInTheDocument();
    expect(screen.getByText("Analyse running:")).toBeInTheDocument();
    expect(screen.getByText("Cluster waiting:")).toBeInTheDocument();
  });

  it("refreshes the library's numbers as each step finishes", async () => {
    const user = await openLibrary();
    server.use(
      http.post("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "running",
            steps: [pipelineStep("scan", { state: "running" }), pipelineStep("discogs")],
          }),
          { status: 202 },
        ),
      ),
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "running",
            steps: [pipelineStep("scan", { state: "done" }), pipelineStep("discogs", { state: "running" })],
          }),
        ),
      ),
      http.get("/api/status", () => HttpResponse.json(libraryStatus({ tracks: 4000 }))),
    );
    await user.keyboard("u");
    expect(await screen.findByText("4,000", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "8Stop" })).toBeEnabled();
  });

  it("explains when the library is already being updated", async () => {
    const busy = pipelineStatus({ state: "running", steps: [pipelineStep("scan", { state: "running" })] });
    const user = await openLibrary();
    server.use(
      http.post("/api/pipeline", () => HttpResponse.json(busy, { status: 409 })),
      http.get("/api/pipeline", () => HttpResponse.json(busy)),
    );
    await user.keyboard("u");
    expect(await screen.findByRole("alert")).toHaveTextContent("The library is already being updated.");
    await waitFor(() => expect(screen.getByRole("button", { name: "8Stop" })).toBeEnabled());
  });

  it("says when Crate won't update the library because a stick is being written", async () => {
    const user = await openLibrary();
    server.use(
      http.post("/api/pipeline", () =>
        HttpResponse.json({ error: "a stick is being written: try again once that's done" }, { status: 409 }),
      ),
    );
    await user.keyboard("u");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "A stick is being written: try again once that's done",
    );
  });
});

group("first run", () => {
  const unready = setupStatus({
    first_run: true,
    library: { tracks: 0, analysed: 0, playlists: false },
    models: {
      ready: false,
      analysis_ready: false,
      files: [{ name: "discogs-effnet-bsdynamic-1.onnx", present: false, bytes: null }],
      job: { state: "idle", done: 0, total: 0, current: null, error: null },
    },
  });

  it("asks for a music folder when none has been chosen yet", async () => {
    server.use(http.get("/api/setup", () => HttpResponse.json({ ...unready, roots: [] })));
    await mountApp();
    await screen.findByRole("region", { name: "Welcome to Crate" });
    expect(screen.getByText("Waiting for a music folder that exists and the models.")).toBeInTheDocument();
    expect(screen.getByText("Add the folders your music lives in.")).toBeInTheDocument();
  });

  it.each([
    ["the command line", HOMEBREW],
    ["the app", REINSTALL],
  ])("passes on how %s gets ffmpeg back and waits for it before building", async (_, message) => {
    const ready = { ...unready, models: setupStatus().models };
    const noFfmpeg = { ...ready, ffmpeg: { ready: false, missing: ["ffmpeg", "ffprobe"], message } };
    server.use(http.get("/api/setup", () => HttpResponse.json(noFfmpeg)));
    const user = await mountApp();
    const welcome = await screen.findByRole("region", { name: "Welcome to Crate" });
    expect(within(welcome).getByRole("alert")).toHaveTextContent(`${message}, then press Try again.`);
    expect(screen.getByText("Waiting for ffmpeg.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Build my crates" })).toBeDisabled();
    server.use(http.get("/api/setup", () => HttpResponse.json(ready)));
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("button", { name: "Build my crates" })).toBeEnabled();
    expect(within(welcome).queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText(/Waiting for/)).not.toBeInTheDocument();
  });

  it("lists everything it is waiting for", async () => {
    server.use(
      http.get("/api/setup", () =>
        HttpResponse.json({
          ...unready,
          roots: [],
          ffmpeg: { ready: false, missing: ["ffprobe"], message: HOMEBREW },
        }),
      ),
    );
    await mountApp();
    expect(
      await screen.findByText("Waiting for ffmpeg, a music folder that exists and the models."),
    ).toBeInTheDocument();
  });

  it("builds the crates while only the mixing models are still missing", async () => {
    const beats = { name: "beat_this-final0.ckpt", present: false, bytes: null };
    const models = setupStatus().models;
    server.use(
      http.get("/api/setup", () =>
        HttpResponse.json({
          ...unready,
          models: { ...models, ready: false, files: [...models.files, beats] },
        }),
      ),
    );
    await mountApp();
    await screen.findByRole("region", { name: "Welcome to Crate" });
    await waitFor(() => expect(screen.getByRole("button", { name: "Build my crates" })).toBeEnabled());
    expect(screen.queryByText(/Waiting for/)).not.toBeInTheDocument();
    expect(screen.getByText("1 of 2 models missing")).toBeInTheDocument();
  });

  it("welcomes a first run, fetches the models and builds the crates", async () => {
    server.use(http.get("/api/setup", () => HttpResponse.json(unready)));
    const user = await mountApp();
    await screen.findByRole("region", { name: "Welcome to Crate" });
    expect(screen.getByText("Waiting for the models.")).toBeInTheDocument();
    expect(screen.getByText("not scanned yet")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Deck" })).not.toBeInTheDocument();
    const sections = screen.getByRole("navigation", { name: "Sections" });
    expect(within(sections).queryByRole("button", { current: "page" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Build my crates" })).toBeDisabled();
    const downloading = {
      ...unready,
      models: {
        ...unready.models,
        job: {
          state: "running" as const,
          done: 0,
          total: 1,
          current: "discogs-effnet-bsdynamic-1",
          error: null,
        },
      },
    };
    server.use(
      http.post("/api/setup/models", () => HttpResponse.json(downloading, { status: 202 })),
      http.get("/api/setup", () => HttpResponse.json({ ...unready, models: setupStatus().models })),
    );
    await user.keyboard("d");
    expect(await screen.findByText("Downloading 1 of 1: discogs-effnet-bsdynamic-1")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Download the models" })).not.toBeInTheDocument();
    expect(await screen.findByText("Ready", {}, { timeout: 3000 })).toBeInTheDocument();
    const started = capture<{ steps: StepName[] }>("post", "/api/pipeline", (body) =>
      pipelineStatus({ state: "running", steps: body.steps.map((name) => pipelineStep(name)) }),
    );
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "done",
            steps: [pipelineStep("cluster", { state: "done", summary: "Built 38 crates" })],
            log: ["Sorted 3,104 tracks into 38 crates"],
          }),
        ),
      ),
      http.get("/api/setup", () =>
        HttpResponse.json({
          ...unready,
          models: setupStatus().models,
          library: { tracks: 3104, analysed: 3104, playlists: true },
        }),
      ),
    );
    await user.click(screen.getByRole("button", { name: "Build my crates" }));
    expect(await screen.findByText("Your crates are ready.", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Build my crates" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Skip setup for now" })).not.toBeInTheDocument();
    const open = screen.getByRole("button", { name: "Open my crates" });
    const output = screen.getByRole("log", { name: "Output" });
    expect(open.compareDocumentPosition(output) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await user.keyboard("b");
    await user.click(open);
    expect(await within(list()).findByRole("option", { name: /Soulful, Jazzy/ })).toBeInTheDocument();
    expect(started).toEqual([{ steps: ["scan", "analyse", "cluster", "export"] }]);
  });

  function building(): void {
    server.use(
      http.get("/api/setup", () => HttpResponse.json({ ...unready, models: setupStatus().models })),
      http.get("/api/pipeline", () =>
        HttpResponse.json(pipelineStatus({ state: "running", steps: [pipelineStep("analyse")] })),
      ),
    );
  }

  it("shows tips while the first build runs and flips them with the arrow keys or buttons", async () => {
    const scrolled = vi.spyOn(Element.prototype, "scrollIntoView");
    building();
    const user = await mountApp();
    const tips = await screen.findByRole("region", { name: "While you wait" });
    expect(tips).toHaveTextContent("Tip 1 of 4: What a crate is");
    expect(scrolled.mock.contexts).toContain(tips);
    await user.keyboard("{ArrowRight}");
    expect(tips).toHaveTextContent("Tip 2 of 4: You stay in charge");
    await user.keyboard("{ArrowLeft}{ArrowLeft}");
    expect(tips).toHaveTextContent("Tip 4 of 4: Getting it to the decks");
    await user.click(within(tips).getByRole("button", { name: "Next tip" }));
    expect(tips).toHaveTextContent("Tip 1 of 4");
    await user.click(within(tips).getByRole("button", { name: "Previous tip" }));
    expect(tips).toHaveTextContent("Tip 4 of 4");
  });

  it("moves on to the next tip by itself until a tip is flipped by hand", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    building();
    const user = await mountApp();
    const tips = await screen.findByRole("region", { name: "While you wait" });
    await vi.advanceTimersByTimeAsync(TIP_MS);
    expect(tips).toHaveTextContent("Tip 2 of 4");
    await user.keyboard("{ArrowRight}");
    await vi.advanceTimersByTimeAsync(TIP_MS * 3);
    expect(tips).toHaveTextContent("Tip 3 of 4");
  });

  it("only shows the tips while the build runs", async () => {
    server.use(http.get("/api/setup", () => HttpResponse.json({ ...unready, models: setupStatus().models })));
    await mountApp();
    await screen.findByRole("button", { name: "Build my crates" });
    expect(screen.queryByRole("region", { name: "While you wait" })).not.toBeInTheDocument();
  });

  it.each([
    [false, ["scan", "analyse", "cluster", "export"]],
    [true, ["scan", "discogs", "analyse", "cluster", "export"]],
  ])("looks up Discogs in the first build only when it is on (%s)", async (on, steps) => {
    savedSettings({ discogs: on });
    server.use(http.get("/api/setup", () => HttpResponse.json({ ...unready, models: setupStatus().models })));
    const started = capture<{ steps: StepName[] }>("post", "/api/pipeline", (body) =>
      pipelineStatus({ state: "running", steps: body.steps.map((name) => pipelineStep(name)) }),
    );
    const user = await mountApp();
    const lookup = await screen.findByRole("checkbox", { name: "Look up styles on Discogs" });
    await waitFor(() => expect((lookup as HTMLInputElement).checked).toBe(on));
    const listed = within(screen.getByRole("group", { name: "Steps" })).queryByText("Discogs");
    expect(listed !== null).toBe(on);
    await user.click(screen.getByRole("button", { name: "Build my crates" }));
    expect(started).toEqual([{ steps }]);
  });

  it("counts the music once the crates are built", async () => {
    const ready = { ...unready, models: setupStatus().models };
    server.use(http.get("/api/setup", () => HttpResponse.json(ready)));
    const user = await mountApp();
    expect(await screen.findByText("not scanned yet")).toBeInTheDocument();
    server.use(
      http.post("/api/pipeline", () =>
        HttpResponse.json(pipelineStatus({ state: "running", steps: [pipelineStep("scan")] }), {
          status: 202,
        }),
      ),
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({ state: "done", steps: [pipelineStep("scan", { state: "done" })] }),
        ),
      ),
      http.get("/api/setup", () =>
        HttpResponse.json({ ...ready, library: { tracks: 3104, analysed: 3104, playlists: true } }),
      ),
    );
    await user.click(screen.getByRole("button", { name: "Build my crates" }));
    expect(await screen.findByText("Your crates are ready.", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(await screen.findByText("3,104")).toBeInTheDocument();
    expect(screen.queryByText("not scanned yet")).not.toBeInTheDocument();
  });

  it("counts the music as soon as the scan finishes", async () => {
    const ready = { ...unready, models: setupStatus().models };
    server.use(http.get("/api/setup", () => HttpResponse.json(ready)));
    const user = await mountApp();
    expect(await screen.findByText("not scanned yet")).toBeInTheDocument();
    const scanning = pipelineStatus({
      state: "running",
      steps: [pipelineStep("scan", { state: "running" }), pipelineStep("discogs")],
    });
    const scanned = pipelineStatus({
      state: "running",
      steps: [pipelineStep("scan", { state: "done" }), pipelineStep("discogs", { state: "running" })],
    });
    server.use(
      http.post("/api/pipeline", () => HttpResponse.json(scanning, { status: 202 })),
      http.get("/api/pipeline", () => HttpResponse.json(scanned)),
      http.get("/api/setup", () =>
        HttpResponse.json({ ...ready, library: { tracks: 3104, analysed: 0, playlists: false } }),
      ),
    );
    await user.click(screen.getByRole("button", { name: "Build my crates" }));
    expect(await screen.findByText("3,104", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Welcome to Crate" })).toBeInTheDocument();
    expect(screen.queryByText("Your crates are ready.")).not.toBeInTheDocument();
  });

  it("says when the music folders hold no music", async () => {
    const noMusic = "No music found. Add the folder your music is in and build again.";
    const ready = { ...unready, models: setupStatus().models };
    server.use(
      http.get("/api/setup", () => HttpResponse.json(ready)),
      http.post("/api/pipeline", () =>
        HttpResponse.json(pipelineStatus({ state: "running", steps: [pipelineStep("scan")] }), {
          status: 202,
        }),
      ),
    );
    const user = await mountApp();
    expect(await screen.findByText("not scanned yet")).toBeInTheDocument();
    expect(screen.queryByText(noMusic)).not.toBeInTheDocument();
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({ state: "done", steps: [pipelineStep("scan", { state: "done" })] }),
        ),
      ),
    );
    await user.click(screen.getByRole("button", { name: "Build my crates" }));
    expect(await screen.findByText(noMusic)).toBeInTheDocument();
    expect(screen.queryByText("Your crates are ready.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Build my crates" })).toBeEnabled();
  });

  it("says when the first build finds too few tracks alike to make crates", async () => {
    const ready = { ...unready, models: setupStatus().models };
    const unbuilt = { ...library(), vibes: [], mixes: [], roles: [], runs: [] };
    server.use(
      http.get("/api/setup", () => HttpResponse.json(ready)),
      http.get("/api/library", () => HttpResponse.json(unbuilt)),
    );
    const user = await mountApp();
    expect(await screen.findByText("not scanned yet")).toBeInTheDocument();
    const names: StepName[] = ["scan", "discogs", "analyse", "cluster", "export"];
    const steps = names.map((name) => pipelineStep(name, { state: "done" }));
    const unsorted = {
      id: "unsorted",
      name: "Unsorted",
      folder: "Unsorted",
      description: "",
      tracks: ["/music/a.mp3"],
    };
    server.use(
      http.get("/api/pipeline", () => HttpResponse.json(pipelineStatus({ state: "done", steps }))),
      http.get("/api/setup", () =>
        HttpResponse.json({ ...ready, library: { tracks: 5, analysed: 5, playlists: true } }),
      ),
      http.get("/api/library", () => HttpResponse.json({ ...unbuilt, vibes: [unsorted] })),
    );
    await user.click(screen.getByRole("button", { name: "Build my crates" }));
    expect(
      await screen.findByText(
        "Too few tracks sound alike to make crates. Add more and build again.",
        {},
        { timeout: 3000 },
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText("Your crates are ready.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Build my crates" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Skip setup for now" })).toBeInTheDocument();
  });

  it("doesn't take a scan on its own for building the crates", async () => {
    server.use(
      http.get("/api/setup", () =>
        HttpResponse.json({
          ...unready,
          models: setupStatus().models,
          library: { tracks: 3104, analysed: 0, playlists: false },
        }),
      ),
      http.get("/api/library", () =>
        HttpResponse.json({ ...library(), vibes: [], mixes: [], roles: [], runs: [] }),
      ),
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "done",
            steps: [pipelineStep("scan", { state: "done", summary: "Found 3,104 tracks" })],
          }),
        ),
      ),
    );
    await mountApp();
    expect(await screen.findByText("Found 3,104 tracks")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("button", { name: "Build my crates" })).toBeEnabled());
    expect(screen.queryByText("Your crates are ready.")).not.toBeInTheDocument();
    expect(screen.queryByText(/sound alike/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Skip setup for now" })).toBeInTheDocument();
  });

  it("lets you skip the setup", async () => {
    server.use(http.get("/api/setup", () => HttpResponse.json(unready)));
    const user = await mountApp();
    await user.click(await screen.findByRole("button", { name: "Skip setup for now" }));
    expect(await within(list()).findByRole("option", { name: /Soulful, Jazzy/ })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Deck" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Crates", current: "page" })).toBeInTheDocument();
  });

  it.each([
    ["Crates", "c", "No crates yet. Press Alt+L and update the library."],
    ["Tempo", "t", "No tempo playlists yet. Press Alt+L and update the library."],
    ["Roles", "r", "No role playlists yet. Press Alt+L and update the library."],
  ])("says how to fill %s when setup was skipped before anything was built", async (_tab, key, said) => {
    server.use(
      http.get("/api/setup", () => HttpResponse.json(unready)),
      http.get("/api/library", () =>
        HttpResponse.json({ ...library(), vibes: [], mixes: [], roles: [], runs: [] }),
      ),
    );
    const user = await mountApp();
    await user.click(await screen.findByRole("button", { name: "Skip setup for now" }));
    await user.keyboard(`{Alt>}${key}{/Alt}`);
    expect(await screen.findByText(reads(said))).toBeInTheDocument();
  });

  it("goes straight to the crates once the library is set up", async () => {
    await renderApp();
    expect(screen.queryByRole("region", { name: "Welcome to Crate" })).not.toBeInTheDocument();
  });
});

group("music sources", () => {
  it("adds a music folder with the folder chooser", async () => {
    const saved = capture<{ roots: string[] }>("post", "/api/setup/roots", (body) =>
      setupStatus({ roots: body.roots.map((path) => ({ path, exists: true, tracks: 0 })) }),
    );
    server.use(http.post("/api/pick-folder", () => HttpResponse.json({ path: "/Volumes/Records/Music" })));
    const user = await openLibrary();
    expect(screen.getByRole("button", { name: "Stop using /Users/dj/Music/Tunes" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Add a folder…" }));
    expect(await screen.findByText("/Volumes/Records/Music")).toBeInTheDocument();
    expect(saved).toEqual([{ roots: ["/Users/dj/Music/Tunes", "/Volumes/Records/Music"] }]);
    expect(screen.getByRole("button", { name: "Stop using /Users/dj/Music/Tunes" })).toBeEnabled();
  });

  it("keeps the folders as they were when the chooser is cancelled", async () => {
    const saved = capture<{ roots: string[] }>("post", "/api/setup/roots", () => setupStatus());
    server.use(http.post("/api/pick-folder", () => HttpResponse.json({ cancelled: true })));
    const user = await openLibrary();
    await user.click(screen.getByRole("button", { name: "Add a folder…" }));
    expect(await screen.findByRole("button", { name: "Add a folder…" })).toBeEnabled();
    expect(saved).toEqual([]);
  });

  it.each([false, true])("starts the Discogs step from the setting (%s)", async (on) => {
    savedSettings({ discogs: on });
    await openLibrary();
    await waitFor(() =>
      expect((screen.getByRole("checkbox", { name: "Discogs" }) as HTMLInputElement).checked).toBe(on),
    );
  });

  it("turns the Discogs lookup on and off, and the update follows", async () => {
    const saved = savedSettings();
    const user = await openLibrary();
    const lookup = screen.getByRole("checkbox", { name: "Look up styles on Discogs" });
    const step = screen.getByRole("checkbox", { name: "Discogs" });
    expect(lookup).not.toBeChecked();
    expect(
      screen.getByText("Slow (one request a second). Helps most when files have no genre tags."),
    ).toBeInTheDocument();
    await user.click(lookup);
    await waitFor(() => expect(lookup).toBeChecked());
    expect(saved.discogs).toBe(true);
    expect(step).toBeChecked();
    await user.click(step);
    expect(step).not.toBeChecked();
    await user.click(lookup);
    await waitFor(() => expect(lookup).not.toBeChecked());
    expect(saved.discogs).toBe(false);
    await user.click(lookup);
    await waitFor(() => expect(lookup).toBeChecked());
    expect(step).toBeChecked();
  });

  it("says why the Discogs lookup can't be switched", async () => {
    server.use(http.post("/api/settings", () => HttpResponse.json({ error: "disk full" }, { status: 500 })));
    const user = await openLibrary();
    await user.click(screen.getByRole("checkbox", { name: "Look up styles on Discogs" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Disk full");
    expect(screen.getByRole("checkbox", { name: "Look up styles on Discogs" })).not.toBeChecked();
  });

  it("turns the Discogs lookup on when you save a token", async () => {
    server.use(
      http.get("/api/setup", () =>
        HttpResponse.json(setupStatus({ discogs: { configured: false, masked: null } })),
      ),
      http.post("/api/setup/discogs", () => HttpResponse.json(setupStatus())),
    );
    const user = await openLibrary();
    const lookup = screen.getByRole("checkbox", { name: "Look up styles on Discogs" });
    expect(lookup).toBeDisabled();
    expect(lookup).not.toBeChecked();
    expect(screen.getByText("Saving a token turns this on.")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Discogs token"), "abc123{Enter}");
    expect(await screen.findByText("Discogs accepted the token.")).toBeInTheDocument();
    expect(lookup).toBeEnabled();
    expect(lookup).toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Discogs" })).toBeChecked();
  });

  it.each([
    [true, false, true, "Slow (one request a second). Helps most when files have no genre tags."],
    [true, true, true, "Slow (one request a second). Helps most when files have no genre tags."],
    [false, false, false, "Saving a token turns this on."],
    [false, true, true, "Needs a token: save one above, or untick this."],
  ])(
    "explains the Discogs lookup with a token %s and the lookup on %s",
    async (configured, on, enabled, hint) => {
      savedSettings({ discogs: on });
      server.use(
        http.get("/api/setup", () =>
          HttpResponse.json(setupStatus(configured ? {} : { discogs: { configured: false, masked: null } })),
        ),
      );
      await openLibrary();
      const lookup = screen.getByRole("checkbox", { name: "Look up styles on Discogs" });
      await waitFor(() => expect((lookup as HTMLInputElement).checked).toBe(on));
      expect((lookup as HTMLInputElement).disabled).toBe(!enabled);
      expect(screen.getByText(hint)).toBeInTheDocument();
    },
  );

  it("leaves the Discogs token alone when you cancel", async () => {
    const saved = capture<{ token: string }>("post", "/api/setup/discogs", () => setupStatus());
    const user = await openLibrary();
    await user.click(screen.getByRole("button", { name: "Change" }));
    expect(screen.getByLabelText("Discogs token")).toHaveFocus();
    await user.type(screen.getByLabelText("Discogs token"), "half a tok");
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByRole("button", { name: "Change" })).toHaveFocus();
    expect(screen.getByText("Token ••••a1b2")).toBeInTheDocument();
    expect(saved).toEqual([]);
  });

  it("explains a Discogs token that Discogs turns down", async () => {
    server.use(
      http.post("/api/setup/discogs", () =>
        HttpResponse.json({ error: "Discogs didn't accept that token" }, { status: 400 }),
      ),
    );
    const user = await openLibrary();
    expect(screen.getByText("Token ••••a1b2")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Change" }));
    await user.type(screen.getByLabelText("Discogs token"), "abc123{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent("Discogs didn't accept that token");
    server.use(http.post("/api/setup/discogs", () => HttpResponse.json(setupStatus())));
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Discogs accepted the token.")).toHaveAttribute("role", "status");
    expect(screen.queryByLabelText("Discogs token")).not.toBeInTheDocument();
  });
});

group("setup", () => {
  it("saves the clip length and the options", async () => {
    const saved = savedSettings();
    const user = await renderApp();
    await user.keyboard("{F2}");
    const dialog = screen.getByRole("dialog", { name: "Setup" });
    await user.click(within(dialog).getByRole("radio", { name: /Full track/ }));
    await user.click(within(dialog).getByRole("checkbox", { name: /Text-mode mouse cursor/ }));
    await user.click(within(dialog).getByRole("button", { name: "OK" }));
    await waitFor(() => expect(saved).toEqual({ clip: "full", textMouse: true }));
    expect(document.body).toHaveClass("text-mouse");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("leaves room in Setup for every choice on one line", async () => {
    const dialogPadding = 3;
    const optionsIndent = 2;
    const borders = 1;
    const user = await renderApp();
    await user.keyboard("{F2}");
    const dialog = screen.getByRole("dialog", { name: "Setup" });
    expect(dialog.style.width).toMatch(/^\d+ch$/);
    const room = parseFloat(dialog.style.width) - 2 * (dialogPadding + optionsIndent) - borders;
    const lines = [...dialog.querySelectorAll("label")].map((choice) => choice.textContent ?? "");
    expect(lines.filter((line) => line.length > room)).toEqual([]);
  });

  it("remembers auto-advance, the text mouse and the volume when the app opens again", async () => {
    const saved = savedSettings();
    const first = await renderApp();
    await first.keyboard("c---0{F2}");
    await first.click(screen.getByRole("checkbox", { name: /Text-mode mouse cursor/ }));
    await first.click(screen.getByRole("button", { name: "OK" }));
    await waitFor(() =>
      expect(saved).toEqual({ clip: 30, auto: false, textMouse: true, volume: 0.7, muted: true }),
    );
    cleanups.splice(0).forEach((cleanup) => cleanup());
    localStorage.clear();
    const user = await renderApp();
    expect(within(deck()).getByRole("button", { name: "auto-advance off" })).toBeInTheDocument();
    expect(within(deck()).getByRole("slider", { name: "Volume" })).toHaveAttribute("aria-valuenow", "70");
    expect(within(deck()).getByRole("button", { name: "Mute volume" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await user.keyboard("{F2}");
    expect(screen.getByRole("checkbox", { name: /Text-mode mouse cursor/ })).toBeChecked();
  });

  it("keeps your clip length and options when Setup opens while the library is still loading", async () => {
    const loaded = signal();
    const saved = savedSettings({ clip: "full", auto: false, textMouse: true });
    server.use(
      http.get("/api/library", async () => {
        await loaded.promise;
        return HttpResponse.json(library());
      }),
    );
    const user = await mountApp();
    await waitFor(() => expect(document.body).toHaveClass("text-mouse"));
    await user.keyboard("{F2}");
    const dialog = screen.getByRole("dialog", { name: "Setup" });
    expect(within(dialog).getByRole("radio", { name: /Full track/ })).toBeChecked();
    expect(within(dialog).getByRole("checkbox", { name: /Auto-advance/ })).not.toBeChecked();
    expect(within(dialog).getByRole("checkbox", { name: /Text-mode mouse cursor/ })).toBeChecked();
    loaded.fire();
    await screen.findByRole("option", { name: "Moodymann — Shades of Jae" });
    await user.click(within(dialog).getByRole("button", { name: "OK" }));
    expect(within(deck()).getByRole("button", { name: "auto-advance off" })).toBeInTheDocument();
    expect(document.body).toHaveClass("text-mouse");
    expect(deck()).toHaveTextContent("full tracks");
    expect(saved).toEqual({ clip: "full", auto: false, textMouse: true });
  });

  it("keeps a clip length picked while the library is still loading", async () => {
    const loaded = signal();
    const saved = savedSettings({ textMouse: true });
    server.use(
      http.get("/api/library", async () => {
        await loaded.promise;
        return HttpResponse.json(library());
      }),
    );
    const user = await mountApp();
    await waitFor(() => expect(document.body).toHaveClass("text-mouse"));
    await user.keyboard("{F2}");
    await user.click(screen.getByRole("radio", { name: /Full track/ }));
    await user.click(screen.getByRole("button", { name: "OK" }));
    await waitFor(() => expect(deck()).toHaveTextContent("full tracks"));
    loaded.fire();
    await screen.findByRole("option", { name: "Moodymann — Shades of Jae" });
    expect(deck()).toHaveTextContent("full tracks");
    expect(saved).toEqual({ clip: "full", textMouse: true });
  });

  it("keeps a clip length picked while a library update reads the library again", async () => {
    const saved = savedSettings();
    const user = await renderApp();
    await user.keyboard("{Alt>}l{/Alt}");
    await screen.findByText("3,412");
    const reading = signal();
    const loaded = signal();
    server.use(
      http.get("/api/library", async () => {
        reading.fire();
        await loaded.promise;
        return HttpResponse.json(library());
      }),
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "done",
            steps: [pipelineStep("cluster", { state: "done", summary: "Built 38 crates" })],
          }),
        ),
      ),
    );
    await user.keyboard("{F5}");
    await reading.promise;
    await user.keyboard("{F2}");
    await user.click(screen.getByRole("radio", { name: /Full track/ }));
    await user.click(screen.getByRole("button", { name: "OK" }));
    await waitFor(() => expect(deck()).toHaveTextContent("full tracks"));
    loaded.fire();
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Library updated"));
    expect(deck()).toHaveTextContent("full tracks");
    expect(saved).toEqual({ clip: "full" });
  });

  it("moves options the page kept in the browser into the settings", async () => {
    localStorage.setItem(
      "crate-sort:prefs",
      JSON.stringify({ auto: false, textMouse: true, volume: 0.4, muted: true, crt: true }),
    );
    const saved = savedSettings();
    await renderApp();
    await waitFor(() => expect(localStorage.getItem("crate-sort:prefs")).toBeNull());
    expect(saved).toEqual({
      clip: 30,
      auto: false,
      textMouse: true,
      volume: 0.4,
      muted: true,
      zoom: 1,
      shuffle: false,
    });
    expect(within(deck()).getByRole("button", { name: "auto-advance off" })).toBeInTheDocument();
    expect(within(deck()).getByRole("slider", { name: "Volume" })).toHaveAttribute("aria-valuetext", "Muted");
  });

  it("keeps options the page kept in the browser until the settings take them", async () => {
    localStorage.setItem("crate-sort:prefs", JSON.stringify({ volume: 0.4 }));
    server.use(http.post("/api/settings", () => HttpResponse.json({ error: "disk full" }, { status: 500 })));
    await renderApp();
    expect(await screen.findByRole("status")).toHaveTextContent("Couldn't save your settings: disk full");
    expect(localStorage.getItem("crate-sort:prefs")).toBe(JSON.stringify({ volume: 0.4 }));
    expect(within(deck()).getByRole("slider", { name: "Volume" })).toHaveAttribute("aria-valuenow", "40");
  });

  it("moves options the page kept in the browser with the next change when moving them fails", async () => {
    localStorage.setItem("crate-sort:prefs", JSON.stringify({ auto: false, textMouse: true, volume: 0.4 }));
    const posted = capture<Partial<Settings>>("post", "/api/settings", (body) => settings(body));
    server.use(
      http.post("/api/settings", () => HttpResponse.json({ error: "disk full" }, { status: 500 }), {
        once: true,
      }),
    );
    const user = await renderApp();
    expect(await screen.findByRole("status")).toHaveTextContent("Couldn't save your settings: disk full");
    await user.keyboard("0");
    await waitFor(() =>
      expect(posted).toEqual([
        { auto: false, textMouse: true, volume: 0.4, muted: true, zoom: 1, shuffle: false },
      ]),
    );
    await waitFor(() => expect(localStorage.getItem("crate-sort:prefs")).toBeNull());
  });

  it("ignores options the page kept in the browser once the settings have some", async () => {
    localStorage.setItem("crate-sort:prefs", JSON.stringify({ auto: false, volume: 0.4 }));
    const saved = savedSettings({ volume: 0.6 });
    await renderApp();
    expect(within(deck()).getByRole("button", { name: "auto-advance on" })).toBeInTheDocument();
    expect(within(deck()).getByRole("slider", { name: "Volume" })).toHaveAttribute("aria-valuenow", "60");
    expect(saved).toEqual({ clip: 30, volume: 0.6 });
  });

  it("has no CRT scanlines, even for settings that turn them on", async () => {
    server.use(http.get("/api/settings", () => HttpResponse.json({ ...settings(), crt: true })));
    const user = await renderApp();
    await user.keyboard("{F2}");
    const dialog = screen.getByRole("dialog", { name: "Setup" });
    expect(within(dialog).queryByRole("checkbox", { name: /CRT/ })).not.toBeInTheDocument();
    expect(document.body).not.toHaveClass("crt");
  });

  it("explains clip lengths and keeps the loaded clip until the next track", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}{F2}");
    const dialog = screen.getByRole("dialog", { name: "Setup" });
    expect(dialog).toHaveTextContent(
      "Clips start about a third of the way in. Full tracks play from the start.",
    );
    await user.click(within(dialog).getByRole("radio", { name: /Full track/ }));
    await user.click(within(dialog).getByRole("button", { name: "OK" }));
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Tracks play in full from the next one"),
    );
    expect(deck()).toHaveTextContent("30 second clips");
    await user.keyboard("n");
    expect((play.mock.contexts.at(-1) as HTMLAudioElement).src).toMatch(/length=full$/);
    expect(deck()).toHaveTextContent("full tracks");
  });

  it.each([
    ["15 seconds", "Clips play for 15 seconds from the next track"],
    ["1 minute", "Clips play for 1 minute from the next track"],
    ["2 minutes", "Clips play for 2 minutes from the next track"],
  ])("confirms a %s clip with the label Setup offers", async (label, message) => {
    const user = await renderApp();
    await user.keyboard("{F2}");
    const dialog = screen.getByRole("dialog", { name: "Setup" });
    await user.click(within(dialog).getByRole("radio", { name: label }));
    await user.click(within(dialog).getByRole("button", { name: "OK" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(message));
  });

  it("saves how many crates a sort from scratch aims for, and says so", async () => {
    const saved = savedSettings();
    const user = await renderApp();
    await user.keyboard("{F2}");
    const dialog = screen.getByRole("dialog", { name: "Setup" });
    expect(within(dialog).getByRole("radio", { name: "About 20" })).toBeChecked();
    expect(dialog).toHaveTextContent(
      "How many crates a sort from scratch aims for. Crates you've saved stay as they are.",
    );
    await user.click(within(dialog).getByRole("radio", { name: "About 40" }));
    await user.click(within(dialog).getByRole("button", { name: "OK" }));
    await waitFor(() => expect(saved).toEqual({ clip: 30, crates: 40 }));
    expect(screen.getByRole("status")).toHaveTextContent("A sort from scratch makes about 40 crates");
  });

  it("opens Setup on the number of crates saved, and saves nothing when it stays", async () => {
    const saved = savedSettings({ crates: 60 });
    const user = await renderApp();
    await user.keyboard("{F2}");
    const dialog = screen.getByRole("dialog", { name: "Setup" });
    expect(within(dialog).getByRole("radio", { name: "About 60" })).toBeChecked();
    await user.click(within(dialog).getByRole("button", { name: "OK" }));
    expect(saved).toEqual({ clip: 30, crates: 60 });
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("says when it couldn't save the number of crates", async () => {
    const saved = savedSettings();
    server.use(http.post("/api/settings", () => HttpResponse.json({ error: "disk full" }, { status: 500 })));
    const user = await renderApp();
    await user.keyboard("{F2}");
    await user.click(screen.getByRole("radio", { name: "About 80" }));
    await user.click(screen.getByRole("button", { name: "OK" }));
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Couldn't save the number of crates: disk full",
    );
    expect(saved.crates).toBeUndefined();
  });

  it("turns auto-advance off and on from the Deck or with C", async () => {
    const posted = capture<Partial<Settings>>("post", "/api/settings", (body) => settings(body));
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    await user.click(within(deck()).getByRole("button", { name: "auto-advance on" }));
    expect(screen.getByRole("status")).toHaveTextContent("Auto-advance off");
    audio.dispatchEvent(new Event("ended"));
    expect(play).toHaveBeenCalledTimes(1);
    await user.keyboard("c");
    expect(within(deck()).getByRole("button", { name: "auto-advance on" })).toBeInTheDocument();
    audio.dispatchEvent(new Event("ended"));
    expect(audio.src).toMatch(/path=%2Fmusic%2Fb\.mp3/);
    await waitFor(() => expect(posted).toEqual([{ auto: false }, { auto: true }]));
  });

  it("turns shuffle on and off from the Deck or with Shift+S", async () => {
    const posted = capture<Partial<Settings>>("post", "/api/settings", (body) => settings(body));
    const user = await renderApp();
    const toggle = within(deck()).getByRole("button", { name: "Shuffle" });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    await user.keyboard("{Shift>}S{/Shift}");
    expect(screen.getByRole("status")).toHaveTextContent("Shuffle on");
    expect(toggle).toHaveAttribute("aria-pressed", "true");
    expect(toggle).toHaveTextContent("shuffle on");
    await user.click(toggle);
    expect(screen.getByRole("status")).toHaveTextContent("Shuffle off");
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    await waitFor(() => expect(posted).toEqual([{ shuffle: true }, { shuffle: false }]));
  });

  it("plays the rest of the crate once each in a shuffled order", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Shift>}S{/Shift}{Enter}");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    const now = () => decodeURIComponent(/path=([^&]+)/.exec(audio.src)?.[1] ?? "");
    const first = now();
    await user.keyboard("n");
    const second = now();
    await user.keyboard("n");
    const third = now();
    await user.keyboard("n");
    expect(first).toBe("/music/a.mp3");
    expect(now()).toBe(third);
    expect([first, second, third].sort()).toEqual(["/music/a.mp3", "/music/b.mp3", "/music/c.mp3"]);
  });

  it("remembers shuffle when the app opens again", async () => {
    savedSettings({ shuffle: true });
    await renderApp();
    expect(within(deck()).getByRole("button", { name: "Shuffle" })).toHaveAttribute("aria-pressed", "true");
  });

  it("lists the shuffle key in Help", async () => {
    const user = await renderApp();
    await user.keyboard("?");
    const help = within(screen.getByRole("dialog", { name: "Help" }));
    const rows = [...(help.getByText("Listening").nextElementSibling?.children ?? [])].map(
      (cell) => cell.textContent,
    );
    expect(rows).toEqual(expect.arrayContaining(["Shift+S", "Shuffle on or off"]));
  });

  it("changes nothing when cancelled", async () => {
    const posted = capture<{ clip: string }>("post", "/api/settings", (body) => body);
    const user = await renderApp();
    await user.keyboard("{F2}");
    await user.click(screen.getByRole("radio", { name: /Full track/ }));
    await user.keyboard("{Escape}");
    expect(posted).toEqual([]);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});

group("deck", () => {
  it("says how to start playing when nothing is loaded", async () => {
    await renderApp();
    expect(
      within(deck()).getByText(reads("Enter plays a track, Space plays from the top.")),
    ).toBeInTheDocument();
  });

  it.each([
    ["Library", "l"],
    ["USB", "s"],
  ])("points at the crates on the %s tab, where nothing can play", async (_tab, key) => {
    const user = await renderApp();
    await user.keyboard(`{Alt>}${key}{/Alt}`);
    expect(
      await within(deck()).findByText(reads("Open a crate and press Enter on a track.")),
    ).toBeInTheDocument();
  });

  it("says when it's muted", async () => {
    const user = await renderApp();
    const meter = within(deck()).getByRole("slider", { name: "Volume" });
    expect(meter).not.toHaveTextContent("muted");
    await user.keyboard("0");
    expect(meter).toHaveTextContent("muted");
    await user.keyboard("+");
    expect(meter).not.toHaveTextContent("muted");
  });

  it("turns the volume down and up with - and +, mutes with 0 and remembers it", async () => {
    const saved = savedSettings();
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    await user.keyboard("---");
    expect(audio.volume).toBe(0.7);
    expect(within(deck()).getByRole("slider", { name: "Volume" })).toHaveAttribute("aria-valuenow", "70");
    await user.keyboard("+");
    expect(audio.volume).toBe(0.8);
    await user.keyboard("0");
    expect(audio.muted).toBe(true);
    const mute = within(deck()).getByRole("button", { name: "Mute volume" });
    expect(mute).toHaveAttribute("aria-pressed", "true");
    expect(mute).toHaveTextContent(/^Volume$/);
    await user.click(mute);
    expect(audio.muted).toBe(false);
    expect(mute).toHaveAttribute("aria-pressed", "false");
    expect(mute).toHaveTextContent(/^Volume$/);
    await waitFor(() => expect(saved).toEqual({ clip: 30, volume: 0.8, muted: false }));
  });

  it.each([
    [
      "dragging along the meter",
      async (user: User) => {
        const meter = sized(within(deck()).getByRole("slider", { name: "Volume" }), 80);
        await user.pointer([
          { keys: "[MouseLeft>]", target: meter, coords: { clientX: 20 } },
          { target: meter, coords: { clientX: 28 } },
          { target: meter, coords: { clientX: 36 } },
          { target: meter, coords: { clientX: 44 } },
          { keys: "[/MouseLeft]", target: meter },
        ]);
      },
    ],
    ["pressing - over and over", (user: User) => user.keyboard("----")],
  ])("saves the volume once, after %s", async (_how, change) => {
    const posted = capture<Partial<Settings>>("post", "/api/settings", (body) => settings(body));
    const user = await renderApp();
    await change(user);
    await waitFor(() => expect(posted).toEqual([{ volume: 0.6 }]));
  });

  it("saves changes in the order they were made while the one before is still saving", async () => {
    const held = signal();
    const waits = [held.promise];
    const received: Partial<Settings>[] = [];
    const applied: Partial<Settings>[] = [];
    server.use(
      http.post("/api/settings", async ({ request }) => {
        const body = (await request.json()) as Partial<Settings>;
        received.push(body);
        await waits.shift();
        applied.push(body);
        return HttpResponse.json(settings(body));
      }),
    );
    const user = await renderApp();
    await user.keyboard("0");
    await waitFor(() => expect(received).toEqual([{ muted: true }]));
    await user.keyboard("0");
    held.fire();
    await waitFor(() => expect(applied).toEqual([{ muted: true }, { muted: false }]));
  });

  it("sets the volume by clicking or dragging along the meter", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    const meter = sized(within(deck()).getByRole("slider", { name: "Volume" }), 80);
    await user.pointer({ keys: "[MouseLeft>]", target: meter, coords: { clientX: 20 } });
    expect(audio.volume).toBe(0.3);
    await user.pointer({ target: meter, coords: { clientX: 44 } });
    await user.pointer({ keys: "[/MouseLeft]", target: meter });
    expect(audio.volume).toBe(0.6);
  });

  it("names Space, N and P on its buttons only while they do the same", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    const button = (name: string) => within(deck()).getByRole("button", { name });
    const titles = () => ["Previous", "Pause", "Next"].map((name) => button(name).getAttribute("title"));
    await user.keyboard("{Enter}");
    expect(titles()).toEqual(["Previous track (P)", "Play or pause (Space)", "Next track (N)"]);
    await user.keyboard("{Alt>}m{/Alt}");
    await screen.findByRole("listbox", { name: "Tracks in this mix" });
    expect(titles()).toEqual(["Previous track", "Play or pause", "Next track"]);
    await user.click(button("Pause"));
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    expect(audio.src).toMatch(/path=%2Fmusic%2Fa\.mp3/);
    expect(audio.paused).toBe(true);
    await user.keyboard(" ");
    expect(audio.src).toMatch(/mix\.mp3$/);
    expect(titles()).toEqual(["Previous track (P)", "Play or pause (Space)", "Next track (N)"]);
  });

  it("plays or pauses with Space after a Deck button is clicked", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    await user.click(within(deck()).getByRole("button", { name: "Next" }));
    const next = audio.src;
    await user.keyboard(" ");
    expect(audio.src).toBe(next);
    expect(audio.paused).toBe(true);
  });

  it("starts at the volume you left it at", async () => {
    server.use(http.get("/api/settings", () => HttpResponse.json(settings({ volume: 0.4, muted: true }))));
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    expect(audio.volume).toBe(0.4);
    expect(audio.muted).toBe(true);
  });

  it("turns the volume down from where you left it while the library is still loading", async () => {
    const loaded = signal();
    const saved = savedSettings({ volume: 0.4 });
    server.use(
      http.get("/api/library", async () => {
        await loaded.promise;
        return HttpResponse.json(library());
      }),
    );
    const user = await mountApp();
    const meter = within(deck()).getByRole("slider", { name: "Volume" });
    await waitFor(() => expect(meter).toHaveAttribute("aria-valuenow", "40"));
    await user.keyboard("-");
    await waitFor(() => expect(saved).toEqual({ clip: 30, volume: 0.3 }));
    loaded.fire();
    await screen.findByRole("option", { name: "Moodymann — Shades of Jae" });
    expect(meter).toHaveAttribute("aria-valuenow", "30");
  });

  it("keeps volume changes made before the settings arrive", async () => {
    const answered = signal();
    const saved = savedSettings({ volume: 0.4 });
    server.use(
      http.get("/api/settings", async () => {
        await answered.promise;
        return HttpResponse.json(saved);
      }),
    );
    const user = await mountApp();
    await user.keyboard("-0");
    answered.fire();
    await screen.findByRole("option", { name: "Moodymann — Shades of Jae" });
    expect(within(deck()).getByRole("slider", { name: "Volume" })).toHaveAttribute("aria-valuenow", "90");
    expect(within(deck()).getByRole("button", { name: "Mute volume" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await waitFor(() => expect(saved).toEqual({ clip: 30, volume: 0.9, muted: true }));
  });

  it("keeps a volume change when a library update reloads older settings", async () => {
    server.use(http.get("/api/settings", () => HttpResponse.json(settings({ volume: 0.4 }))));
    const posted = capture<Partial<Settings>>("post", "/api/settings", (body) => settings(body));
    const user = await renderApp();
    await user.keyboard("-");
    await waitFor(() => expect(posted).toEqual([{ volume: 0.3 }]));
    await user.keyboard("{Alt>}l{/Alt}");
    await screen.findByText("3,412");
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "done",
            steps: [pipelineStep("cluster", { state: "done", summary: "Built 38 crates" })],
          }),
        ),
      ),
    );
    await user.keyboard("{F5}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Library updated"));
    expect(within(deck()).getByRole("slider", { name: "Volume" })).toHaveAttribute("aria-valuenow", "30");
    expect(posted).toEqual([{ volume: 0.3 }]);
  });

  it("scrubs through a clip by dragging along the position bar", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await user.keyboard("{Enter}");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    Object.defineProperty(audio, "duration", { configurable: true, value: 30 });
    audio.dispatchEvent(new Event("durationchange"));
    const bar = sized(within(deck()).getByRole("slider", { name: "Position" }), 300);
    await user.pointer({ keys: "[MouseLeft>]", target: bar, coords: { clientX: 60 } });
    expect(audio.currentTime).toBe(6);
    await user.pointer({ target: bar, coords: { clientX: 150 } });
    expect(audio.currentTime).toBe(15);
    await user.pointer({ keys: "[/MouseLeft]", target: bar });
    expect(bar).toHaveAttribute("aria-valuenow", "15");
  });
});

group("carrying on where you left off", () => {
  const LEFT_ON: DeckState = {
    kind: "track",
    path: "/music/b.mp3",
    queue: ["/music/a.mp3", "/music/b.mp3", "/music/gone.mp3", "/music/c.mp3"],
    clip: 60,
    at: 12,
  };
  const HOUSE_JOURNEY = "20261215-0556-house-journey";

  function remembered(state: DeckState | null): (DeckState | null)[] {
    const saves: (DeckState | null)[] = [];
    server.use(
      http.get("/api/deck", () => HttpResponse.json(state)),
      http.post("/api/deck", async ({ request }) => {
        const body = (await request.json()) as DeckState | null;
        saves.push(body);
        return HttpResponse.json(body);
      }),
    );
    return saves;
  }

  async function reopened(state: DeckState, title: RegExp) {
    const saves = remembered(state);
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await within(deck()).findByText(title);
    return { saves, play, user };
  }

  it("reopens the last track paused where you left it, with its queue and clip length", async () => {
    const { play, user } = await reopened(LEFT_ON, /Falling Up/);
    expect(deck()).toHaveTextContent("00:12 of 00:00 · 1 minute clips");
    expect(within(deck()).getByRole("button", { name: "Play" })).toBeInTheDocument();
    expect(play).not.toHaveBeenCalled();
    await user.keyboard(" ");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    expect([audio.src, audio.currentTime]).toEqual([expect.stringMatching(/b\.mp3&length=60$/), 12]);
    await user.keyboard("n");
    expect(audio.src).toMatch(/c\.mp3&length=30$/);
  });

  it.each([
    [100, /House journey ▸ Moodymann — Shades of Jae/, "01:40", 100],
    [9999, /House journey ▸ Kerri Chandler — Rain/, "08:00", 480],
  ])("reopens the last mix paused at %is, inside its length", async (at, playing, shown, seconds) => {
    const { play, user } = await reopened({ kind: "mix", id: HOUSE_JOURNEY, at }, /House journey/);
    expect(deck()).toHaveTextContent(playing);
    expect(deck()).toHaveTextContent(`${shown} of 00:00 · whole mix`);
    expect(play).not.toHaveBeenCalled();
    await user.keyboard(" ");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    expect([audio.src, audio.currentTime]).toEqual([expect.stringMatching(/mix\.mp3$/), seconds]);
  });

  it.each<[string, DeckState, () => void, (audio: () => HTMLMediaElement | undefined) => Promise<void>]>([
    [
      "a track that's left the library",
      { ...LEFT_ON, path: "/music/gone.mp3" },
      () => undefined,
      async () => undefined,
    ],
    [
      "a mix that's been deleted",
      { kind: "mix", id: "20261001-0900-gone", at: 30 },
      () =>
        server.use(
          http.get("/api/mixes/:id", () => HttpResponse.json({ error: "not found" }, { status: 404 })),
        ),
      async () => undefined,
    ],
    [
      "a mix with no audio",
      { kind: "mix", id: HOUSE_JOURNEY, at: 30 },
      () => server.use(http.get("/api/mixes/:id", () => HttpResponse.json({ ...mixDocument(), file: null }))),
      async () => undefined,
    ],
    [
      "a track whose audio won't load",
      LEFT_ON,
      () => undefined,
      async (audio) => {
        await within(deck()).findByText(/Falling Up/);
        audio()?.dispatchEvent(new Event("error"));
      },
    ],
  ])("quietly forgets %s", async (_label, state, answer, fail) => {
    const saves = remembered(state);
    const sources = vi.spyOn(HTMLMediaElement.prototype, "src", "set");
    answer();
    await renderApp();
    await fail(() => sources.mock.contexts[0] as HTMLMediaElement | undefined);
    await waitFor(() => expect(saves).toEqual([null]));
    expect(within(deck()).getByText(NOTHING_LOADED)).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("saves when you play, every few seconds while playing, and when you pause", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { saves, play, user } = await reopened(LEFT_ON, /Falling Up/);
    await user.keyboard(" ");
    await waitFor(() => expect(saves).toHaveLength(1));
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    audio.currentTime = 20;
    audio.dispatchEvent(new Event("timeupdate"));
    await vi.advanceTimersByTimeAsync(SAVE_EVERY_MS);
    await waitFor(() => expect(saves).toHaveLength(2));
    await user.keyboard(" ");
    await waitFor(() => expect(saves).toHaveLength(3));
    await vi.advanceTimersByTimeAsync(SAVE_EVERY_MS * 3);
    expect(saves).toEqual([
      { ...LEFT_ON, queue: ["/music/a.mp3", "/music/b.mp3", "/music/c.mp3"] },
      expect.objectContaining({ path: "/music/b.mp3", at: 20 }),
      expect.objectContaining({ path: "/music/b.mp3", at: 20 }),
    ]);
  });

  it("saves where you move to while paused", async () => {
    const { saves, user } = await reopened(LEFT_ON, /Falling Up/);
    within(deck()).getByRole("slider", { name: "Position" }).focus();
    await user.keyboard("{ArrowRight}");
    await waitFor(() => expect(saves).toEqual([expect.objectContaining({ at: 17 })]));
  });

  it("never saves from a window that only reopened the deck", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { saves } = await reopened(LEFT_ON, /Falling Up/);
    await vi.advanceTimersByTimeAsync(SAVE_EVERY_MS * 4);
    window.dispatchEvent(new Event("pagehide"));
    await vi.advanceTimersByTimeAsync(100);
    expect(saves).toEqual([]);
  });

  it("saves one last time when the page goes away", async () => {
    const { saves, user } = await reopened(LEFT_ON, /Falling Up/);
    await user.keyboard(" ");
    await waitFor(() => expect(saves).toHaveLength(1));
    window.dispatchEvent(new Event("pagehide"));
    await waitFor(() => expect(saves).toHaveLength(2));
  });

  it("forgets the mix once it's moved to the Bin", async () => {
    const { saves, user } = await reopened({ kind: "mix", id: HOUSE_JOURNEY, at: 100 }, /House journey/);
    await user.keyboard("{Alt>}m{/Alt}");
    await screen.findByRole("listbox", { name: "Tracks in this mix" });
    await user.keyboard("{ArrowRight}d{Enter}");
    expect(await within(deck()).findByText(NOTHING_LOADED)).toBeInTheDocument();
    await waitFor(() => expect(saves).toEqual([null]));
  });
});

group("trouble", () => {
  it.each<[string, () => Promise<User>, string]>([
    [
      "a clip",
      async () => {
        const user = await renderApp();
        await user.keyboard("{Enter}");
        return user;
      },
      "Moodymann — Shades of Jae",
    ],
    [
      "a mix",
      async () => {
        const user = await openMixes();
        await user.click(screen.getByRole("button", { name: "► Play" }));
        return user;
      },
      "House journey ▸ Moodymann — Shades of Jae",
    ],
  ])("says when %s can't be played and tries again with Space", async (_label, start, playing) => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await start();
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    const source = audio.src;
    audio.dispatchEvent(new Event("error"));
    expect(await within(deck()).findByRole("alert")).toHaveTextContent(
      "Couldn't play that. Is the file still there?",
    );
    expect(deck()).toHaveTextContent(playing);
    expect(within(deck()).getByRole("button", { name: "Play" })).toBeInTheDocument();
    await user.keyboard(" ");
    expect(play).toHaveBeenCalledTimes(2);
    expect(audio.src).toBe(source);
    expect(within(deck()).queryByRole("alert")).not.toBeInTheDocument();
  });

  it.each([
    ["the command line", HOMEBREW],
    ["the app", REINSTALL],
  ])("says how %s gets ffmpeg back when a clip can't be cut without it", async (_, message) => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    server.use(
      http.get("/api/setup", () =>
        HttpResponse.json(setupStatus({ ffmpeg: { ready: false, missing: ["ffmpeg", "ffprobe"], message } })),
      ),
    );
    await user.keyboard("{Enter}");
    (play.mock.contexts[0] as HTMLAudioElement).dispatchEvent(new Event("error"));
    expect(await within(deck()).findByText(`Couldn't play that. ${message}, then try again.`)).toHaveRole(
      "alert",
    );
  });

  it("says when Crate isn't answering and tries again", async () => {
    server.use(http.get("/api/library", () => HttpResponse.error(), { once: true }));
    const user = await mountApp();
    expect(await screen.findByRole("alert")).toHaveTextContent("Crate isn't answering. Is it still running?");
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("option", { name: "Moodymann — Shades of Jae" })).toBeInTheDocument();
  });

  it("says when a save fails and keeps the changes", async () => {
    server.use(http.post("/api/save", () => HttpResponse.json({ error: "disk full" }, { status: 500 })));
    const user = await renderApp();
    await user.keyboard("{F7}");
    await user.type(screen.getByLabelText("Name"), "Keep{Enter}");
    await user.keyboard("{F9}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Couldn't save: disk full"));
    expect(screen.getByRole("button", { name: /Save/ })).toBeEnabled();
  });
});

group("quitting", () => {
  function lastGuard(invoke: { mock: { calls: unknown[][] } }): unknown {
    return invoke.mock.calls.filter(([command]) => command === "guard").at(-1)?.[1];
  }

  it("asks before quitting the desktop app with unsaved changes", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    const user = await renderApp();
    await user.keyboard("{F7}");
    await user.type(screen.getByLabelText("Name"), "Keep{Enter}");
    await user.keyboard("{F10}");
    const dialog = screen.getByRole("dialog", { name: "Quit" });
    await user.click(within(dialog).getByRole("button", { name: "Don't save" }));
    expect(invoke).toHaveBeenCalledWith("quit");
  });

  it("saves a run that didn't save before quitting", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    server.use(http.post("/api/runs", () => HttpResponse.error(), { once: true }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{Delete}");
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Couldn't save your runs"));
    await user.keyboard("{F10}");
    const dialog = screen.getByRole("dialog", { name: "Quit" });
    await user.click(within(dialog).getByRole("button", { name: "Save and quit" }));
    await waitFor(() => expect(invoke).toHaveBeenCalledWith("quit"));
    expect(posted).toEqual([{ runs: [expect.objectContaining({ tracks: ["/music/c.mp3"] })], deleted: [] }]);
  });

  it("asks before quitting the desktop app while a stick is being written", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    server.use(
      http.get("/api/usb", () =>
        HttpResponse.json(
          usbStatus({
            job: usbJob({
              state: "running",
              target: "/Volumes/TOMDJ",
              format: "aiff",
              step: "Copying",
              done: 12,
              total: 4264,
            }),
          }),
        ),
      ),
    );
    const user = await renderApp();
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByText("Copying · 12 of 4,264");
    await user.keyboard("{Alt>}c{/Alt}{F10}");
    const dialog = screen.getByRole("dialog", { name: "Quit" });
    expect(dialog).toHaveTextContent(
      "TOMDJ is still being written. Quit now and you'll need to write it again.",
    );
    await user.click(within(dialog).getByRole("button", { name: "Quit anyway" }));
    expect(invoke).toHaveBeenCalledWith("quit");
  });

  it("asks about both unsaved changes and the stick being written", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    server.use(
      http.get("/api/usb", () =>
        HttpResponse.json(
          usbStatus({ job: usbJob({ state: "running", target: "/Volumes/TOMDJ", format: "aiff" }) }),
        ),
      ),
    );
    const user = await renderApp();
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByText("Starting…");
    await user.keyboard("{Alt>}c{/Alt}{F7}");
    await user.type(screen.getByLabelText("Name"), "Keep{Enter}");
    await user.keyboard("{F10}");
    expect(screen.getByRole("dialog", { name: "Quit" })).toHaveTextContent(
      "Save your changes before you go? TOMDJ is still being written. Quit now and you'll need to write it again.",
    );
  });

  it("asks before quitting the desktop app while a mix is being made", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    server.use(
      http.get("/api/mixes/job", () => HttpResponse.json(idleJob({ state: "running", stage: "rendering" }))),
    );
    const user = await renderApp();
    await waitFor(() => expect(lastGuard(invoke)).toEqual({ reason: "a mix being made" }));
    await user.keyboard("{F10}");
    const dialog = screen.getByRole("dialog", { name: "Quit" });
    expect(dialog).toHaveTextContent("A mix is still being made. Quit now and you'll need to make it again.");
    await user.click(within(dialog).getByRole("button", { name: "Quit anyway" }));
    expect(invoke).toHaveBeenCalledWith("quit");
  });

  it("quits the desktop app without asking while a family is only being prepared", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    server.use(
      http.get("/api/mixes/job", () =>
        HttpResponse.json(idleJob({ state: "running", stage: "analysing 3/40", kind: "prepare" })),
      ),
    );
    const user = await renderApp();
    await user.keyboard("{Alt>}m{/Alt}");
    await screen.findByText("Analysing 3/40");
    await user.keyboard("{F10}");
    expect(screen.queryByRole("dialog", { name: "Quit" })).not.toBeInTheDocument();
    expect(invoke).toHaveBeenCalledWith("quit");
  });

  it("asks before quitting the desktop app while the library is being updated", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({ state: "running", steps: [pipelineStep("analyse", { state: "running" })] }),
        ),
      ),
    );
    const user = await renderApp();
    await user.keyboard("{Alt>}l{/Alt}");
    await waitFor(() => expect(lastGuard(invoke)).toEqual({ reason: "a library update" }));
    await user.keyboard("{F10}");
    expect(screen.getByRole("dialog", { name: "Quit" })).toHaveTextContent(
      "Your library is still updating. The next update picks up where it stops.",
    );
  });

  it("tells the desktop app when quitting would lose something", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    const user = await renderApp();
    await waitFor(() => expect(lastGuard(invoke)).toEqual({ reason: null }));
    await user.keyboard("{F7}");
    await user.type(screen.getByLabelText("Name"), "Keep{Enter}");
    await waitFor(() => expect(lastGuard(invoke)).toEqual({ reason: "unsaved changes" }));
    await user.keyboard("{F9}");
    await waitFor(() => expect(lastGuard(invoke)).toEqual({ reason: null }));
  });

  it("asks about unsaved changes when the desktop app is told to quit", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    const user = await renderApp();
    await user.keyboard("{F7}");
    await user.type(screen.getByLabelText("Name"), "Keep{Enter}");
    await act(() => window.crate?.quit());
    const dialog = await screen.findByRole("dialog", { name: "Quit" });
    expect(dialog).toHaveTextContent("Save your changes before you go?");
    expect(within(dialog).getByRole("button", { name: "Save and quit" })).toHaveFocus();
    expect(invoke).not.toHaveBeenCalledWith("quit");
  });

  it.each([
    ["Enter", "{Enter}"],
    ["Space", " "],
  ])("focuses Cancel when macOS asks to quit, so a stray %s doesn't quit", async (_key, press) => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    server.use(
      http.get("/api/mixes/job", () => HttpResponse.json(idleJob({ state: "running", stage: "rendering" }))),
    );
    const user = await renderApp();
    await waitFor(() => expect(lastGuard(invoke)).toEqual({ reason: "a mix being made" }));
    await act(() => window.crate?.quit({ unprompted: true }));
    const dialog = await screen.findByRole("dialog", { name: "Quit" });
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.keyboard(press);
    expect(invoke).not.toHaveBeenCalledWith("quit");
    expect(dialog).not.toBeInTheDocument();
  });

  it("focuses Cancel when macOS asks to quit while Crate's own quit dialog is open", async () => {
    const invoke = vi.fn(() => Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    server.use(
      http.get("/api/mixes/job", () => HttpResponse.json(idleJob({ state: "running", stage: "rendering" }))),
    );
    const user = await renderApp();
    await waitFor(() => expect(lastGuard(invoke)).toEqual({ reason: "a mix being made" }));
    await user.keyboard("{F10}");
    expect(
      within(screen.getByRole("dialog", { name: "Quit" })).getByRole("button", { name: "Quit anyway" }),
    ).toHaveFocus();
    await act(() => window.crate?.quit({ unprompted: true }));
    const dialog = screen.getByRole("dialog", { name: "Quit" });
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(invoke).not.toHaveBeenCalledWith("quit");
  });

  it("does not offer quitting in a browser tab", async () => {
    await renderApp();
    expect(screen.getByRole("button", { name: /Quit/ })).toBeDisabled();
  });
});

group("new versions", () => {
  type Replies = Partial<Record<string, () => Promise<unknown>>>;

  const AVAILABLE = { state: "available", version: "1.19.0", notes: null };
  const LATEST = { state: "latest", version: "1.18.0" };
  const SWITCH = "Check for a new version once a day";
  const PRIVACY = "Crate asks GitHub for the newest version and sends nothing about you.";

  function macApp(replies: Replies = {}) {
    const answers: Replies = { new_version_check: replies.new_version, ...replies };
    const invoke = vi.fn((command: string) => answers[command]?.() ?? Promise.resolve());
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    return invoke;
  }

  function asked(invoke: Mock, command: string): number {
    return invoke.mock.calls.filter(([each]) => each === command).length;
  }

  function menuBar(): HTMLElement {
    return screen.getByRole("navigation", { name: "Sections" });
  }

  function windowWidth(width: number): void {
    vi.spyOn(window, "innerWidth", "get").mockReturnValue(width);
  }

  const unchecked = () => Promise.resolve({ state: "unchecked" });

  it.each<[string, Replies | null]>([
    ["in a browser", null],
    ["in an app built without a new-version key", { new_version: () => Promise.resolve({ state: "off" }) }],
    ["when the app can't say", { new_version: () => Promise.reject(new Error("not allowed")) }],
  ])("hides new versions %s", async (_, replies) => {
    const invoke = replies ? macApp(replies) : null;
    const saved = savedSettings();
    const user = await openLibrary();
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    await user.keyboard("{F2}");
    const setup = screen.getByRole("dialog", { name: "Setup" });
    expect(within(setup).queryByRole("checkbox", { name: SWITCH })).not.toBeInTheDocument();
    expect(setup).not.toHaveTextContent(PRIVACY);
    await user.click(within(setup).getByRole("button", { name: "Cancel" }));
    await user.keyboard("{F1}");
    expect(screen.queryByRole("button", { name: /Check for a new version/ })).not.toBeInTheDocument();
    expect(invoke ? asked(invoke, "new_version_check") : 0).toBe(0);
    expect(saved.newVersionChecked).toBeUndefined();
  });

  it("checks once a day unless told not to, and keeps the choice in Setup, not the Library tab", async () => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    const saved = savedSettings();
    const user = await openLibrary();
    await waitFor(() => expect(asked(invoke, "new_version_check")).toBe(1));
    expect(Date.parse(saved.newVersionChecked ?? "")).toBeGreaterThan(Date.now() - 60_000);
    expect(saved.newVersions).toBeUndefined();
    expect(screen.queryByText("Crate is up to date")).not.toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: SWITCH })).not.toBeInTheDocument();
    await user.keyboard("{F2}");
    const setup = screen.getByRole("dialog", { name: "Setup" });
    expect(within(setup).getByRole("checkbox", { name: SWITCH })).toBeChecked();
    expect(setup).toHaveTextContent(PRIVACY);
  });

  it("turns the daily check off and on in Setup, and checks straight away when it goes on", async () => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    const saved = savedSettings({ newVersionChecked: new Date().toISOString() });
    const user = await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await user.keyboard("{F2}");
    await user.click(screen.getByRole("checkbox", { name: SWITCH }));
    await user.click(screen.getByRole("button", { name: "OK" }));
    await waitFor(() => expect(saved.newVersions).toBe(false));
    await user.keyboard("{F2}");
    const daily = screen.getByRole("checkbox", { name: SWITCH });
    expect(daily).not.toBeChecked();
    expect(asked(invoke, "new_version_check")).toBe(0);
    await user.click(daily);
    await user.click(screen.getByRole("button", { name: "OK" }));
    await waitFor(() => expect(saved.newVersions).toBe(true));
    await waitFor(() => expect(asked(invoke, "new_version_check")).toBe(1));
    expect(screen.queryByText("Crate is up to date")).not.toBeInTheDocument();
  });

  it("leaves the daily check as it was when Setup is cancelled", async () => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    const saved = savedSettings({ newVersions: false });
    const user = await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await user.keyboard("{F2}");
    const daily = screen.getByRole("checkbox", { name: SWITCH });
    expect(daily).not.toBeChecked();
    await user.click(daily);
    expect(daily).toBeChecked();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(saved.newVersions).toBe(false);
    expect(asked(invoke, "new_version_check")).toBe(0);
    await user.keyboard("{F2}");
    expect(screen.getByRole("checkbox", { name: SWITCH })).not.toBeChecked();
  });

  it("keeps the clip length and the daily check when their saves come back out of order", async () => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    const saved = savedSettings({ newVersionChecked: new Date().toISOString() });
    const clipSaved = signal();
    server.use(
      http.post("/api/settings", async ({ request }) => {
        const changes = (await request.json()) as Partial<Settings>;
        const reply = { ...Object.assign(saved, changes) };
        if ("clip" in changes) {
          await clipSaved.promise;
        }
        return HttpResponse.json(reply);
      }),
    );
    const user = await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await user.keyboard("{F2}");
    await user.click(screen.getByRole("radio", { name: /Full track/ }));
    await user.click(screen.getByRole("checkbox", { name: SWITCH }));
    await user.click(screen.getByRole("button", { name: "OK" }));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    clipSaved.fire();
    await waitFor(() => expect(saved.newVersions).toBe(false));
    await waitFor(() => expect(deck()).toHaveTextContent("full tracks"));
    await user.keyboard("{F2}");
    expect(screen.getByRole("checkbox", { name: SWITCH })).not.toBeChecked();
  });

  it("leaves the daily check off when Setup opened before the settings arrived", async () => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    const saved = savedSettings({ newVersions: false });
    const arrived = signal();
    const served = vi.fn();
    server.use(
      http.get("/api/settings", async () => {
        await arrived.promise;
        served();
        return HttpResponse.json(saved);
      }),
    );
    const user = await mountApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await user.keyboard("{F2}");
    const setup = screen.getByRole("dialog", { name: "Setup" });
    arrived.fire();
    await waitFor(() => expect(served).toHaveBeenCalled());
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    await user.click(within(setup).getByRole("button", { name: "OK" }));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(saved.newVersions).toBe(false);
    expect(asked(invoke, "new_version_check")).toBe(0);
  });

  it("says when Setup couldn't save the daily check", async () => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    const saved = savedSettings({ newVersionChecked: new Date().toISOString() });
    const user = await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    server.use(http.post("/api/settings", () => HttpResponse.json({ error: "disk full" }, { status: 500 })));
    await user.keyboard("{F2}");
    await user.click(screen.getByRole("checkbox", { name: SWITCH }));
    await user.click(screen.getByRole("button", { name: "OK" }));
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Couldn't save the daily check for a new version: disk full",
    );
    expect(saved.newVersions).toBeUndefined();
    await user.keyboard("{F2}");
    expect(screen.getByRole("checkbox", { name: SWITCH })).toBeChecked();
  });

  it("leaves the daily check out of the Welcome screen and waits until set-up is over", async () => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    server.use(http.get("/api/setup", () => HttpResponse.json(setupStatus({ first_run: true }))));
    savedSettings();
    const user = await mountApp();
    const welcome = await screen.findByRole("region", { name: "Welcome to Crate" });
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(within(welcome).queryByRole("checkbox", { name: SWITCH })).not.toBeInTheDocument();
    expect(asked(invoke, "new_version_check")).toBe(0);
    await user.click(screen.getByRole("button", { name: "Skip setup for now" }));
    await waitFor(() => expect(asked(invoke, "new_version_check")).toBe(1));
  });

  it("doesn't check by itself while the Welcome screen is still loading", async () => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    const setup = signal();
    server.use(
      http.get("/api/setup", async () => {
        await setup.promise;
        return HttpResponse.json(setupStatus({ first_run: true }));
      }),
    );
    const saved = savedSettings();
    await mountApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    setup.fire();
    await screen.findByRole("region", { name: "Welcome to Crate" });
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(asked(invoke, "new_version_check")).toBe(0);
    expect(saved.newVersionChecked).toBeUndefined();
  });

  it.each<[string, Partial<Settings>, number]>([
    ["when it never has", {}, 1],
    ["a day after it last did", { newVersionChecked: "2026-01-01T09:00:00Z" }, 1],
    ["within a day of the last time", { newVersionChecked: new Date().toISOString() }, 0],
    ["when the daily check is on", { newVersions: true }, 1],
    ["when the daily check is off", { newVersions: false }, 0],
  ])("checks by itself %s", async (_, initial, checks) => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    savedSettings(initial);
    await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(asked(invoke, "new_version_check")).toBe(checks);
  });

  it("checks again a day later while Crate stays open", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    const saved = savedSettings();
    await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version_check")).toBe(1));
    const first = saved.newVersionChecked;
    await vi.advanceTimersByTimeAsync(23 * HOUR_MS);
    expect(asked(invoke, "new_version_check")).toBe(1);
    await vi.advanceTimersByTimeAsync(HOUR_MS);
    await waitFor(() => expect(asked(invoke, "new_version_check")).toBe(2));
    expect(Date.parse(saved.newVersionChecked ?? "") - Date.parse(first ?? "")).toBeGreaterThanOrEqual(
      DAY_MS,
    );
  });

  it.each<[string, () => void]>([
    [
      "a mix to finish",
      () =>
        server.use(
          http.get("/api/mixes/job", () =>
            HttpResponse.json(idleJob({ state: "running", stage: "rendering" })),
          ),
        ),
    ],
    ["a stick write to finish", () => writing()],
    ["a library update to finish", () => updating()],
  ])("waits for %s before checking by itself", async (_, busy) => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    savedSettings();
    busy();
    await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(asked(invoke, "new_version_check")).toBe(0);
  });

  it("checks by itself once a stick write finishes", async () => {
    const invoke = macApp({ new_version: unchecked, new_version_check: () => Promise.resolve(LATEST) });
    savedSettings();
    writing();
    await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(asked(invoke, "new_version_check")).toBe(0);
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus())));
    await waitFor(() => expect(asked(invoke, "new_version_check")).toBe(1), { timeout: 3000 });
  });

  it("shows a new version in the menu bar and Help, and restarts to install it", async () => {
    const invoke = macApp({ new_version: () => Promise.resolve(AVAILABLE) });
    const user = await renderApp();
    expect(await within(menuBar()).findByText("Crate 1.19.0 is available")).toBeInTheDocument();
    await user.keyboard("{F1}");
    const help = screen.getByRole("dialog", { name: "Help" });
    expect(within(help).getByText("Crate 1.19.0 is available.")).toBeInTheDocument();
    expect(within(help).getByRole("button", { name: "OK" })).toHaveFocus();
    await user.click(within(help).getByRole("button", { name: "Restart to update" }));
    expect(invoke).toHaveBeenCalledWith("new_version_install");
  });

  it("keeps showing a new version when a later daily check fails", async () => {
    const invoke = macApp({
      new_version: () => Promise.resolve(AVAILABLE),
      new_version_check: () => Promise.resolve({ state: "failed", problem: "offline" }),
    });
    savedSettings();
    await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version_check")).toBe(1));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(within(menuBar()).getByText("Crate 1.19.0 is available")).toBeInTheDocument();
    expect(screen.queryByText("offline")).not.toBeInTheDocument();
  });

  it("installs only once when Restart to update is clicked twice", async () => {
    const invoke = macApp({
      new_version: () => Promise.resolve(AVAILABLE),
      new_version_install: () => new Promise(() => {}),
    });
    const user = await renderApp();
    await user.click(await within(menuBar()).findByRole("button", { name: "Restart to update" }));
    await user.click(await within(menuBar()).findByRole("button", { name: "Installing…" }));
    expect(asked(invoke, "new_version_install")).toBe(1);
  });

  it("won't restart for a new version while changes are unsaved, and says why", async () => {
    windowWidth(1120);
    const invoke = macApp({ new_version: () => Promise.resolve(AVAILABLE) });
    const user = await renderApp();
    await user.keyboard("{F7}");
    await user.type(screen.getByLabelText("Name"), "Keep{Enter}");
    const restart = await within(menuBar()).findByRole("button", { name: "Restart to update" });
    const why = "Crate can't restart yet, because of unsaved changes.";
    expect(restart).toHaveAttribute("aria-disabled", "true");
    expect(restart).toHaveAttribute("title", why);
    await user.click(restart);
    expect(screen.getByRole("status")).toHaveTextContent(/^Can't restart yet: unsaved changes$/);
    expect(screen.getByRole("status")).toHaveAttribute("title", why);
    expect(within(menuBar()).queryByText(/is available/)).not.toBeInTheDocument();
    expect(within(menuBar()).getByRole("button", { name: "Restart to update" })).toBe(restart);
    await user.keyboard("{F1}");
    const help = screen.getByRole("dialog", { name: "Help" });
    expect(within(help).getByRole("button", { name: "Restart to update" })).toBeDisabled();
    expect(within(help).getByText(why)).toBeInTheDocument();
    expect(asked(invoke, "new_version_install")).toBe(0);
  });

  function guards(invoke: Mock): unknown[] {
    return invoke.mock.calls.filter(([command]) => command === "guard").map(([, args]) => args);
  }

  const writing = () =>
    server.use(
      http.get("/api/usb", () =>
        HttpResponse.json(
          usbStatus({ job: usbJob({ state: "running", target: "/Volumes/TOMDJ", format: "aiff" }) }),
        ),
      ),
    );
  const updating = () =>
    server.use(http.get("/api/pipeline", () => HttpResponse.json(pipelineStatus({ state: "running" }))));

  it.each<[string, string, () => void]>([
    ["a stick is being written", "a stick being written", writing],
    ["the library is being updated", "a library update", updating],
  ])("won't restart for a new version while %s, without opening its tab", async (_, reason, busy) => {
    busy();
    const invoke = macApp({ new_version: () => Promise.resolve(AVAILABLE) });
    const user = await renderApp();
    const restart = await within(menuBar()).findByRole("button", { name: "Restart to update" });
    const why = `Crate can't restart yet, because of ${reason}.`;
    await waitFor(() => expect(restart).toHaveAttribute("title", why));
    expect(restart).toHaveAttribute("aria-disabled", "true");
    expect(guards(invoke).at(-1)).toEqual({ reason });
    await user.click(restart);
    expect(screen.getByRole("status")).toHaveTextContent(`Can't restart yet: ${reason}`);
    expect(screen.getByRole("status")).toHaveAttribute("title", why);
    expect(asked(invoke, "new_version_install")).toBe(0);
  });

  it.each<[number, number]>([
    [1120, 1],
    [960, 0],
  ])("shows why it can't restart yet whole at %i pixels", async (width, buttons) => {
    windowWidth(width);
    writing();
    macApp({ new_version: () => Promise.resolve(AVAILABLE) });
    const user = await renderApp();
    const restart = await within(menuBar()).findByRole("button", { name: "Restart to update" });
    await waitFor(() => expect(restart).toHaveAttribute("aria-disabled", "true"));
    await user.click(restart);
    expect(screen.getByRole("status")).toHaveTextContent("Can't restart yet: a stick being written");
    expect(within(menuBar()).queryAllByRole("button", { name: "Restart to update" })).toHaveLength(buttons);
  });

  it("looks again at what's running before it restarts for a new version", async () => {
    const invoke = macApp({ new_version: () => Promise.resolve(AVAILABLE) });
    const user = await renderApp();
    const restart = await within(menuBar()).findByRole("button", { name: "Restart to update" });
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(restart).toHaveAttribute("aria-disabled", "false");
    writing();
    await user.click(restart);
    await waitFor(() => expect(guards(invoke).at(-1)).toEqual({ reason: "a stick being written" }));
    expect(screen.getByRole("status")).toHaveAttribute(
      "title",
      "Crate can't restart yet, because of a stick being written.",
    );
    expect(asked(invoke, "new_version_install")).toBe(0);
  });

  it("says up front when Crate can't install a new version from where it runs", async () => {
    const blocked =
      "Crate is running from a disk image or another disk, so it can't install a new version. Move it to Applications and open it from there.";
    const invoke = macApp({ new_version: () => Promise.resolve({ ...AVAILABLE, blocked }) });
    const user = await renderApp();
    expect(await within(menuBar()).findByText("Crate 1.19.0 is available")).toHaveAttribute("title", blocked);
    expect(within(menuBar()).queryByRole("button", { name: "Restart to update" })).not.toBeInTheDocument();
    await user.keyboard("{F1}");
    const help = screen.getByRole("dialog", { name: "Help" });
    expect(within(help).getByText("Crate 1.19.0 is available.")).toBeInTheDocument();
    expect(within(help).getByText(blocked)).toBeInTheDocument();
    expect(within(help).queryByRole("button", { name: "Restart to update" })).not.toBeInTheDocument();
    expect(asked(invoke, "new_version_install")).toBe(0);
  });

  it("says why a new version couldn't be installed", async () => {
    const problem =
      "Crate is running from a disk image or another disk, so it can't install a new version. Move it to Applications and open it from there.";
    macApp({
      new_version: () => Promise.resolve(AVAILABLE),
      new_version_install: () => Promise.reject(problem),
    });
    const user = await renderApp();
    await user.click(await within(menuBar()).findByRole("button", { name: "Restart to update" }));
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Couldn't update to 1.19.0 · F1 says why"),
    );
    expect(screen.getByRole("status")).toHaveAttribute("title", problem);
    await user.keyboard("{F1}");
    expect(within(screen.getByRole("dialog", { name: "Help" })).getByRole("alert")).toHaveTextContent(
      problem,
    );
  });

  it.each<[string, Replies, string]>([
    [
      "a failed install",
      {
        new_version: () => Promise.resolve(AVAILABLE),
        new_version_install: () => Promise.reject("Couldn't install Crate 1.19.0: cancelled"),
      },
      "Restart to update",
    ],
    [
      "a failed check",
      {
        new_version: unchecked,
        new_version_check: () => Promise.resolve({ state: "failed", problem: "Couldn't check: offline" }),
      },
      "Check for a new version",
    ],
  ])("says what went wrong under the button in Help after %s", async (_, replies, name) => {
    macApp(replies);
    const user = await renderApp();
    await user.keyboard("{F1}");
    const help = screen.getByRole("dialog", { name: "Help" });
    const button = await within(help).findByRole("button", { name });
    await user.click(button);
    const alert = await within(help).findByRole("alert");
    expect(button.compareDocumentPosition(alert) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it.each<[string, object, string, string | null, "ok" | "error"]>([
    ["no newer version", LATEST, "Crate is up to date", null, "ok"],
    [
      "a failed check",
      { state: "failed", problem: "Couldn't check for a new version: offline" },
      "Couldn't check · F1 says why",
      "Couldn't check for a new version: offline",
      "error",
    ],
  ])("shows what Check for New Version… found: %s", async (_, news, text, full, tone) => {
    macApp({ new_version: unchecked });
    await renderApp();
    await waitFor(() => expect(window.crate?.newVersion).toBeDefined());
    await act(() => window.crate?.newVersion(news));
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent(text);
    expect(status.getAttribute("title")).toBe(full);
    expect(status).toHaveClass(tone);
  });

  it("shows a new version Check for New Version… found", async () => {
    macApp({ new_version: unchecked });
    await renderApp();
    await waitFor(() => expect(window.crate?.newVersion).toBeDefined());
    await act(() => window.crate?.newVersion(AVAILABLE));
    expect(within(menuBar()).getByText("Crate 1.19.0 is available")).toBeInTheDocument();
  });

  it.each<[string, () => Promise<unknown>, string]>([
    ["is up to date", () => Promise.resolve(LATEST), "Crate is up to date."],
    [
      "can't reach GitHub",
      () => Promise.resolve({ state: "failed", problem: "Couldn't check for a new version: offline" }),
      "Couldn't check for a new version: offline",
    ],
    ["can't ask the app", () => Promise.reject(new Error("gone")), "Couldn't check for a new version."],
  ])("checks from Help and says when Crate %s", async (_, reply, text) => {
    const invoke = macApp({ new_version: unchecked, new_version_check: reply });
    const user = await renderApp();
    await waitFor(() => expect(asked(invoke, "new_version")).toBe(1));
    await user.keyboard("{F1}");
    const help = screen.getByRole("dialog", { name: "Help" });
    await user.click(await within(help).findByRole("button", { name: "Check for a new version" }));
    expect(await within(help).findByText(text)).toBeInTheDocument();
  });
});

group("usb sticks", () => {
  type Started = { target: string; format: UsbFormat; check: boolean; prune: number; stick: string };

  const WRITING = usbJob({
    state: "running",
    target: "/Volumes/TOMDJ",
    format: "aiff",
    step: "Copying and converting music",
    done: 12,
    total: 4264,
    current: "Shades of Jae.aiff",
  });

  function menu(): HTMLElement {
    return screen.getByRole("navigation", { name: "Sections" });
  }

  function sticks(): HTMLElement {
    return screen.getByRole("listbox", { name: "Sticks" });
  }

  async function openUsb() {
    const user = await renderApp();
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByRole("listbox", { name: "Sticks" });
    return user;
  }

  it.each([
    ["Lossless", "FLAC and ALAC become AIFF. Best sound, biggest stick."],
    ["Smaller", "Everything as 320 kbps MP3. About a third of the space."],
  ])("says what %s puts on the stick", async (_sound, about) => {
    await openUsb();
    expect(screen.getByText(about)).toBeInTheDocument();
  });

  it("opens the sticks plugged in with Alt+S and says what a write needs", async () => {
    await openUsb();
    expect(within(menu()).getByRole("button", { name: "USB", current: "page" })).toHaveAttribute(
      "title",
      "Write your crates to a USB stick (Alt+S)",
    );
    expect(within(sticks()).getByRole("option", { name: /TOMDJ/, selected: true })).toHaveTextContent(
      /TOMDJ\s*FAT32 · 64 GB · 41 GB free/,
    );
    expect(screen.getByRole("radio", { name: "Lossless" })).toBeChecked();
    expect(screen.getByText("about 38 GB")).toBeInTheDocument();
    expect(screen.getByText("about 14 GB")).toBeInTheDocument();
    expect(screen.getByText(/^Needs about 38 GB · TOMDJ has 41 GB free$/)).toBeInTheDocument();
    expect(screen.getByText(/^Format sticks/)).toHaveTextContent(
      "Format sticks as MS-DOS (FAT32) in Disk Utility. Press R to look again.",
    );
    expect(screen.getByText(/^Writes your crates/)).toHaveTextContent(
      "Writes your crates, playlists and runs for CDJs and XDJs.",
    );
    expect(
      within(screen.getByRole("region", { name: "Sticks" })).getByText(/OneLibrary players/),
    ).toHaveTextContent(
      "CDJ-3000X, XDJ-AZ and other OneLibrary players: open the stick once in rekordbox 7.3+.",
    );
  });

  it("says when a stick has all the music in the sound you pick, but still needs writing", async () => {
    server.use(
      http.get("/api/usb", () =>
        HttpResponse.json(usbStatus({ volumes: [stickVolume({ needed: { aiff: 0, mp3: 109_000_000 } })] })),
      ),
    );
    await openUsb();
    expect(
      screen.getByText(/^No new music \(a write still updates playlists\) · TOMDJ has 41 GB free$/),
    ).toBeInTheDocument();
    expect(screen.getByText("no new music")).toBeInTheDocument();
    expect(screen.getByText("about 109 MB")).toBeInTheDocument();
  });

  it("looks for sticks once when the tab opens, not over and over", async () => {
    const asked = { count: 0 };
    server.use(
      http.get("/api/usb", () => {
        asked.count += 1;
        return HttpResponse.json(usbStatus());
      }),
    );
    await openUsb();
    await new Promise((resolve) => setTimeout(resolve, 300));
    expect(asked.count).toBe(1);
  });

  it("offers to find the beat grids still missing, with G", async () => {
    const started = { count: 0 };
    server.use(
      http.get("/api/grids", () => HttpResponse.json(gridsStatus({ waiting: 1234 }))),
      http.post("/api/grids", () => {
        started.count += 1;
        return HttpResponse.json(gridsStatus({ state: "running", steps: [gridsStep()] }), { status: 202 });
      }),
    );
    const user = await openUsb();
    expect(await screen.findByText("! 1,234 tracks have no beat grid yet.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Find beat grids" }));
    await user.keyboard("g");
    await waitFor(() => expect(started.count).toBeGreaterThanOrEqual(1));
  });

  it("shows the beat grids being found and stops them", async () => {
    const stopped = { count: 0 };
    server.use(
      http.get("/api/grids", () =>
        HttpResponse.json(
          gridsStatus({
            state: "running",
            steps: [gridsStep({ message: "analysing 20/225 tracks, 0.17 a second, about 20 min left" })],
            waiting: 205,
          }),
        ),
      ),
      http.post("/api/grids/stop", () => {
        stopped.count += 1;
        return HttpResponse.json(gridsStatus({ state: "stopped" }));
      }),
    );
    const user = await openUsb();
    expect(
      await screen.findByText(
        "Finding beat grids: analysing 20/225 tracks, 0.17 a second, about 20 min left",
      ),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Stop finding grids" }));
    expect(stopped.count).toBe(1);
  });

  it("says nothing about beat grids when every track has been analysed", async () => {
    await openUsb();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.queryByRole("button", { name: "Find beat grids" })).not.toBeInTheDocument();
    expect(screen.queryByText(/no beat grid yet/)).not.toBeInTheDocument();
  });

  it("works out what a write needs in the sound you pick", async () => {
    const user = await openUsb();
    await user.click(screen.getByRole("radio", { name: "Smaller" }));
    expect(screen.getByText(/^Needs about 14 GB · TOMDJ has 41 GB free$/)).toBeInTheDocument();
  });

  it("says how big the library is on a stick before one is plugged in", async () => {
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [] }))));
    const user = await renderApp();
    await user.keyboard("{Alt>}s{/Alt}");
    expect(await screen.findByText("No sticks plugged in.")).toBeInTheDocument();
    expect(screen.getByText("about 199 GB")).toBeInTheDocument();
    expect(screen.getByText("about 70 GB")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "5Write" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "7Eject" })).toBeDisabled();
  });

  it("picks another stick with the arrow keys", async () => {
    const spare = stickVolume({ path: "/Volumes/SPARE", name: "SPARE", free: 7_900_000_000 });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [stickVolume(), spare] }))));
    const user = await openUsb();
    await user.keyboard("{ArrowDown}");
    expect(within(sticks()).getByRole("option", { name: /SPARE/ })).toHaveAttribute("aria-selected", "true");
    expect(
      screen.getByText(/^Needs about 38 GB · SPARE has 7\.9 GB free · not enough room$/),
    ).toBeInTheDocument();
  });

  it("says why a stick can't be written to", async () => {
    const reason = "tomdrive is ExFAT, and only FAT16 or FAT32 work in every player";
    const tomdrive = stickVolume({
      path: "/Volumes/tomdrive",
      name: "tomdrive",
      filesystem: "ExFAT",
      usable: false,
      reason,
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [tomdrive] }))));
    await openUsb();
    expect(within(sticks()).getByRole("option", { name: /tomdrive/ })).toHaveTextContent(reason);
    expect(screen.getByRole("button", { name: "Write to stick" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "5Write" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "6Check" })).toBeDisabled();
  });

  it("checks what a write would do", async () => {
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await openUsb();
    const checked = usbJob({
      state: "done",
      check: true,
      target: "/Volumes/TOMDJ",
      format: "aiff",
      plan: usbPlan({ cleared: 5, backup: 3_200_000 }),
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: checked }))));
    await user.keyboard("k");
    await waitFor(() =>
      expect(started).toEqual([
        { target: "/Volumes/TOMDJ", format: "aiff", check: true, prune: 0, stick: "6E5F-1A2B" },
      ]),
    );
    const plan = await screen.findByLabelText("What a write does");
    expect(plan).toHaveTextContent(/Tracks\s*4,264 in 131 playlists/);
    expect(plan).toHaveTextContent(/Convert\s*2,587/);
    expect(plan).toHaveTextContent(/Back up the old library\s*3\.2 MB to your Mac/);
    expect(plan).toHaveTextContent(/Clear rekordbox's copy\s*5 files, kept on your Mac/);
    expect(screen.getByText(/^Needs 37 GB · TOMDJ has 41 GB free$/)).toBeInTheDocument();
    expect(within(menu()).getByRole("status")).toHaveTextContent("Checked TOMDJ: see USB");
  });

  it("keeps a check's outcome on show until the USB tab is opened", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const checking = usbJob({ state: "running", check: true, target: "/Volumes/TOMDJ", format: "aiff" });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: checking }))));
    const user = await openUsb();
    await user.keyboard("{Alt>}c{/Alt}");
    const checked = usbJob({ ...checking, state: "done", plan: usbPlan() });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: checked }))));
    await vi.waitFor(async () => {
      await vi.advanceTimersByTimeAsync(1000);
      expect(within(menu()).getByRole("status")).toHaveTextContent("Checked TOMDJ: see USB");
    });
    await vi.advanceTimersByTimeAsync(10_000);
    expect(within(menu()).getByRole("status")).toHaveTextContent("Checked TOMDJ: see USB");
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByLabelText("What a write does");
    expect(within(menu()).getByRole("status")).toHaveTextContent("Checked TOMDJ: see USB");
  });

  it("puts what stops a write before what the write would do", async () => {
    const problem = "TOMDJ needs 52 GB but has 41 GB free";
    const checked = usbJob({
      state: "done",
      check: true,
      target: "/Volumes/TOMDJ",
      format: "aiff",
      plan: usbPlan({ problems: [problem] }),
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: checked }))));
    await openUsb();
    const plan = screen.getByLabelText("What a write would do once that's fixed");
    expect(screen.getByText("What a write would do once that's fixed")).toBeVisible();
    expect(plan).not.toHaveTextContent("rekordbox's copy");
    expect(plan).not.toHaveTextContent("Back up");
    expect(
      screen.getByText(problem).compareDocumentPosition(plan) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("doesn't show a check made for the other sound", async () => {
    const checked = usbJob({
      state: "done",
      check: true,
      target: "/Volumes/TOMDJ",
      format: "aiff",
      plan: usbPlan(),
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: checked }))));
    const user = await openUsb();
    expect(screen.getByLabelText("What a write does")).toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: "Smaller" }));
    expect(screen.queryByLabelText("What a write does")).not.toBeInTheDocument();
    expect(screen.getByText(/^Needs about 14 GB · TOMDJ has 41 GB free$/)).toBeInTheDocument();
  });

  it("doesn't show a check made on another stick with the same name", async () => {
    const checked = usbJob({
      state: "done",
      check: true,
      target: "/Volumes/TOMDJ",
      format: "aiff",
      plan: usbPlan(),
    });
    const another = stickVolume({ id: "0B5E-11A1" });
    server.use(
      http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [another], job: checked }))),
    );
    await openUsb();
    expect(screen.queryByLabelText("What a write does")).not.toBeInTheDocument();
    expect(screen.getByText(/^Needs about 38 GB · TOMDJ has 41 GB free$/)).toBeInTheDocument();
  });

  const GUARD =
    "this would remove 480 of the 4264 tracks on TOMDJ, and their deck cues: check your music is reachable";
  const SHOWN =
    "This would remove 480 of the 4264 tracks on TOMDJ, and their deck cues: check your music is reachable";

  it.each([
    [
      "a refused write",
      usbJob({ state: "failed", target: "/Volumes/TOMDJ", format: "aiff", error: GUARD, dropping: 480 }),
    ],
    [
      "a check",
      usbJob({
        state: "done",
        check: true,
        target: "/Volumes/TOMDJ",
        format: "aiff",
        plan: usbPlan({ dropping: 480, problems: [GUARD] }),
      }),
    ],
  ])("starts what %s found with a capital letter", async (_job, job) => {
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job }))));
    await openUsb();
    expect(screen.getByText(SHOWN)).toBeInTheDocument();
  });

  const HOLDS =
    "TOMDJ holds your music folder /Volumes/TOMDJ/Contents, so Crate won't write to it: move the music to your Mac or use another stick";

  it.each([
    [
      "a refused write",
      usbJob({ state: "failed", target: "/Volumes/TOMDJ", format: "aiff", error: GUARD, dropping: 480 }),
    ],
    [
      "a check",
      usbJob({
        state: "done",
        check: true,
        target: "/Volumes/TOMDJ",
        format: "aiff",
        plan: usbPlan({ dropping: 480, problems: [GUARD] }),
      }),
    ],
  ])("never offers to write anyway to a stick that holds a music folder after %s", async (_job, job) => {
    const holding = stickVolume({ usable: false, reason: HOLDS });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [holding], job }))));
    const user = await openUsb();
    expect(within(sticks()).getByRole("option", { name: /TOMDJ/ })).toHaveTextContent(HOLDS);
    expect(screen.queryByText(/write anyway/)).not.toBeInTheDocument();
    await user.keyboard("{F5}");
    expect(screen.queryByRole("dialog", { name: "Write to TOMDJ" })).not.toBeInTheDocument();
  });

  it("counts a single playlist as one playlist", async () => {
    const checked = usbJob({
      state: "done",
      check: true,
      target: "/Volumes/TOMDJ",
      format: "aiff",
      plan: usbPlan({ tracks: 7, playlists: 1 }),
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: checked }))));
    await openUsb();
    expect(screen.getByText("7 in 1 playlist")).toBeInTheDocument();
  });

  it("counts a single file a write takes off the stick as one file", async () => {
    const refused = usbJob({
      state: "failed",
      target: "/Volumes/TOMDJ",
      format: "aiff",
      error:
        "TOMDJ holds 1 file Crate didn't put there, which writing would remove: use another stick, or move them off it",
      dropping: 1,
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: refused }))));
    const user = await openUsb();
    await user.keyboard("{F5}");
    expect(screen.getByRole("dialog", { name: "Write to TOMDJ" })).toHaveTextContent(
      "This write takes 1 file off TOMDJ, deck cues included,",
    );
  });

  it("asks before a write takes a lot of files off the stick", async () => {
    const checked = usbJob({
      state: "done",
      check: true,
      target: "/Volumes/TOMDJ",
      format: "aiff",
      plan: usbPlan({ dropping: 480, problems: [GUARD] }),
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: checked }))));
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await openUsb();
    expect(screen.getByText(SHOWN)).toBeInTheDocument();
    expect(screen.getByText(reads("Press F5 to write anyway and take them off TOMDJ."))).toBeInTheDocument();
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Write to TOMDJ" });
    expect(dialog).toHaveTextContent(
      "This write takes 480 files off TOMDJ, deck cues included, and keeps no copy. Check your music is reachable. Write anyway?",
    );
    await user.click(within(dialog).getByRole("button", { name: "Remove and write" }));
    await waitFor(() =>
      expect(started).toEqual([
        { target: "/Volumes/TOMDJ", format: "aiff", check: false, prune: 480, stick: "6E5F-1A2B" },
      ]),
    );
  });

  it("offers to take the files off after a write was refused for them", async () => {
    const refused = usbJob({
      state: "failed",
      target: "/Volumes/TOMDJ",
      format: "aiff",
      error: GUARD,
      dropping: 480,
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: refused }))));
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await openUsb();
    expect(screen.getByText(reads("Press F5 to write anyway and take them off TOMDJ."))).toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: "Smaller" }));
    expect(
      screen.queryByText(reads("Press F5 to write anyway and take them off TOMDJ.")),
    ).not.toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: "Lossless" }));
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Write to TOMDJ" });
    await user.click(within(dialog).getByRole("button", { name: "Remove and write" }));
    await waitFor(() =>
      expect(started).toEqual([
        { target: "/Volumes/TOMDJ", format: "aiff", check: false, prune: 480, stick: "6E5F-1A2B" },
      ]),
    );
  });

  it("keeps a refused write's offer to take files off with the stick it was refused for", async () => {
    const refused = usbJob({
      state: "failed",
      target: "/Volumes/TOMDJ",
      stick: "0B5E-0000",
      format: "aiff",
      error: GUARD,
      dropping: 480,
      log: [GUARD],
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: refused }))));
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await openUsb();
    expect(
      screen.queryByText(reads("Press F5 to write anyway and take them off TOMDJ.")),
    ).not.toBeInTheDocument();
    expect(screen.queryByText(SHOWN)).not.toBeInTheDocument();
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Write to TOMDJ" });
    await user.click(within(dialog).getByRole("button", { name: "Write" }));
    await waitFor(() =>
      expect(started).toEqual([
        { target: "/Volumes/TOMDJ", format: "aiff", check: false, prune: 0, stick: "6E5F-1A2B" },
      ]),
    );
  });

  it("forgets how many tracks a refused write would take off once you start a library update", async () => {
    const refused = usbJob({
      state: "failed",
      target: "/Volumes/TOMDJ",
      stick: "6E5F-1A2B",
      format: "aiff",
      error: GUARD,
      dropping: 480,
      log: [GUARD],
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: refused }))));
    const user = await openUsb();
    expect(
      await screen.findByText(reads("Press F5 to write anyway and take them off TOMDJ.")),
    ).toBeInTheDocument();
    await user.keyboard("{Alt>}l{/Alt}");
    server.use(
      http.get("/api/usb", () => delay("infinite")),
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "done",
            steps: [pipelineStep("cluster", { state: "done", summary: "Built 38 crates" })],
          }),
        ),
      ),
    );
    await user.keyboard("{F5}");
    await waitFor(() => expect(within(menu()).getByRole("status")).toHaveTextContent("Library updated"), {
      timeout: 3000,
    });
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByRole("listbox", { name: "Sticks" });
    expect(
      screen.queryByText(reads("Press F5 to write anyway and take them off TOMDJ.")),
    ).not.toBeInTheDocument();
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Write to TOMDJ" });
    expect(within(dialog).getByRole("button", { name: "Write" })).toBeInTheDocument();
  });

  it("forgets the count even when a stick look-up was on its way as the update started", async () => {
    const refused = usbJob({
      state: "failed",
      target: "/Volumes/TOMDJ",
      stick: "6E5F-1A2B",
      format: "aiff",
      error: GUARD,
      dropping: 480,
      log: [GUARD],
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: refused }))));
    const user = await openUsb();
    expect(
      await screen.findByText(reads("Press F5 to write anyway and take them off TOMDJ.")),
    ).toBeInTheDocument();
    const reached = signal();
    const released = signal();
    server.use(
      http.get(
        "/api/usb",
        async () => {
          reached.fire();
          await released.promise;
          return HttpResponse.json(
            usbStatus({ volumes: [stickVolume({ free: 12_000_000_000 })], job: refused }),
          );
        },
        { once: true },
      ),
    );
    await user.keyboard("r");
    await reached.promise;
    server.use(http.get("/api/usb", () => delay("infinite")));
    await user.keyboard("{Alt>}l{/Alt}");
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({
            state: "done",
            steps: [pipelineStep("cluster", { state: "done", summary: "Built 38 crates" })],
          }),
        ),
      ),
    );
    await user.keyboard("{F5}");
    await waitFor(() => expect(within(menu()).getByRole("status")).toHaveTextContent("Library updated"), {
      timeout: 3000,
    });
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByRole("listbox", { name: "Sticks" });
    released.fire();
    expect(await screen.findByText("FAT32 · 64 GB · 12 GB free")).toBeInTheDocument();
    expect(
      screen.queryByText(reads("Press F5 to write anyway and take them off TOMDJ.")),
    ).not.toBeInTheDocument();
  });

  it("keeps a failed write's problem and output with the stick it was for", async () => {
    const failed = usbJob({
      state: "failed",
      target: "/Volumes/TOMDJ",
      format: "aiff",
      error: "rekordbox is running: quit it first",
      log: ["Planning", "rekordbox is running: quit it first"],
    });
    const spare = stickVolume({ path: "/Volumes/SPARE", name: "SPARE" });
    server.use(
      http.get("/api/usb", () =>
        HttpResponse.json(usbStatus({ volumes: [stickVolume(), spare], job: failed })),
      ),
    );
    const user = await openUsb();
    expect(screen.getByRole("log", { name: "Output" })).toHaveTextContent("Planning");
    await user.click(screen.getByRole("option", { name: /SPARE/ }));
    expect(screen.getByText("Write to SPARE")).toBeInTheDocument();
    expect(screen.queryAllByText("rekordbox is running: quit it first")).toEqual([]);
    expect(screen.queryByRole("log", { name: "Output" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("option", { name: /TOMDJ/ }));
    expect(screen.getByRole("log", { name: "Output" })).toHaveTextContent("Planning");
  });

  it("leaves the output where you scrolled it until a new line comes in", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const log = ["Planning", "rekordbox is running: quit it first"];
    const failed = usbJob({ state: "failed", target: "/Volumes/TOMDJ", format: "aiff", error: log[1], log });
    const looked: UsbStatus[] = [];
    server.use(
      http.get("/api/usb", () => {
        const status = usbStatus({ job: failed });
        looked.push(status);
        return HttpResponse.json(status);
      }),
    );
    await openUsb();
    const output = screen.getByRole("log", { name: "Output" });
    const scrolled: number[] = [];
    Object.defineProperty(output, "scrollTop", {
      configurable: true,
      get: () => 0,
      set: (value: number) => scrolled.push(value),
    });
    const before = looked.length;
    await vi.advanceTimersByTimeAsync(5000);
    await waitFor(() => expect(looked.length).toBeGreaterThan(before));
    expect(scrolled).toEqual([]);
    const later = usbJob({ ...failed, log: [...log, "Stopped"] });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: later }))));
    await vi.advanceTimersByTimeAsync(5000);
    await waitFor(() => expect(scrolled).toHaveLength(1));
  });

  it("drops a stick's problem once crate moves on to another stick", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const spare = stickVolume({ path: "/Volumes/SPARE", name: "SPARE" });
    server.use(
      http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [stickVolume(), spare] }))),
      http.post("/api/usb", () =>
        HttpResponse.json({ error: "that stick isn't plugged in" }, { status: 404 }),
      ),
    );
    const user = await openUsb();
    await user.click(screen.getByRole("button", { name: "Check first" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("That stick isn't plugged in");
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [spare] }))));
    await vi.advanceTimersByTimeAsync(5000);
    await screen.findByText("Write to SPARE");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("writes to the stick once you say so", async () => {
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await openUsb();
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: WRITING }))));
    await user.keyboard("w");
    const dialog = screen.getByRole("dialog", { name: "Write to TOMDJ" });
    expect(dialog).toHaveTextContent(
      "Write your library to TOMDJ? The old one, rekordbox's included, is backed up to your Mac. Other files stay.",
    );
    expect(started).toEqual([]);
    await user.click(within(dialog).getByRole("button", { name: "Write" }));
    await waitFor(() =>
      expect(started).toEqual([
        { target: "/Volumes/TOMDJ", format: "aiff", check: false, prune: 0, stick: "6E5F-1A2B" },
      ]),
    );
    expect(await screen.findByText("Copying and converting music · 12 of 4,264")).toBeInTheDocument();
    expect(screen.getByText("Shades of Jae.aiff")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "5Write" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "7Eject" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "8Stop" })).toBeEnabled();
    const written = usbJob({ state: "done", target: "/Volumes/TOMDJ", format: "aiff" });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: written }))));
    await waitFor(
      () =>
        expect(within(menu()).getByRole("status")).toHaveTextContent(
          "Written to TOMDJ. Eject before unplugging.",
        ),
      { timeout: 3000 },
    );
  });

  it("lists what a write left off the stick", async () => {
    const missing = "/music/Shades of Jae.flac is missing";
    const written = usbJob({
      state: "done",
      target: "/Volumes/TOMDJ",
      format: "aiff",
      warnings: [missing],
      left_off: 1,
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: written }))));
    await openUsb();
    expect(screen.getByText(`! ${missing}`)).toBeInTheDocument();
    expect(screen.getByText("1 track was left off TOMDJ.")).toBeInTheDocument();
  });

  it("keeps following a write when one look at the stick fails", async () => {
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: WRITING }))));
    const user = await renderApp();
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByText("Copying and converting music · 12 of 4,264");
    const written = usbJob({ state: "done", target: "/Volumes/TOMDJ", format: "aiff" });
    server.use(
      http.get("/api/usb", () => HttpResponse.error(), { once: true }),
      http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: written }))),
    );
    await waitFor(
      () =>
        expect(within(menu()).getByRole("status")).toHaveTextContent(
          "Written to TOMDJ. Eject before unplugging.",
        ),
      { timeout: 4000 },
    );
    expect(screen.getByRole("button", { name: "8Stop" })).toBeDisabled();
  });

  it.each([
    ["write", false, "Crate restarted before TOMDJ was written. Write it again before you play from it."],
    ["check", true, "Crate restarted before it finished checking TOMDJ."],
  ])("says when Crate restarted before a %s finished", async (_job, check, said) => {
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: { ...WRITING, check } }))));
    const user = await renderApp();
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByText("Copying and converting music · 12 of 4,264");
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus())));
    await waitFor(() => expect(within(menu()).getByRole("status")).toHaveTextContent(said), {
      timeout: 4000,
    });
    expect(screen.getByRole("button", { name: "8Stop" })).toBeDisabled();
  });

  it("closes the write dialog when its stick goes, rather than writing to another", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const spare = stickVolume({ path: "/Volumes/SPARE", name: "SPARE" });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [stickVolume(), spare] }))));
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await openUsb();
    await user.keyboard("{ArrowDown}w");
    expect(screen.getByRole("dialog", { name: "Write to SPARE" })).toBeInTheDocument();
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [stickVolume()] }))));
    await vi.advanceTimersByTimeAsync(5000);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(within(menu()).getByRole("status")).toHaveTextContent(
      "SPARE isn't plugged in any more. Nothing was written.",
    );
    await user.keyboard("{Enter}");
    expect(started).toEqual([]);
  });

  it("closes the write dialog when another stick with the same name takes its place", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await openUsb();
    await user.keyboard("w");
    expect(screen.getByRole("dialog", { name: "Write to TOMDJ" })).toBeInTheDocument();
    server.use(
      http.get("/api/usb", () =>
        HttpResponse.json(usbStatus({ volumes: [stickVolume({ id: "0B5E-0000" })] })),
      ),
    );
    await vi.advanceTimersByTimeAsync(5000);
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(within(menu()).getByRole("status")).toHaveTextContent(
      "TOMDJ isn't plugged in any more. Nothing was written.",
    );
    await user.keyboard("{Enter}");
    expect(started).toEqual([]);
  });

  it("gives the desk back when the stick goes while the write dialog is open", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = await openUsb();
    await user.keyboard("w");
    expect(screen.getByRole("dialog", { name: "Write to TOMDJ" })).toBeInTheDocument();
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [] }))));
    await vi.advanceTimersByTimeAsync(5000);
    await screen.findByText("No sticks plugged in.");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveProperty("inert", false);
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus())));
    await vi.advanceTimersByTimeAsync(5000);
    await screen.findByRole("option", { name: /TOMDJ/ });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("saves crate changes before writing them to a stick", async () => {
    const saved = capture<Saved>("post", "/api/save", (body) => ({ saved: body.vibes.length }));
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await renderApp();
    await user.keyboard("{Tab}{F8}");
    await user.click(
      within(screen.getByRole("dialog", { name: "Dissolve" })).getByRole("button", { name: "Dissolve" }),
    );
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByRole("listbox", { name: "Sticks" });
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Write to TOMDJ" });
    expect(dialog).toHaveTextContent("Save your changes first so TOMDJ gets them?");
    await user.click(within(dialog).getByRole("button", { name: "Save and write" }));
    await waitFor(() => expect(started).toHaveLength(1));
    expect(saved).toHaveLength(1);
  });

  it("keeps the go-ahead to take files off when it saves before writing", async () => {
    const refused = usbJob({
      state: "failed",
      target: "/Volumes/TOMDJ",
      format: "aiff",
      error: GUARD,
      dropping: 480,
    });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: refused }))));
    const saved = capture<Saved>("post", "/api/save", (body) => ({ saved: body.vibes.length }));
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await renderApp();
    await user.keyboard("{Tab}{F8}");
    await user.click(
      within(screen.getByRole("dialog", { name: "Dissolve" })).getByRole("button", { name: "Dissolve" }),
    );
    await user.keyboard("{Alt>}s{/Alt}");
    await screen.findByText(reads("Press F5 to write anyway and take them off TOMDJ."));
    await user.keyboard("{F5}");
    const dialog = screen.getByRole("dialog", { name: "Write to TOMDJ" });
    expect(dialog).toHaveTextContent("Crate saves your changes first. This write takes 480 files off TOMDJ,");
    await user.click(within(dialog).getByRole("button", { name: "Save, remove and write" }));
    await waitFor(() => expect(started).toHaveLength(1));
    expect(saved).toHaveLength(1);
    expect(started).toEqual([
      { target: "/Volumes/TOMDJ", format: "aiff", check: false, prune: 480, stick: "6E5F-1A2B" },
    ]);
  });

  it("stops the stick being written with F8, and leaves the library update alone", async () => {
    const stopped = capture<object>("post", "/api/usb/stop", () => usbJob({ ...WRITING, step: "Stopping" }));
    const updateStopped = capture<object>("post", "/api/pipeline/stop", () =>
      pipelineStatus({ state: "stopped" }),
    );
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: WRITING }))));
    const user = await renderApp();
    await user.keyboard("{Alt>}s{/Alt}");
    expect(await screen.findByText("Copying and converting music · 12 of 4,264")).toBeInTheDocument();
    await user.keyboard("{F8}");
    await waitFor(() => expect(stopped).toHaveLength(1));
    expect(updateStopped).toEqual([]);
  });

  it("ejects the stick", async () => {
    const ejected = capture<{ target: string }>("post", "/api/usb/eject", (body) => ({
      ejected: body.target,
    }));
    const user = await openUsb();
    await user.keyboard("e");
    await waitFor(() => expect(ejected).toEqual([{ target: "/Volumes/TOMDJ" }]));
    expect(within(menu()).getByRole("status")).toHaveTextContent("Ejected TOMDJ. Safe to unplug.");
  });

  it("lists the USB keys in Help", async () => {
    const user = await openUsb();
    await user.keyboard("?");
    const help = screen.getByRole("dialog", { name: "Help" });
    expect(help).toHaveTextContent("USB sticks");
    expect(help).toHaveTextContent("Write to the stick");
    expect(help).toHaveTextContent("Stop writing");
    expect(within(help).getByText("F6 K")).toBeInTheDocument();
  });

  it("moves through the sticks as the other lists do", async () => {
    const spare = stickVolume({ path: "/Volumes/NO NAME", name: "NO NAME" });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [stickVolume(), spare] }))));
    const user = await openUsb();
    const list = screen.getByRole("listbox", { name: "Sticks" });
    list.focus();
    await user.keyboard("{ArrowDown}");
    const chosen = within(list).getByRole("option", { selected: true });
    expect(chosen).toHaveTextContent("NO NAME");
    expect(list).toHaveAttribute("aria-activedescendant", chosen.id);
    await user.keyboard("{Enter}");
    expect(within(list).getByRole("option", { selected: true })).toBe(chosen);
    expect(
      within(list)
        .getAllByRole("option")
        .map((option) => option.tabIndex),
    ).toEqual([-1, -1]);
  });

  it("keeps the stick being written chosen until it's done", async () => {
    const spare = stickVolume({ path: "/Volumes/SPARE", name: "SPARE" });
    server.use(
      http.get("/api/usb", () =>
        HttpResponse.json(usbStatus({ volumes: [stickVolume(), spare], job: WRITING })),
      ),
    );
    const user = await openUsb();
    await screen.findByText("Copying and converting music · 12 of 4,264");
    await user.click(screen.getByRole("option", { name: /SPARE/ }));
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("option", { selected: true })).toHaveTextContent("TOMDJ");
    expect(screen.getByText("Write to TOMDJ")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /SPARE/ })).toHaveAttribute("aria-disabled", "true");
  });

  it("leaves the arrow keys to the Sound choice when it has focus", async () => {
    const spare = stickVolume({ path: "/Volumes/SPARE", name: "SPARE" });
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ volumes: [stickVolume(), spare] }))));
    const user = await openUsb();
    await user.click(screen.getByRole("radio", { name: "Lossless" }));
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("radio", { name: "Smaller" })).toBeChecked();
    expect(screen.getByText("Write to TOMDJ")).toBeInTheDocument();
  });

  it("leaves C to auto-advance on the USB tab", async () => {
    const started = capture<Started>("post", "/api/usb", (body) => usbJob({ state: "running", ...body }));
    const user = await openUsb();
    await user.keyboard("c");
    expect(within(menu()).getByRole("status")).toHaveTextContent("Auto-advance off");
    expect(started).toEqual([]);
  });

  const UNBUILT = usbStatus({
    playlists: false,
    estimates: { aiff: 0, mp3: 0 },
    volumes: [stickVolume({ needed: { aiff: 0, mp3: 0 } })],
  });

  it("points to Library before there are any crates to write", async () => {
    server.use(http.get("/api/usb", () => HttpResponse.json(UNBUILT)));
    await openUsb();
    expect(
      screen.getByText(reads("No crates yet. Press Alt+L and update the library first.")),
    ).toBeInTheDocument();
    expect(screen.queryByText(/no new music/i)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Write to stick" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Check first" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "5Write" })).toBeDisabled();
  });

  it("doesn't count what a write needs while the first crates are being made", async () => {
    server.use(
      http.get("/api/usb", () => HttpResponse.json(UNBUILT)),
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({ state: "running", steps: [pipelineStep("scan", { state: "running" })] }),
        ),
      ),
    );
    await openUsb();
    await screen.findByText("Your library is updating. Write once it's done.");
    expect(screen.queryByText(/no new music/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^No crates yet/)).not.toBeInTheDocument();
  });

  it("holds off writing while the library is being updated", async () => {
    server.use(
      http.get("/api/pipeline", () =>
        HttpResponse.json(
          pipelineStatus({ state: "running", steps: [pipelineStep("scan", { state: "running" })] }),
        ),
      ),
    );
    await openUsb();
    expect(await screen.findByText("Your library is updating. Write once it's done.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Write to stick" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Check first" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "5Write" })).toBeDisabled();
  });

  it("says when Crate won't use a stick because the library is being updated", async () => {
    server.use(
      http.post("/api/usb", () =>
        HttpResponse.json(
          { error: "your library is being updated: try again once that's done" },
          { status: 409 },
        ),
      ),
    );
    const user = await openUsb();
    await user.click(screen.getByRole("button", { name: "Check first" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Your library is being updated: try again once that's done",
    );
  });

  it("holds off updating the library while a stick is being written", async () => {
    const started = capture<{ steps: StepName[] }>("post", "/api/pipeline", (body) =>
      pipelineStatus({ state: "running", steps: body.steps.map((name) => pipelineStep(name)) }),
    );
    server.use(http.get("/api/usb", () => HttpResponse.json(usbStatus({ job: WRITING }))));
    const user = await openUsb();
    await screen.findByText("Copying and converting music · 12 of 4,264");
    await user.keyboard("{Alt>}l{/Alt}");
    expect(await screen.findByText("TOMDJ is being written. Update once it's done.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Update the library" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "5Update" })).toBeDisabled();
    await user.keyboard("u{F5}");
    expect(started).toEqual([]);
  });
});

group("dialogs", () => {
  function scrollArea(dialog: HTMLElement): HTMLElement {
    const area = dialog.querySelector(".body");
    if (!(area instanceof HTMLElement)) {
      throw new Error("The dialog has nowhere to scroll");
    }
    return area;
  }

  function tooTall(area: HTMLElement): HTMLElement {
    Object.defineProperties(area, {
      scrollHeight: { configurable: true, value: 800 },
      clientHeight: { configurable: true, value: 400 },
    });
    return area;
  }

  function named(element: Element | null): string {
    if (element instanceof HTMLInputElement) {
      return `${element.type} ${element.labels?.[0]?.textContent?.trim()}`;
    }
    if (element instanceof HTMLButtonElement || element instanceof HTMLAnchorElement) {
      return `${element.localName} ${element.textContent?.trim()}`;
    }
    return element?.localName ?? "nothing";
  }

  async function focusedAfter(user: User, presses: string[]): Promise<string[]> {
    const focused: string[] = [];
    for (const press of presses) {
      await user.keyboard(press);
      focused.push(named(document.activeElement));
    }
    return focused;
  }

  async function setupStops(user: User): Promise<HTMLElement[]> {
    await user.keyboard("{F2}");
    const dialog = within(screen.getByRole("dialog", { name: "Setup" }));
    return [
      ...dialog.getAllByRole("radio", { checked: true }),
      ...dialog.getAllByRole("checkbox"),
      dialog.getByRole("button", { name: "OK" }),
      dialog.getByRole("button", { name: "Cancel" }),
    ];
  }

  async function openRename(user: User): Promise<HTMLElement> {
    await user.keyboard("{Alt>}u{/Alt}{F4}");
    return screen.getByRole("dialog", { name: "Rename run" });
  }

  function savedRuns(): SavedRuns[] {
    return capture<SavedRuns>("post", "/api/runs", (body) => ({ saved: body.runs.length, runs: body.runs }));
  }

  it.each([
    ["{ArrowDown}", 16],
    ["{PageDown}", 384],
    ["{End}", 400],
    ["{End}{ArrowUp}", 384],
    ["{End}{Home}", 0],
  ])("scrolls Help that's taller than the window with %s", async (pressed, top) => {
    const user = await renderApp();
    await user.keyboard("{F1}");
    const area = tooTall(scrollArea(screen.getByRole("dialog", { name: "Help" })));
    await user.keyboard(pressed);
    expect(area.scrollTop).toBe(top);
  });

  it("keeps OK focused when Help opens", async () => {
    const user = await renderApp();
    await user.keyboard("{F1}");
    expect(
      within(screen.getByRole("dialog", { name: "Help" })).getByRole("button", { name: "OK" }),
    ).toHaveFocus();
  });

  it("keeps OK focused when the scroll arrow is clicked", async () => {
    const user = await renderApp();
    await user.keyboard("{F1}");
    const dialog = screen.getByRole("dialog", { name: "Help" });
    const scrollBy = vi.fn();
    Object.defineProperty(tooTall(scrollArea(dialog)), "scrollBy", { configurable: true, value: scrollBy });
    await user.click(within(dialog).getByText("▼"));
    expect(scrollBy).toHaveBeenCalledWith({ top: 48 });
    expect(within(dialog).getByRole("button", { name: "OK" })).toHaveFocus();
  });

  it.each(["{ArrowDown}", "{PageDown}"])(
    "leaves %s to the crate list when the dialog is taller than the window",
    async (pressed) => {
      const user = await renderApp();
      await user.keyboard("{F6}");
      const dialog = screen.getByRole("dialog", { name: "Move track to" });
      const area = tooTall(scrollArea(dialog));
      await user.keyboard(pressed);
      expect(within(dialog).getByRole("option", { selected: true })).not.toHaveTextContent("New crate");
      expect(area.scrollTop).toBe(0);
    },
  );

  it("leaves the arrow keys to the field being typed in", async () => {
    const user = await renderApp();
    const area = tooTall(scrollArea(await openRename(user)));
    await user.keyboard("{ArrowDown}");
    expect(area.scrollTop).toBe(0);
  });

  it.each<[string, string, (stops: HTMLElement[]) => HTMLElement[]]>([
    ["Tab", "{Tab}", (stops) => [...stops.slice(1), ...stops.slice(0, 1)]],
    ["Shift+Tab", "{Shift>}{Tab}{/Shift}", (stops) => stops.toReversed()],
  ])(
    "goes round Setup with %s, stopping once at each set of choices, and never leaves it",
    async (_, press, order) => {
      const user = await renderApp();
      const stops = await setupStops(user);
      expect(
        await focusedAfter(
          user,
          stops.map(() => press),
        ),
      ).toEqual(order(stops).map(named));
    },
  );

  it.each([
    ["Option+Tab", "{Alt>}{Tab}{/Alt}", ["button OK", "button Cancel", "text Name"]],
    ["Option+Shift+Tab", "{Alt>}{Shift>}{Tab}{/Shift}{/Alt}", ["button Cancel", "button OK", "text Name"]],
  ])("goes round a dialog with %s too", async (_, press, expected) => {
    const user = await renderApp();
    await openRename(user);
    expect(
      await focusedAfter(
        user,
        expected.map(() => press),
      ),
    ).toEqual(expected);
  });

  it("skips a dimmed button when Tab goes round a dialog", async () => {
    const user = await renderApp();
    const dialog = within(await openRename(user));
    await user.clear(dialog.getByRole("textbox"));
    expect(dialog.getByRole("button", { name: "OK" })).toBeDisabled();
    expect(await focusedAfter(user, ["{Tab}", "{Tab}"])).toEqual(["button Cancel", "text Name"]);
  });

  it("reaches Help's manual link with Tab", async () => {
    const user = await renderApp();
    await user.keyboard("{F1}");
    expect(await focusedAfter(user, ["{Tab}", "{Tab}"])).toEqual(["a cratemix.app/docs", "button OK"]);
  });

  it.each([
    ["Tab", "{Tab}", "textbox", "Name"],
    ["Shift+Tab", "{Shift>}{Tab}{/Shift}", "button", "Cancel"],
  ])(
    "brings focus back into a dialog when %s is pressed with focus behind it",
    async (_, press, role, name) => {
      const user = await renderApp();
      const dialog = within(await openRename(user));
      const key = screen.getByRole("button", { name: "1Help" });
      key.focus();
      expect(key).toHaveFocus();
      await user.keyboard(press);
      expect(dialog.getByRole(role, { name })).toHaveFocus();
    },
  );

  it.each([
    ["Tab", "{Tab}", "About 40"],
    ["Shift+Tab", "{Shift>}{Tab}{/Shift}", "30 seconds"],
  ])("carries on from where you clicked in a dialog when %s is pressed", async (_, press, name) => {
    savedSettings({ clip: 30, crates: 40 });
    const user = await renderApp();
    await user.keyboard("{F2}");
    const dialog = within(screen.getByRole("dialog", { name: "Setup" }));
    await user.click(dialog.getByText(/^Clips start about a third/));
    await user.keyboard(press);
    expect(dialog.getByRole("radio", { name })).toHaveFocus();
  });

  it.each([
    ["Tab", "{Tab}"],
    ["Shift+Tab", "{Shift>}{Tab}{/Shift}"],
  ])("asks the browser to show where %s puts focus in a dialog", async (_, press) => {
    const user = await renderApp();
    await user.keyboard("{F2}");
    const focus = vi.spyOn(HTMLElement.prototype, "focus");
    await user.keyboard(press);
    expect(focus).toHaveBeenLastCalledWith({ focusVisible: true });
  });

  it("selects a field's text when Tab comes back to it", async () => {
    const user = await renderApp();
    await user.keyboard("e");
    const name = within(screen.getByRole("dialog", { name: "Edit crate" })).getByLabelText("Name");
    await user.keyboard("{End}{Tab}{Shift>}{Tab}{/Shift}");
    expect(name).toHaveFocus();
    expect(name).toHaveProperty("selectionStart", 0);
    expect(name).toHaveProperty("selectionEnd", "Soulful, Jazzy".length);
  });

  it("presses the button in focus on Enter rather than confirming the dialog", async () => {
    const posted = savedRuns();
    const user = await renderApp();
    await openRename(user);
    await user.keyboard("Sunrise{Shift>}{Tab}{/Shift}{Enter}");
    expect(screen.queryByRole("dialog", { name: "Rename run" })).not.toBeInTheDocument();
    await openRename(user);
    await user.keyboard("Dawn{Enter}");
    await waitFor(() => expect(posted.map(({ runs }) => runs[0]?.name)).toEqual(["Dawn"]));
  });

  it("confirms the dialog rather than pressing a button behind it on Enter", async () => {
    const posted = savedRuns();
    const user = await renderApp();
    await openRename(user);
    await user.keyboard("Sunrise");
    const key = screen.getByRole("button", { name: "1Help" });
    key.focus();
    expect(key).toHaveFocus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(posted.map(({ runs }) => runs[0]?.name)).toEqual(["Sunrise"]));
    expect(screen.queryByRole("dialog", { name: "Help" })).not.toBeInTheDocument();
  });

  it.each<[Settings["clip"], string]>([
    [60, "1 minute"],
    ["full", "Full track"],
  ])("opens Setup with focus on the chosen clip length, %s", async (clip, label) => {
    savedSettings({ clip });
    const user = await renderApp();
    await user.keyboard("{F2}");
    expect(
      within(screen.getByRole("dialog", { name: "Setup" })).getByRole("radio", { name: label }),
    ).toHaveFocus();
  });

  it("opens Make a mix again with focus on the family chosen last time", async () => {
    const user = await openMixes();
    await user.keyboard("{F5}");
    await user.click(
      within(screen.getByRole("dialog", { name: "Make a mix" })).getByRole("radio", { name: "Techno" }),
    );
    await user.keyboard("{Escape}{F5}");
    expect(
      within(screen.getByRole("dialog", { name: "Make a mix" })).getByRole("radio", { name: "Techno" }),
    ).toHaveFocus();
  });
});

group("zoom", () => {
  type Invoke = (command: string, args?: { level: Zoom }) => Promise<unknown>;

  function macApp(zoomTo: (level: Zoom) => Promise<unknown> = roomFor(1.75)): Mock<Invoke> {
    const invoke = vi.fn<Invoke>((command, args) =>
      command === "zoom" && args ? zoomTo(args.level) : Promise.resolve(),
    );
    Object.assign(window, { __TAURI__: { core: { invoke } } });
    return invoke;
  }

  function roomFor(largest: Zoom): (level: Zoom) => Promise<Zoom> {
    return (level) => Promise.resolve(level > largest ? largest : level);
  }

  function zooms(invoke: Mock<Invoke>): unknown[] {
    return invoke.mock.calls.filter(([command]) => command === "zoom").map(([, args]) => args);
  }

  function posts(initial: Partial<Settings> = {}): Partial<Settings>[] {
    server.use(http.get("/api/settings", () => HttpResponse.json(settings(initial))));
    return capture<Partial<Settings>>("post", "/api/settings", (body) => settings({ ...initial, ...body }));
  }

  function badge(): HTMLElement | null {
    return within(screen.getByRole("navigation", { name: "Sections" })).queryByTitle(/^Zoom/);
  }

  function keyFor(meaning: string): string | null {
    return screen.getByText(meaning).previousElementSibling?.textContent ?? null;
  }

  it("zooms the Mac app in from the View menu, says so and remembers it", async () => {
    const invoke = macApp();
    const posted = posts();
    await renderApp();
    await act(() => window.crate?.zoom("in"));
    await waitFor(() => expect(posted).toEqual([{ zoom: 1.25 }]));
    expect(screen.getByRole("status")).toHaveTextContent("Zoom 125% · ⌘0 goes back to 100%");
    expect(badge()).toHaveTextContent("125%");
    expect(zooms(invoke)).toEqual([{ level: 1 }, { level: 1.25 }]);
  });

  it("zooms in with ⌘+, which the menu's ⌘= doesn't catch", async () => {
    const invoke = macApp();
    const posted = posts();
    await renderApp();
    expect(
      await fireEvent.keyDown(document.body, { key: "+", code: "Equal", metaKey: true, shiftKey: true }),
    ).toBe(false);
    await waitFor(() => expect(posted).toEqual([{ zoom: 1.25 }]));
    expect(zooms(invoke)).toEqual([{ level: 1 }, { level: 1.25 }]);
  });

  it("stays at 175% and saves nothing when the screen has no room for 200%", async () => {
    const invoke = macApp(roomFor(1.75));
    const posted = posts({ zoom: 1.75 });
    await renderApp();
    await waitFor(() => expect(badge()).toHaveTextContent("175%"));
    await act(() => window.crate?.zoom("in"));
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(/^This screen has room for up to 175%$/),
    );
    expect(badge()).toHaveTextContent("175%");
    await act(() => window.crate?.zoom("out"));
    await waitFor(() => expect(posted).toEqual([{ zoom: 1.5 }]));
    expect(zooms(invoke)).toEqual([{ level: 1.75 }, { level: 2 }, { level: 1.5 }]);
  });

  it("opens a saved 200% as far as the screen allows and keeps 200% for a bigger screen", async () => {
    const invoke = macApp(roomFor(1.75));
    const posted = posts({ zoom: 2 });
    const user = await renderApp();
    await waitFor(() => expect(badge()).toHaveTextContent("175%"));
    await user.keyboard("c");
    await waitFor(() => expect(posted).toEqual([{ auto: false }]));
    expect(zooms(invoke)).toEqual([{ level: 2 }]);
  });

  it("sets the Mac app back to 100% when a page opens without a saved zoom", async () => {
    const invoke = macApp();
    posts();
    await renderApp();
    await waitFor(() => expect(zooms(invoke)).toEqual([{ level: 1 }]));
    expect(badge()).not.toBeInTheDocument();
  });

  it("leaves the Mac app's zoom alone until the saved zoom arrives", async () => {
    const invoke = macApp();
    const asked = signal();
    const answer = signal();
    server.use(
      http.get("/api/settings", async () => {
        asked.fire();
        await answer.promise;
        return HttpResponse.json(settings({ zoom: 1.5 }));
      }),
    );
    await mountApp();
    await asked.promise;
    expect(zooms(invoke)).toEqual([]);
    answer.fire();
    await waitFor(() => expect(badge()).toHaveTextContent("150%"));
    expect(zooms(invoke)).toEqual([{ level: 1.5 }]);
  });

  it("goes back to 100% with Actual Size", async () => {
    const invoke = macApp();
    const posted = posts({ zoom: 1.5 });
    await renderApp();
    await waitFor(() => expect(badge()).toHaveTextContent("150%"));
    await act(() => window.crate?.zoom("reset"));
    await waitFor(() => expect(posted).toEqual([{ zoom: 1 }]));
    expect(screen.getByRole("status")).toHaveTextContent(/^Zoom 100%$/);
    expect(badge()).not.toBeInTheDocument();
    expect(zooms(invoke)).toEqual([{ level: 1.5 }, { level: 1 }]);
  });

  it("says when the Mac app couldn't zoom", async () => {
    macApp(() => Promise.reject("the window has gone"));
    const posted = posts({ zoom: 1.5 });
    const user = await renderApp();
    const status = await screen.findByRole("status");
    await waitFor(() => expect(status).toHaveTextContent("Couldn't zoom: the window has gone"));
    await user.keyboard("c");
    expect(screen.getByRole("status")).toHaveTextContent("Auto-advance off");
    await act(() => window.crate?.zoom("in"));
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Couldn't zoom: the window has gone"),
    );
    await waitFor(() => expect(posted).toEqual([{ auto: false }]));
    expect(badge()).not.toBeInTheDocument();
  });

  it.each<[string, Zoom, ZoomStep[], Zoom[], string]>([
    ["⌘= ⌘=", 1, ["in", "in"], [1, 1.25, 1.5], "Zoom 150% · ⌘0 goes back to 100%"],
    ["⌘= ⌘−", 1, ["in", "out"], [1, 1.25, 1], "Zoom 100%"],
    ["⌘= on a saved 150%", 1.5, ["in"], [1.5, 1.75], "Zoom 175% · ⌘0 goes back to 100%"],
  ])(
    "%s while the window is still zooming steps on from the level it reaches",
    async (_keys, saved, steps, levels, said) => {
      const answer = signal();
      const invoke = macApp(async (level) => {
        await answer.promise;
        return level;
      });
      const posted = posts({ zoom: saved });
      await renderApp();
      await waitFor(() => expect(zooms(invoke)).toEqual([{ level: saved }]));
      await act(() => steps.forEach((step) => window.crate?.zoom(step)));
      answer.fire();
      await waitFor(() => expect(posted).toEqual(levels.slice(1).map((zoom) => ({ zoom }))));
      expect(zooms(invoke)).toEqual(levels.map((level) => ({ level })));
      expect(screen.getByRole("status")).toHaveTextContent(said);
    },
  );

  it.each([
    ["⌘−", { key: "-", code: "Minus" }],
    ["⌘=", { key: "=", code: "Equal" }],
    ["⌘0", { key: "0", code: "Digit0" }],
  ])("leaves %s to the Mac app's menu rather than the volume", async (_name, key) => {
    const invoke = macApp();
    await renderApp();
    expect(await fireEvent.keyDown(document.body, { ...key, metaKey: true })).toBe(true);
    expect(within(deck()).getByRole("slider", { name: "Volume" })).toHaveAttribute("aria-valuetext", "100%");
    expect(zooms(invoke)).toEqual([{ level: 1 }]);
  });

  it("lists the Mac app's zoom keys in Help", async () => {
    macApp();
    const user = await renderApp();
    await user.keyboard("{F1}");
    expect(keyFor("Zoom in or out, from 100% to 200%")).toBe("⌘=  ⌘−");
    expect(keyFor("Back to 100%")).toBe("⌘0");
  });

  it("leaves zooming to the browser outside the Mac app", async () => {
    posts({ zoom: 1.5 });
    const user = await renderApp();
    expect(
      await fireEvent.keyDown(document.body, { key: "+", code: "Equal", metaKey: true, shiftKey: true }),
    ).toBe(true);
    expect(badge()).not.toBeInTheDocument();
    await user.keyboard("{F1}");
    expect(keyFor("Zoom in or out with your browser")).toBe("⌘+  ⌘−");
  });
});

group("phone remote", () => {
  const SWITCH = "Control Crate from a phone on the same Wi-Fi";
  const URL = "http://mac.local:7275/remote";
  const OFF: RemoteSetup = { enabled: false, urls: [], code: null, phones: 0 };
  const ON: RemoteSetup = { enabled: true, urls: [URL], code: "123456", phones: 0 };

  function remoteStarts(setup: RemoteSetup): { on: boolean }[] {
    server.use(
      http.get("/api/remote", () => HttpResponse.json(setup)),
      http.get("/api/remote/commands", () => delay("infinite")),
      http.post("/api/remote/state", () => HttpResponse.json({ sent: true })),
    );
    return capture<{ on: boolean }>("post", "/api/remote", ({ on }) => (on ? ON : OFF));
  }

  function phoneButton(): HTMLElement | null {
    return screen.queryByRole("button", { name: /^Phone: / });
  }

  async function switchedOn(user: User): Promise<boolean> {
    await user.keyboard("{F2}");
    const checked = (screen.getByRole("checkbox", { name: SWITCH }) as HTMLInputElement).checked;
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    return checked;
  }

  async function flip(user: User): Promise<void> {
    await user.keyboard("{F2}");
    await user.click(screen.getByRole("checkbox", { name: SWITCH }));
    await user.click(screen.getByRole("button", { name: "OK" }));
  }

  it("turns on in Setup and shows the QR code to pair a phone", async () => {
    const posted = remoteStarts(OFF);
    const user = await renderApp();
    expect(await switchedOn(user)).toBe(false);
    expect(phoneButton()).not.toBeInTheDocument();
    await flip(user);
    const dialog = await screen.findByRole("dialog", { name: "Phone remote" });
    expect(posted).toEqual([{ on: true }]);
    expect(within(dialog).getByRole("img", { name: "QR code for the phone remote" })).toBeInTheDocument();
    expect(dialog).toHaveTextContent(`Or open ${URL} and enter 123456.`);
    expect(phoneButton()).toHaveTextContent("Phone: mac.local:7275/remote · code 123456 · QR");
  });

  it("turns off in Setup and hides the phone button", async () => {
    const posted = remoteStarts(ON);
    const user = await renderApp();
    await waitFor(() => expect(phoneButton()).toBeInTheDocument());
    expect(await switchedOn(user)).toBe(true);
    await flip(user);
    await waitFor(() => expect(phoneButton()).not.toBeInTheDocument());
    expect(posted).toEqual([{ on: false }]);
    expect(screen.queryByRole("dialog", { name: "Phone remote" })).not.toBeInTheDocument();
    expect(await switchedOn(user)).toBe(false);
  });

  it("leaves the remote alone when Setup is saved without touching it", async () => {
    const posted = remoteStarts(OFF);
    const user = await renderApp();
    await user.keyboard("{F2}");
    await user.click(screen.getByRole("button", { name: "OK" }));
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(posted).toEqual([]);
  });

  it("says why it can't turn on", async () => {
    remoteStarts(OFF);
    const busy = "another app is using port 7275. Quit it, or set CRATE_REMOTE_PORT to another port";
    server.use(http.post("/api/remote", () => HttpResponse.json({ error: busy }, { status: 409 })));
    const user = await renderApp();
    await flip(user);
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(`Couldn't turn the phone remote on: ${busy}`),
    );
    expect(screen.queryByRole("dialog", { name: "Phone remote" })).not.toBeInTheDocument();
    expect(await switchedOn(user)).toBe(false);
  });

  it("forgets the paired phones and says how many there are", async () => {
    remoteStarts({ ...ON, phones: 2 });
    const forgot = capture<object>("post", "/api/remote/forget", () => ({ ...ON, code: "654321" }));
    const user = await renderApp();
    await user.click(await screen.findByRole("button", { name: /^Phone: / }));
    const dialog = screen.getByRole("dialog", { name: "Phone remote" });
    expect(dialog).toHaveTextContent("2 phones paired.");
    await user.click(within(dialog).getByRole("button", { name: "Forget phones" }));
    await waitFor(() => expect(dialog).toHaveTextContent("No phones paired."));
    expect(forgot).toEqual([{}]);
    expect(dialog).toHaveTextContent(`Or open ${URL} and enter 654321.`);
    expect(within(dialog).getByRole("button", { name: "Forget phones" })).toBeDisabled();
  });

  it("names the artist playing while a search on Tracks hides it", async () => {
    remoteStarts(ON);
    const reported = capture<RemoteState>("post", "/api/remote/state", () => ({ sent: true }));
    const user = await renderApp();
    await user.keyboard("{Alt>}a{/Alt}");
    await user.click(
      within(screen.getByRole("listbox", { name: "Artists" })).getByRole("option", { name: /^Moodymann/ }),
    );
    await user.keyboard("{Tab}{Enter}/rain{Escape} ");
    await waitFor(() => expect(reported.at(-1)?.paused).toBe(true));
    expect(reported.at(-1)?.playing).toMatchObject({ list: "Moodymann", title: "Shades of Jae" });
  });
});

group("descriptions", () => {
  const ROOM = { pane: 67, empty: 65, next: 87, deck: 51, times: 72 };
  const PAST_AN_HOUR = { deck: 45, times: 66 };
  const PLAYING: Extract<DeckState, { kind: "track" }> = {
    kind: "track",
    path: "/music/b.mp3",
    queue: ["/music/a.mp3", "/music/b.mp3", "/music/c.mp3"],
    clip: 15,
    at: 4,
  };

  function columns(line: Element): number {
    const marked = line.cloneNode(true) as Element;
    marked.querySelectorAll("kbd").forEach((cap) => cap.replaceWith(`[${cap.textContent}]`));
    marked.querySelectorAll(".sep").forEach((sep) => sep.replaceWith(` ${sep.textContent} `));
    return keyWidth(marked.textContent ?? "");
  }

  async function overflowing(region: string | RegExp, selector: string, room: number): Promise<string[]> {
    const lines = await waitFor(() => {
      const found = screen
        .getAllByRole("region", { name: region })
        .flatMap((pane) => [...pane.querySelectorAll(selector)]);
      expect(found).not.toHaveLength(0);
      return found;
    });
    return lines
      .filter((line) => columns(line) > room)
      .map((line) => `${columns(line)}ch: ${line.textContent}`);
  }

  it.each([
    ["Tracks", "{Alt>}a{/Alt}", "Tracks", ".hint", ROOM.pane],
    ["Tempo", "{Alt>}t{/Alt}", "Tempo", ".hint", ROOM.pane],
    ["Roles", "{Alt>}r{/Alt}", "Role", ".hint", ROOM.pane],
    ["Runs", "{Alt>}u{/Alt}", "Run", ".hint", ROOM.pane],
    ["What goes next", "{F3}", "What goes next", ".hint", ROOM.next],
    ["Library", "{Alt>}l{/Alt}", "Update", ".intro", ROOM.pane],
    ["USB", "{Alt>}s{/Alt}", /^Write/, ".intro", ROOM.pane],
  ])(
    "fits the %s description on one line in the smallest window",
    async (_where, keys, region, line, room) => {
      const user = await renderApp();
      await user.keyboard(keys);
      expect(await overflowing(region, line, room)).toEqual([]);
    },
  );

  it("fits the Make a mix description on one line in the smallest window", async () => {
    const user = await renderApp();
    await user.keyboard("{Alt>}m{/Alt}");
    await user.click(await within(mixList()).findByRole("option", { name: /Make a mix/ }));
    expect(await overflowing("Make a mix", ".intro > p", ROOM.pane)).toEqual([]);
  });

  it.each([
    ["Crates", "{Alt>}c{/Alt}", "Crate"],
    ["Library", "{Alt>}l{/Alt}", "Update"],
    ["USB", "{Alt>}s{/Alt}", /^Write/],
  ])("fits the player's empty line on the %s tab in the smallest window", async (_tab, keys, pane) => {
    const user = await renderApp();
    await user.keyboard(keys);
    await screen.findAllByRole("region", { name: pane });
    expect(await overflowing("Deck", ".what", ROOM.deck)).toEqual([]);
  });

  it.each([
    ["a clip", PLAYING, 15, ROOM],
    ["a track past the hour", { ...PLAYING, clip: "full" as const, at: 3725 }, 4380, PAST_AN_HOUR],
  ])("fits the player's time row for %s in the smallest window", async (_playing, state, length, room) => {
    server.use(
      http.get("/api/deck", () => HttpResponse.json(state)),
      http.get("/api/settings", () => HttpResponse.json(settings({ auto: false, shuffle: false }))),
    );
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const user = await renderApp();
    await within(deck()).findByText(/Falling Up/);
    await user.keyboard(" ");
    const audio = play.mock.contexts[0] as HTMLAudioElement;
    Object.defineProperty(audio, "duration", { configurable: true, value: length });
    audio.dispatchEvent(new Event("durationchange"));
    expect(await overflowing("Deck", ".now > :not(.progress)", room.deck)).toEqual([]);
    expect(await overflowing("Deck", ".times", room.times)).toEqual([]);
  });

  it.each([
    ["Crates", "c", "Crate"],
    ["Tracks", "a", "Tracks"],
    ["Tempo", "t", "Tempo"],
    ["Roles", "r", "Role"],
    ["Runs", "u", "Run"],
  ])("fits the empty %s tab's text on one line in the smallest window", async (_tab, key, region) => {
    server.use(
      http.get("/api/library", () =>
        HttpResponse.json({ ...library(), vibes: [], mixes: [], roles: [], runs: [], tracks: {} }),
      ),
    );
    const user = await mountApp();
    await screen.findByRole("listbox", { name: "Crates" });
    await user.keyboard(`{Alt>}${key}{/Alt}`);
    expect(await overflowing(region, ".empty p", ROOM.empty)).toEqual([]);
  });
});
