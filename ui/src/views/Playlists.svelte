<script lang="ts">
  import { playListed, reorder, run } from "../lib/actions";
  import { keys, PRIORITY, type KeyMap } from "../lib/keys";
  import { flipped, following } from "../lib/order";
  import { store, type ListTab, type Pane } from "../lib/store.svelte";
  import ListPane from "./ListPane.svelte";
  import NextPanel from "./NextPanel.svelte";
  import TrackPane from "./TrackPane.svelte";

  type Props = { tab: ListTab };

  const ROW = 16;
  const PANES: Record<Pane, string> = { lists: ".list-scroll", tracks: ".tracks-grid" };
  const { tab }: Props = $props();

  function pageSize(): number {
    const grid = document.querySelector<HTMLElement>(".tracks-grid");
    return Math.max(1, Math.floor((grid?.clientHeight ?? ROW * 10) / ROW) - 1);
  }

  function markAndMove(offset: number): void {
    const path = store.cursorPath;
    if (path && store.markable) {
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
    if (path && store.markable) {
      store.toggleMark(path);
      store.moveCursor(store.cursor + 1);
    }
  }

  function markAll(): void {
    if (store.markable) {
      store.markAll();
    }
  }

  function flipOrder(): void {
    const order = store.order;
    if (order) {
      reorder(flipped(order));
    }
  }

  function shift(offset: -1 | 1): void {
    const id = store.playlist?.id;
    if (tab === "runs" && id && store.targets.length) {
      void store.moveInRun(id, store.targets, offset);
    }
  }

  function orderKeys(): KeyMap {
    return store.orderTab && store.playlist ? { o: () => reorder(following(store.order)), O: flipOrder } : {};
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
        if (path && path in store.tracks) {
          playListed(path);
        }
      },
      ArrowRight: () => run("next"),
      ArrowLeft: () => (store.pane = "lists"),
      x: toggleMark,
      Insert: toggleMark,
      "Shift+ArrowDown": () => markAndMove(1),
      "Shift+ArrowUp": () => markAndMove(-1),
      "Meta+a": markAll,
      "Ctrl+a": markAll,
      Escape: () => store.marked.clear(),
      Delete: () => run("remove"),
      Backspace: () => run("remove"),
      u: () => run("add"),
      "Alt+ArrowUp": () => shift(-1),
      "Alt+ArrowDown": () => shift(1),
    };
  }

  function focusPane(pane: Pane): void {
    document.querySelector<HTMLElement>(PANES[pane])?.focus();
    store.pane = pane;
  }

  function switchPane(): void {
    focusPane(store.pane === "lists" ? "tracks" : "lists");
  }

  function listKeys(): KeyMap {
    return {
      ArrowDown: () => store.step(1),
      ArrowUp: () => store.step(-1),
      PageDown: () => store.step(10),
      PageUp: () => store.step(-10),
      Home: () => store.step(-Infinity),
      End: () => store.step(Infinity),
      Enter: () => focusPane("tracks"),
      ArrowRight: () => (store.pane = "tracks"),
      Escape: () => {
        if (document.activeElement instanceof HTMLInputElement) {
          focusPane("lists");
          return;
        }
        store.setQuery("");
      },
    };
  }

  function buttonKeys(): KeyMap {
    const byTab: Partial<Record<ListTab, KeyMap>> = {
      crates: { e: () => run("edit"), m: () => run("merge"), d: () => run("dissolve") },
      runs: {
        r: () => run("rename"),
        k: () => run("mix"),
        d: () => run("delete"),
        "Meta+z": () => run("undo"),
        "Ctrl+z": () => run("undo"),
      },
    };
    return {
      a: () => run("audition"),
      f: () => run("reveal"),
      g: () => run("crate"),
      w: () => run("next"),
      ...byTab[tab],
    };
  }

  $effect(() => {
    const selector = PANES[store.pane];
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
      Tab: switchPane,
      "Shift+Tab": switchPane,
      "/": () => {
        store.pane = "lists";
        const box = document.querySelector<HTMLInputElement>("#filter");
        box?.focus();
        box?.setSelectionRange(box.value.length, box.value.length);
      },
      ...buttonKeys(),
      ...orderKeys(),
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

  .playlists > :global(.win:first-child) {
    grid-area: 1 / 1;
  }
</style>
