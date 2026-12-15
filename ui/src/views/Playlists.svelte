<script lang="ts">
  import { run } from "../lib/actions";
  import { keys, PRIORITY, type KeyMap } from "../lib/keys";
  import { player } from "../lib/session.svelte";
  import { store, type ListTab } from "../lib/store.svelte";
  import ListPane from "./ListPane.svelte";
  import NextPanel from "./NextPanel.svelte";
  import TrackPane from "./TrackPane.svelte";

  type Props = { tab: ListTab };

  const ROW = 16;
  const { tab }: Props = $props();

  function pageSize(): number {
    const grid = document.querySelector<HTMLElement>(".tracks-grid");
    return Math.max(1, Math.floor((grid?.clientHeight ?? ROW * 10) / ROW) - 1);
  }

  function markAndMove(offset: number): void {
    const path = store.cursorPath;
    if (path && store.tab !== "tempo" && store.tab !== "roles") {
      store.marked.add(path);
      store.moveCursor(store.cursor + offset);
      const next = store.cursorPath;
      if (next) {
        store.marked.add(next);
      }
    }
  }

  function toggleMark(): void {
    const path = store.cursorPath;
    if (path && store.tab === "crates") {
      store.toggleMark(path);
      store.moveCursor(store.cursor + 1);
    }
  }

  function trackKeys(): KeyMap {
    return {
      ArrowDown: () => store.moveCursor(store.cursor + 1),
      ArrowUp: () => store.moveCursor(store.cursor - 1),
      PageDown: () => store.moveCursor(store.cursor + pageSize()),
      PageUp: () => store.moveCursor(store.cursor - pageSize()),
      Home: () => store.moveCursor(0),
      End: () => store.moveCursor(store.paths.length - 1),
      Enter: () => {
        const path = store.cursorPath;
        if (path) {
          player.playTrack(path, store.paths);
        }
      },
      ArrowRight: () => run("next"),
      ArrowLeft: () => (store.pane = "lists"),
      x: toggleMark,
      Insert: toggleMark,
      "Shift+ArrowDown": () => markAndMove(1),
      "Shift+ArrowUp": () => markAndMove(-1),
      "Meta+a": () => store.tab === "crates" && store.markAll(),
      "Ctrl+a": () => store.tab === "crates" && store.markAll(),
      Escape: () => store.marked.clear(),
      Delete: () => run("remove"),
      Backspace: () => run("remove"),
    };
  }

  function listKeys(): KeyMap {
    return {
      ArrowDown: () => store.step(1),
      ArrowUp: () => store.step(-1),
      PageDown: () => store.step(10),
      PageUp: () => store.step(-10),
      Home: () => store.step(-Infinity),
      End: () => store.step(Infinity),
      Enter: () => (store.pane = "tracks"),
      ArrowRight: () => (store.pane = "tracks"),
      Escape: () => {
        if (document.activeElement instanceof HTMLInputElement) {
          document.querySelector<HTMLElement>(".list-scroll")?.focus();
          store.pane = "lists";
          return;
        }
        store.filter = "";
      },
    };
  }

  function buttonKeys(): KeyMap {
    const byTab: Partial<Record<ListTab, KeyMap>> = {
      crates: { e: () => run("edit"), m: () => run("merge"), d: () => run("dissolve") },
      runs: { r: () => run("rename"), k: () => run("mix"), d: () => run("delete") },
    };
    return { a: () => run("audition"), f: () => run("reveal"), ...byTab[tab] };
  }

  $effect(() => {
    const selector = store.pane === "lists" ? ".list-scroll" : ".tracks-grid";
    const settled = store.next === null && store.dialog === null && store.playlist !== null;
    const typing = document.activeElement?.id === "filter";
    if (settled && !typing) {
      document.querySelector<HTMLElement>(selector)?.focus({ preventScroll: true });
    }
  });

  function viewKeys(): KeyMap {
    if (store.next) {
      return {};
    }
    return {
      Tab: () => (store.pane = store.pane === "lists" ? "tracks" : "lists"),
      "Shift+Tab": () => (store.pane = store.pane === "lists" ? "tracks" : "lists"),
      "/": () => {
        store.pane = "lists";
        document.getElementById("filter")?.focus();
      },
      ...buttonKeys(),
      ...(store.pane === "lists" ? listKeys() : trackKeys()),
    };
  }

  $effect(() => keys.push(viewKeys, PRIORITY.view));
</script>

<div class="playlists">
  <ListPane {tab} />
  <TrackPane {tab} onaction={run} />
  {#if store.next}
    <NextPanel next={store.next} />
  {/if}
</div>

<style>
  .playlists {
    display: grid;
    grid-template-columns: 46ch minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr);
    gap: 0 16px;
    padding: 12px 6px 0;
    min-height: 0;
    height: 100%;
  }
</style>
