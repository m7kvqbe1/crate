<script lang="ts">
  import { untrack } from "svelte";
  import { run } from "../lib/actions";
  import { keys, PRIORITY, type KeyMap } from "../lib/keys";
  import { mixes, NEW_MIX } from "../lib/mixes.svelte";
  import { player } from "../lib/session.svelte";
  import { store, type Pane } from "../lib/store.svelte";
  import MixList from "./MixList.svelte";
  import MixPane from "./MixPane.svelte";

  const ROW = 16;
  const PANES: Record<Pane, string> = { lists: ".list-scroll", tracks: ".tracks-grid" };
  const visible = $derived(mixes.visible);
  const ids = $derived([NEW_MIX, ...visible.map((mix) => mix.id)]);

  function make(): void {
    store.dialog = { kind: "make-mix" };
  }

  function stepMix(offset: number): void {
    const index = ids.indexOf(mixes.current);
    const target = ids[Math.max(0, Math.min(ids.length - 1, index + offset))];
    if (target) {
      void mixes.open(target);
    }
  }

  function moveCursor(index: number): void {
    const count = mixes.document?.tracks.length ?? 0;
    mixes.cursor = Math.max(0, Math.min(count - 1, index));
  }

  function pageSize(): number {
    const grid = document.querySelector<HTMLElement>(".tracks-grid");
    return Math.max(1, Math.floor((grid?.clientHeight ?? ROW * 10) / ROW / 2));
  }

  function download(file: string): void {
    document.querySelector<HTMLAnchorElement>(`.track-window a[href$="/${file}"]`)?.click();
  }

  function playCursor(): void {
    const mix = mixes.document;
    const track = mix?.tracks[mixes.cursor];
    if (mix && track) {
      player.playMix(mix, track.start);
    }
  }

  function focusPane(pane: Pane): void {
    document.querySelector<HTMLElement>(PANES[pane])?.focus();
    store.pane = pane;
  }

  function listKeys(): KeyMap {
    return {
      ArrowDown: () => stepMix(1),
      ArrowUp: () => stepMix(-1),
      PageDown: () => stepMix(10),
      PageUp: () => stepMix(-10),
      Home: () => stepMix(-Infinity),
      End: () => stepMix(Infinity),
      Enter: () => (mixes.current === NEW_MIX ? make() : focusPane("tracks")),
      ArrowRight: () => {
        if (mixes.document) {
          store.pane = "tracks";
        }
      },
      Escape: () => {
        document.querySelector<HTMLElement>(".list-scroll")?.focus();
        store.filter = "";
      },
    };
  }

  function trackKeys(): KeyMap {
    return {
      ArrowDown: () => moveCursor(mixes.cursor + 1),
      ArrowUp: () => moveCursor(mixes.cursor - 1),
      PageDown: () => moveCursor(mixes.cursor + pageSize()),
      PageUp: () => moveCursor(mixes.cursor - pageSize()),
      Home: () => moveCursor(0),
      End: () => moveCursor(Infinity),
      Enter: playCursor,
      ArrowLeft: () => (store.pane = "lists"),
    };
  }

  $effect(() => {
    untrack(() => {
      if (!mixes.document) {
        store.pane = "lists";
      }
    });
    void mixes.boot();
  });

  $effect(() => {
    const selector = PANES[store.pane];
    const settled = store.dialog === null && (mixes.document !== null || store.pane === "lists");
    if (settled && document.activeElement?.id !== "filter") {
      document.querySelector<HTMLElement>(selector)?.focus({ preventScroll: true });
    }
  });

  $effect(() =>
    keys.push(
      () => ({
        Tab: () => (store.pane = store.pane === "lists" ? "tracks" : "lists"),
        "Shift+Tab": () => (store.pane = store.pane === "lists" ? "tracks" : "lists"),
        "/": () => {
          store.pane = "lists";
          document.getElementById("filter")?.focus();
        },
        m: make,
        f: () => run("reveal"),
        w: () => (mixes.why = !mixes.why),
        d: () => run("delete"),
        r: () => run("save-run"),
        "3": () => download("mix.mp3"),
        s: () => download("mix.cue"),
        t: () => download("tracklist.txt"),
        ...(store.pane === "lists" ? listKeys() : trackKeys()),
      }),
      PRIORITY.view,
    ),
  );
</script>

<div class="mixes">
  <MixList {visible} />
  <MixPane onmake={make} />
</div>

<style>
  .mixes {
    display: grid;
    grid-template-columns: 46ch minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr);
    gap: 0 16px;
    padding: 12px 6px 0;
    min-height: 0;
    height: 100%;
  }
</style>
