<script lang="ts">
  import KeyText from "../components/KeyText.svelte";
  import { tick, untrack } from "svelte";
  import Button from "../components/Button.svelte";
  import Meter from "../components/Meter.svelte";
  import ScrollBar from "../components/ScrollBar.svelte";
  import Window from "../components/Window.svelte";
  import {
    bpmRange,
    crateName,
    describe,
    folderLabel,
    litCells,
    ordinal,
    STYLE_LABELS,
    STYLE_SOURCES,
    styleTags,
    trackHover,
    trackLabel,
  } from "../lib/format";
  import { mixes } from "../lib/mixes.svelte";
  import { player } from "../lib/session.svelte";
  import { HINTS, store, type ListTab } from "../lib/store.svelte";
  import { UNSORTED } from "../lib/crates";
  import { arrow, clicked, COLUMNS, describeOrder, HEADINGS, type Column } from "../lib/order";
  import { playListed, reorder, takeOut, type Command } from "../lib/actions";
  import { centred, ROW, rowsInView, scrolledTo } from "../lib/rows";
  import type { Playlist } from "../lib/types";

  type Props = { tab: ListTab; onaction: (command: Command) => void };

  const { tab, onaction }: Props = $props();
  const scroller = $state<{ value: HTMLElement | null }>({ value: null });
  const view = $state({ top: 0, height: 0 });
  const playlist = $derived(store.playlist);
  const openId = $derived(store.playlist?.id ?? null);
  const paths = $derived(store.paths);
  const height = $derived(view.height || window.innerHeight);
  const { from, to } = $derived(rowsInView(paths.length, view.top, height));
  const drawn = $derived(paths.slice(from, to));
  const cursorDrawn = $derived(store.cursor >= from && store.cursor < to);
  const focused = $derived(store.pane === "tracks");
  const described = $derived(playlist ? describe(playlist.description, paths.length) : null);
  const range = $derived(bpmRange(paths, store.tracks));
  const cursorTrack = $derived(store.cursorPath ? store.tracks[store.cursorPath] : undefined);
  const cursorCrate = $derived(
    tab !== "crates" && store.cursorPath ? store.crateOf(store.cursorPath) : undefined,
  );
  const isRun = $derived(tab === "runs");
  const isTracks = $derived(tab === "tracks");
  const digits = $derived(Math.max(3, String(paths.length).length));
  const titles: Record<ListTab, string> = {
    crates: "Crate",
    tracks: "Tracks",
    tempo: "Tempo",
    roles: "Role",
    runs: "Run",
  };
  const EMPTY: Record<ListTab, string[]> = {
    crates: ["No crates yet. Press [Alt+L] and update the library."],
    tracks: ["No tracks yet. Press [Alt+L] and update the library."],
    tempo: ["No tempo playlists yet. Press [Alt+L] and update the library."],
    roles: ["No role playlists yet. Press [Alt+L] and update the library."],
    runs: [
      "No runs yet. A run is tracks in the order you'll play them.",
      "Press [F3] on a track in Crates, or mark tracks and press [U].",
    ],
  };
  const heading = $derived(playlist && tab === "crates" ? crateName(playlist) : (playlist?.name ?? ""));
  const parent = $derived(playlist?.folder ? `${folderLabel(playlist.folder)} › ` : "");
  const clearing = $derived(store.marked.size > 0);
  const orderable = $derived(store.orderTab !== null);

  function nextOrder(column: Column): string {
    const next = clicked(store.order, column);
    return next ? `Order ${describeOrder(next)}` : "Back to the list's own order";
  }

  function crateTitle(crate: Playlist): string {
    return `${folderLabel(crate.folder)} › ${crateName(crate)}`;
  }

  function marker(path: string): string {
    if (player.path !== path) {
      return "";
    }
    return player.paused ? "♪" : "♫";
  }

  function mark(index: number): void {
    const path = paths[index];
    if (path && store.markable) {
      store.pane = "tracks";
      store.toggleMark(path);
      store.moveCursor(index);
    }
  }

  function markOrClear(): void {
    store.pane = "tracks";
    if (clearing) {
      store.marked.clear();
      return;
    }
    store.markAll();
  }

  function select(index: number, event: MouseEvent): void {
    store.pane = "tracks";
    const path = paths[index];
    if (!path) {
      return;
    }
    if (store.markable && (event.metaKey || event.ctrlKey)) {
      mark(index);
      return;
    }
    if (store.markable && event.shiftKey) {
      store.markRange(store.cursor, index);
      store.moveCursor(index);
      return;
    }
    store.moveCursor(index);
  }

  function play(index: number): void {
    const path = paths[index];
    if (path) {
      store.moveCursor(index);
    }
    if (path && path in store.tracks) {
      playListed(path);
    }
  }

  function measure(): void {
    const element = scroller.value;
    if (element) {
      view.top = element.scrollTop;
      view.height = element.clientHeight;
    }
  }

  function scrollList(top: number): void {
    const element = scroller.value;
    if (element) {
      element.scrollTop = top;
      view.top = element.scrollTop;
    }
  }

  function rowAt(index: number): Element | null {
    return scroller.value?.querySelector(`[data-index="${index}"]`) ?? null;
  }

  function reveal(cursor: number): void {
    const row = rowAt(cursor);
    if (row) {
      row.scrollIntoView({ block: "nearest" });
      return;
    }
    if (cursor < paths.length) {
      scrollList(scrolledTo(cursor, view.top, height));
      void tick().then(() => rowAt(cursor)?.scrollIntoView({ block: "nearest" }));
    }
  }

  $effect(() => {
    const element = scroller.value;
    if (!element) {
      return;
    }
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    element.addEventListener("scroll", measure, { passive: true });
    measure();
    return () => {
      observer.disconnect();
      element.removeEventListener("scroll", measure);
    };
  });

  $effect(() => {
    void paths;
    const cursor = store.cursor;
    if (scroller.value) {
      untrack(() => reveal(cursor));
    }
  });

  $effect(() => {
    void openId;
    if (scroller.value) {
      untrack(() => scrollList(centred(store.cursor, height)));
    }
  });
</script>

<Window
  title={playlist ? `${titles[tab]}${store.dirty && tab === "crates" ? " *" : ""}` : titles[tab]}
  foot={paths.length
    ? `${store.cursor + 1} / ${paths.length}${store.marked.size ? ` · ${store.marked.size} marked` : ""}`
    : ""}
  {focused}
  class="track-window"
>
  {#if playlist}
    <div class="head" class:charted={Boolean(described?.styles.length)}>
      <div class="crumb" title="{parent}{heading}">
        {#if parent}<span class="folder-name">{parent}</span>{/if}<span class="name">{heading}</span>
        {#if playlist.new}<span class="fresh" title="New since the last update">new</span>{/if}
      </div>
      {#if described?.styles.length}
        <div class="styles" aria-label="Styles">
          {#each described.styles.slice(0, 5) as style (style.name)}
            <span class="style-name">{style.name}</span>
            <span class="bar" aria-hidden="true">
              {"■".repeat(litCells(style.share, 16))}<b class="off">
                {"■".repeat(16 - litCells(style.share, 16))}
              </b>
            </span>
            <span class="pct">{Math.round(style.share * 100)}%</span>
          {/each}
        </div>
      {/if}
      <div class="meta">{described?.summary}{range && tab !== "tempo" ? ` · ${range} BPM` : ""}</div>
      <div class="buttons">
        <Button label="&Audition" onclick={() => onaction("audition")} disabled={!store.playable.length} />
        <Button
          label="&What goes next"
          title="What mixes well after the highlighted track (F3)"
          onclick={() => onaction("next")}
          disabled={!(store.cursorPath && store.cursorPath in store.tracks)}
        />
        {#if tab === "crates"}
          <Button label="&Edit" onclick={() => onaction("edit")} disabled={playlist.id === UNSORTED} />
          <Button label="&Merge into…" onclick={() => onaction("merge")} />
          <Button
            label="&Dissolve"
            onclick={() => onaction("dissolve")}
            disabled={playlist.id === UNSORTED}
          />
        {:else if isRun}
          <Button label="&Rename" onclick={() => onaction("rename")} />
          <Button
            label="Ma&ke a mix from this run"
            title="Render this run as one DJ mix, in this order (K)"
            disabled={mixes.busy}
            onclick={() => onaction("mix")}
          />
          <Button label="&Delete" onclick={() => onaction("delete")} />
        {/if}
      </div>
      {#if HINTS[tab]}
        <div class="hint"><KeyText text={HINTS[tab]} /></div>
      {:else if isRun}
        <div class="hint">
          <KeyText text="[Alt+↑] and [Alt+↓] move tracks. Changes save at once; [F7] undoes." />
        </div>
      {/if}
    </div>
    <div class="rule"></div>
    <div class="grid header" class:run={isRun} class:crated={isTracks} style:--number="{digits + 1}ch">
      {#if store.markable}
        <button
          type="button"
          class="th r all"
          tabindex="-1"
          aria-label={clearing ? "Clear the marks" : "Mark every track"}
          title={clearing ? "Clear the marks (Esc)" : "Mark every track (Ctrl+A)"}
          onclick={markOrClear}
        >
          #
        </button>
      {:else}
        <span class="th r" aria-hidden="true">#</span>
      {/if}
      <span class="th" aria-hidden="true"></span>
      {#each COLUMNS as column (column)}
        {#if orderable}
          <button
            type="button"
            class="th order"
            class:r={column === "bpm"}
            tabindex="-1"
            aria-label="Order by {HEADINGS[column]}"
            title={nextOrder(column)}
            onclick={() => reorder(clicked(store.order, column))}
          >
            {HEADINGS[column]}{arrow(store.order, column)}
          </button>
        {:else}
          <span class="th" class:r={column === "bpm"} aria-hidden="true">{HEADINGS[column]}</span>
        {/if}
      {/each}
      <span class="th" aria-hidden="true">{isTracks ? "Crate" : "Styles"}</span>
      {#if isRun}<span class="th" aria-hidden="true"></span>{/if}
    </div>
    <div
      class="scroll grid tracks-grid"
      class:run={isRun}
      class:crated={isTracks}
      style:--number="{digits + 1}ch"
      role="listbox"
      tabindex="0"
      aria-label={store.order ? `Tracks, ${describeOrder(store.order)}` : "Tracks"}
      aria-multiselectable={store.markable}
      aria-activedescendant={cursorDrawn ? `row-${store.cursor}` : undefined}
      bind:this={scroller.value}
      onfocus={() => (store.pane = "tracks")}
    >
      <div class="spacer" aria-hidden="true" style:height="{from * ROW}px"></div>
      {#each drawn as path, offset (`${from + offset}:${path}`)}
        {@const index = from + offset}
        {@const track = store.tracks[path]}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <div
          id="row-{index}"
          class="row"
          class:sel={index === store.cursor}
          class:marked={store.marked.has(path)}
          role="option"
          aria-selected={index === store.cursor}
          aria-setsize={paths.length}
          aria-posinset={index + 1}
          title={trackHover(track, path)}
          aria-label={track
            ? `${track.artist} — ${track.title}`
            : `${trackLabel(undefined, path)} (not in your library)`}
          tabindex="-1"
          data-index={index}
          onclick={(event) => select(index, event)}
          ondblclick={() => play(index)}
        >
          {#if store.markable}
            <button
              type="button"
              class="n"
              tabindex="-1"
              aria-label="Mark"
              aria-pressed={store.marked.has(path)}
              title="Mark or unmark this track (X)"
              onclick={(event) => {
                event.stopPropagation();
                mark(index);
              }}
            >
              {store.marked.has(path) ? " √ " : ordinal(index, digits)}
            </button>
          {:else}
            <span class="n">{ordinal(index, digits)}</span>
          {/if}
          {#if track}
            <button
              type="button"
              class="mk"
              class:playing={player.path === path}
              tabindex="-1"
              aria-label={player.isPlaying(path) ? "Pause" : "Play"}
              onclick={(event) => {
                event.stopPropagation();
                play(index);
              }}
            >
              {marker(path)}
            </button>
            <span class="ar">{track.artist}</span>
            <span class="ti">{track.title}</span>
            <span class="bp">{track.bpm.toFixed(1)}</span>
            <span class="ky">{track.key ?? ""}</span>
            <span class="en"><Meter level={track.energy} /></span>
            {#if isTracks}
              {@const crate = store.crateOf(path)}
              <span class="hd" title={crate ? crateTitle(crate) : undefined}>
                {crate ? crateName(crate) : ""}
              </span>
            {:else}
              <span class="hd">
                {#each styleTags(track) as tag, tagIndex (tagIndex)}
                  <span class="tag" class:listed={tag.source !== "heard"} title={STYLE_SOURCES[tag.source]}>
                    {tag.name}
                  </span>
                {/each}
              </span>
            {/if}
          {:else}
            <span></span>
            <span class="ar"></span>
            <span class="ti">{trackLabel(undefined, path)}</span>
            <span class="bp"></span>
            <span class="ky"></span>
            <span class="en"></span>
            <span class="hd missing">not in your library</span>
          {/if}
          {#if isRun}
            <button
              type="button"
              class="rm"
              tabindex="-1"
              aria-label="Take out of this run"
              title="Take out of this run"
              onclick={(event) => {
                event.stopPropagation();
                store.moveCursor(index);
                takeOut(playlist.id, [path]);
              }}
            >
              ✕
            </button>
          {/if}
        </div>
      {:else}
        <div class="empty">
          {isTracks && store.search ? "No tracks match that search." : "No tracks here."}
        </div>
      {/each}
      <div class="spacer" aria-hidden="true" style:height="{(paths.length - to) * ROW}px"></div>
    </div>
    <ScrollBar target={scroller.value} rows={paths.length} />
    <div
      class="status"
      aria-live="polite"
      style:--crate={cursorCrate ? `${crateTitle(cursorCrate).length}ch` : null}
    >
      {#if cursorCrate}
        <span class="k">Crate</span>
        <button
          type="button"
          class="v link crate"
          title="Open this crate (G)"
          aria-label="Open {crateName(cursorCrate)}"
          onclick={() => onaction("crate")}
        >
          {crateTitle(cursorCrate)}
        </button>
      {/if}{#if cursorTrack}
        <span class="k">Folder</span>
        <button
          type="button"
          class="v link"
          title="Show in Finder (F)"
          aria-label="Show {cursorTrack.title} in Finder"
          onclick={() => onaction("reveal")}
        >
          {cursorTrack.folder}
        </button>
        {#if cursorTrack.styles.length}<span class="k">{STYLE_LABELS[cursorTrack.style_source]}</span>
          <span class="v">{cursorTrack.styles.join(", ")}</span>{/if}
        {#if cursorTrack.family}<span class="k">Family</span> <span class="v">{cursorTrack.family}</span>{/if}
      {:else if store.cursorPath}
        <span class="k">Missing</span> <span class="v">{store.cursorPath}</span>
      {/if}
    </div>
  {:else}
    <div class="empty">
      {#each EMPTY[tab] as line (line)}
        <p><KeyText text={line} /></p>
      {/each}
    </div>
  {/if}
</Window>

<style>
  :global(.track-window) {
    grid-column: 2;
    grid-row: 1;
    container-type: inline-size;
  }

  .head {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    padding: 8px 0 8px;
  }

  .head.charted {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 0 4ch;
  }

  .crumb {
    white-space: pre;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .folder-name {
    color: var(--cyan);
  }

  .name {
    color: var(--white);
  }

  .fresh {
    color: var(--yellow);
    padding-left: 1ch;
  }

  .meta {
    white-space: pre;
    padding-top: 16px;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .head:not(.charted) {
    grid-template-columns: auto minmax(0, 1fr);
    gap: 0 2ch;
  }

  .head:not(.charted) .meta {
    padding-top: 0;
    text-align: right;
  }

  .head:not(.charted) .buttons,
  .head:not(.charted) .hint {
    grid-column: 1 / -1;
  }

  @container (width < 760px) {
    .head.charted {
      grid-template-columns: minmax(0, 1fr);
    }

    .head .styles {
      grid-row: auto;
    }

    .head .styles > :nth-child(n + 7) {
      display: none;
    }

    .head.charted .meta {
      padding-top: 0;
    }
  }

  .styles {
    grid-row: span 4;
    display: grid;
    grid-template-columns: 14ch 16ch 4ch;
    gap: 0 1ch;
    white-space: pre;
    align-content: start;
  }

  .style-name {
    color: var(--grey);
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .bar {
    color: var(--cyan);
  }

  .pct {
    color: var(--yellow);
    text-align: right;
  }

  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 16px 3ch;
    padding-top: 16px;
    padding-bottom: 8px;
  }

  .hint {
    color: var(--cyan);
    padding-top: 8px;
    grid-column: 1;
  }

  .rule {
    border-top: 1px solid var(--lcyan);
    margin: 8px -1ch 0;
  }

  .grid {
    --columns: calc(var(--number, 4ch) + 1ch) 2ch minmax(8ch, 2fr) minmax(10ch, 3fr) 6ch 5ch 9ch;
    display: grid;
    grid-template-columns: var(--columns) minmax(0, 3fr);
    margin: 0 -1ch;
  }

  .grid.run {
    grid-template-columns: var(--columns) minmax(0, 3fr) 2ch;
  }

  .grid.crated {
    grid-template-columns: var(--columns) minmax(6ch, 2fr);
  }

  .tracks-grid {
    grid-auto-rows: auto;
    align-content: start;
  }

  .spacer {
    grid-column: 1 / -1;
  }

  .th {
    color: var(--yellow);
    white-space: pre;
    overflow: hidden;
    text-overflow: ellipsis;
    padding: 8px 1ch 8px 0;
  }

  .r {
    text-align: right;
  }

  .row {
    display: grid;
    grid-column: 1 / -1;
    grid-template-columns: subgrid;
    height: 16px;
    cursor: default;
  }

  .row > :global(*) {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    padding-right: 1ch;
  }

  .row > :global(:first-child) {
    padding-left: 1ch;
  }

  .n {
    color: var(--cyan);
  }

  button.n:hover,
  .all:hover,
  .order:hover {
    background: var(--lcyan);
    color: var(--black);
  }

  .mk {
    cursor: pointer;
  }

  .mk.playing {
    color: var(--yellow);
  }

  .row:hover .mk:empty::after {
    content: "►";
    color: var(--lcyan);
  }

  .ar {
    color: var(--white);
  }

  .bp {
    text-align: right;
    color: var(--white);
  }

  .ky {
    color: var(--lcyan);
  }

  .hd {
    color: var(--cyan);
  }

  .tag + .tag::before {
    content: " · ";
    color: var(--cyan);
  }

  .listed {
    color: var(--white);
  }

  .row.marked .tag,
  .row.marked .tag::before,
  .row.sel .tag,
  .row.sel .tag::before {
    color: inherit;
  }

  .missing {
    color: var(--lred);
  }

  .rm {
    color: var(--lcyan);
    visibility: hidden;
  }

  .row:hover .rm,
  .row.sel .rm {
    visibility: visible;
  }

  .row.marked > :global(*) {
    color: var(--yellow);
  }

  .row.marked .n {
    color: var(--white);
  }

  .row.sel {
    color: var(--yellow);
  }

  .row.sel > :global(*) {
    color: var(--yellow);
  }

  :global(.focus) .row.sel {
    background: var(--cyan);
  }

  :global(.focus) .row.sel > :global(*) {
    color: var(--black);
  }

  :global(.focus) .row.sel.marked .n {
    color: var(--white);
  }

  :global(.focus) .row.sel :global(.off) {
    color: var(--blue);
  }

  :global(.focus) .row.sel .mk.playing {
    color: var(--white);
  }

  .status {
    white-space: pre;
    overflow: hidden;
    text-overflow: ellipsis;
    padding-top: 8px;
    margin: 0 -1ch;
    padding-left: 1ch;
    border-top: 1px solid var(--lcyan);
  }

  .k {
    color: var(--cyan);
  }

  .k:not(:first-child) {
    padding-left: 2ch;
  }

  .v {
    color: var(--white);
  }

  .link {
    display: inline-block;
    overflow: hidden;
    text-overflow: ellipsis;
    vertical-align: top;
    text-decoration: underline dotted;
    text-underline-offset: 3px;
  }

  .crate {
    max-width: calc(100% - 30ch);
  }

  .crate ~ .link {
    max-width: calc(100% - 16ch - min(var(--crate), 100% - 30ch));
  }

  .link:hover,
  .link:focus-visible {
    background: var(--cyan);
    color: var(--black);
  }

  .empty {
    grid-column: 1 / -1;
    padding: 16px 1ch 0;
    color: var(--cyan);
    white-space: normal;
  }

  .empty p {
    margin: 0 0 16px;
  }
</style>
