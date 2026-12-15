import { screen, waitFor, within } from "@testing-library/svelte";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterEach, describe as group, expect, it, vi } from "vitest";
import type { Playlist, Run } from "./lib/types";
import { server } from "./test/server";

type Saved = { vibes: Playlist[] };
type SavedRuns = { runs: Run[]; deleted: string[] };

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

const cleanups: (() => void)[] = [];

async function mountApp() {
  vi.resetModules();
  const [{ render, cleanup }, { default: App }] = await Promise.all([
    import("@testing-library/svelte"),
    import("./App.svelte"),
  ]);
  cleanups.push(cleanup);
  const user = userEvent.setup();
  render(App);
  return user;
}

async function renderApp() {
  const user = await mountApp();
  await screen.findByRole("option", { name: "Moodymann — Shades of Jae" });
  return user;
}

function list(): HTMLElement {
  return screen.getByRole("listbox", { name: "Crates" });
}

function tracks(): string[] {
  return within(screen.getByRole("listbox", { name: "Tracks" }))
    .getAllByRole("option")
    .map((row) => row.getAttribute("aria-label") ?? "");
}

function highlighted(): string | null {
  return (
    within(screen.getByRole("listbox", { name: "Tracks" }))
      .getAllByRole("option")
      .find((row) => row.getAttribute("aria-selected") === "true")
      ?.getAttribute("aria-label") ?? null
  );
}

afterEach(() => {
  cleanups.splice(0).forEach((cleanup) => cleanup());
  vi.restoreAllMocks();
  Reflect.deleteProperty(window, "__TAURI__");
});

group("crates", () => {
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
});

group("what goes next", () => {
  it("follows a suggestion and saves the trail as a run", async () => {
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
    await waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]?.runs.at(-1)).toMatchObject({
      name: "Run from Shades of Jae",
      tracks: ["/music/a.mp3", "/music/c.mp3"],
    });
    expect(screen.getByRole("button", { name: "Runs" })).toHaveAttribute("aria-current", "page");
  });
});

group("runs", () => {
  it("renames a run and saves it straight away", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{F4}");
    const name = within(screen.getByRole("dialog", { name: "Rename run" })).getByLabelText("Name");
    await user.clear(name);
    await user.type(name, "Sunrise{Enter}");
    await waitFor(() =>
      expect(posted[0]?.runs).toEqual([expect.objectContaining({ id: "run-1", name: "Sunrise" })]),
    );
  });

  it("takes a track out of a run and deletes runs that end up empty", async () => {
    const posted = capture<SavedRuns>("post", "/api/runs", (body) => ({
      saved: body.runs.length,
      runs: body.runs,
    }));
    const user = await renderApp();
    await user.keyboard("{Alt>}u{/Alt}{Delete}");
    await waitFor(() => expect(posted[0]?.runs[0]?.tracks).toEqual(["/music/c.mp3"]));
    await user.keyboard("{Delete}");
    await waitFor(() => expect(posted[1]).toEqual({ runs: [], deleted: ["run-1"] }));
    expect(screen.getByText(/No runs yet/)).toBeInTheDocument();
  });
});

group("setup", () => {
  it("saves the clip length and the local options", async () => {
    const posted = capture<{ clip: string }>("post", "/api/settings", (body) => body);
    const user = await renderApp();
    await user.keyboard("{F2}");
    const dialog = screen.getByRole("dialog", { name: "Setup" });
    await user.click(within(dialog).getByRole("radio", { name: /Full track/ }));
    await user.click(within(dialog).getByRole("checkbox", { name: /CRT scanlines/ }));
    await user.click(within(dialog).getByRole("button", { name: "OK" }));
    await waitFor(() => expect(posted).toEqual([{ clip: "full" }]));
    expect(document.body).toHaveClass("crt");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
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

group("trouble", () => {
  it("says when crate isn't answering and tries again", async () => {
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

  it("does not offer quitting in a browser tab", async () => {
    await renderApp();
    expect(screen.getByRole("button", { name: /Quit/ })).toBeDisabled();
  });
});
