<script lang="ts">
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
  import { REBUILT, store, type ListTab } from "../lib/store.svelte";
  import { UNSORTED } from "../lib/crates";
  import { arrow, clicked, COLUMNS, describeOrder, HEADINGS, type Column } from "../lib/order";
  import { playListed, reorder, takeOut, type Command } from "../lib/actions";

  type Props = { tab: ListTab; onaction: (command: Command) => void };

  const { tab, onaction }: Props = $props();
  const scroller = $state<{ value: HTMLElement | null }>({ value: null });
  const playlist = $derived(store.playlist);
  const paths = $derived(store.paths);
  const focused = $derived(store.pane === "tracks");
  const described = $derived(playlist ? describe(playlist.description, paths.length) : null);
  const range = $derived(bpmRange(paths, store.tracks));
  const cursorTrack = $derived(store.cursorPath ? store.tracks[store.cursorPath] : undefined);
  const isRun = $derived(tab === "runs");
  const titles: Record<ListTab, string> = { crates: "Crate", tempo: "Tempo", roles: "Role", runs: "Run" };
  const EMPTY: Record<ListTab, string[]> = {
    crates: ["No crates yet. Open Library (Alt+L) and update it to sort your music into crates."],
    tempo: ["No tempo playlists yet. Open Library (Alt+L) and update it to make them."],
    roles: [
      "No warm-up, peak time or closing playlists yet. Open Library (Alt+L) and update it; each dance family with enough tracks gets its own.",
    ],
    runs: [
      "No runs yet. A run is a chain of tracks that mix one into the next, in the order you'll play them.",
      "To build one, open Crates (Alt+C), highlight a track and press F3 to see what goes next. → adds the highlighted track, ← takes the last one off and S saves the run.",
      "Or mark tracks in Crates and press U to make a run of them.",
    ],
  };
  const heading = $derived(playlist && tab === "crates" ? crateName(playlist) : (playlist?.name ?? ""));
  const clearing = $derived(store.marked.size > 0);
  const orderable = $derived(store.orderTab !== null);

  function nextOrder(column: Column): string {
    const next = clicked(store.order, column);
    return next ? `Order ${describeOrder(next)}` : "Back to the list's own order";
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

  $effect(() => {
    void paths;
    const row = scroller.value?.querySelector(`[data-index="${store.cursor}"]`);
    row?.scrollIntoView({ block: "nearest" });
  });

  $effect(() => {
    void playlist?.id;
    if (scroller.value) {
      scroller.value.scrollTop = 0;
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
      <div class="crumb" title="{folderLabel(playlist.folder)} › {heading}">
        <span class="folder-name">{folderLabel(playlist.folder)} ›</span>
        <span class="name">{heading}</span>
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
      {#if REBUILT[tab]}
        <div class="hint">{REBUILT[tab]}</div>
      {:else if isRun}
        <div class="hint">
          Runs (Crate › Runs in rekordbox) play in the order you give them: Alt+↑ and Alt+↓ move a track up or
          down. They reach rekordbox at the next library update and your USB stick at the next write. Changes
          save straight away, and F7 undoes them.
        </div>
      {/if}
    </div>
    <div class="rule"></div>
    <div class="grid header" class:run={isRun}>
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
      <span class="th" aria-hidden="true">Styles</span>
      {#if isRun}<span class="th" aria-hidden="true"></span>{/if}
    </div>
    <div
      class="scroll grid tracks-grid"
      class:run={isRun}
      role="listbox"
      tabindex="0"
      aria-label={store.order ? `Tracks, ${describeOrder(store.order)}` : "Tracks"}
      aria-multiselectable={store.markable}
      aria-activedescendant={paths.length ? `row-${store.cursor}` : undefined}
      bind:this={scroller.value}
      onfocus={() => (store.pane = "tracks")}
    >
      {#each paths as path, index (`${index}:${path}`)}
        {@const track = store.tracks[path]}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <div
          id="row-{index}"
          class="row"
          class:sel={index === store.cursor}
          class:marked={store.marked.has(path)}
          role="option"
          aria-selected={index === store.cursor}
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
              {store.marked.has(path) ? " √ " : ordinal(index)}
            </button>
          {:else}
            <span class="n">{ordinal(index)}</span>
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
            <span class="hd">
              {#each styleTags(track) as tag, tagIndex (tagIndex)}
                <span class="tag" class:listed={tag.source !== "heard"} title={STYLE_SOURCES[tag.source]}>
                  {tag.name}
                </span>
              {/each}
            </span>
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
        <div class="empty">No tracks here.</div>
      {/each}
    </div>
    <ScrollBar target={scroller.value} rows={paths.length} />
    <div class="status" aria-live="polite">
      {#if cursorTrack}
        <span class="k">Folder</span>
        <button
          type="button"
          class="v reveal"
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
        <p>{line}</p>
      {/each}
    </div>
  {/if}
</Window>

<style>
  :global(.track-window) {
    grid-column: 2;
    grid-row: 1;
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

  .head:not(.charted) .meta {
    padding-top: 0;
    text-align: right;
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
    max-width: var(--measure);
  }

  .rule {
    border-top: 1px solid var(--lcyan);
    margin: 8px -1ch 0;
  }

  .grid {
    display: grid;
    grid-template-columns: 4ch 2ch minmax(14ch, 26ch) minmax(18ch, 1fr) 6ch 5ch 9ch minmax(0, 40ch);
    padding-right: 1ch;
  }

  .grid.run {
    grid-template-columns: 4ch 2ch minmax(14ch, 26ch) minmax(18ch, 1fr) 6ch 5ch 9ch minmax(0, 36ch) 2ch;
  }

  .tracks-grid {
    grid-auto-rows: 16px;
    align-content: start;
  }

  .th {
    color: var(--yellow);
    white-space: pre;
    padding: 8px 1ch 8px 0;
  }

  .r {
    text-align: right;
  }

  .row {
    display: grid;
    grid-column: 1 / -1;
    grid-template-columns: subgrid;
    cursor: default;
  }

  .row > :global(*) {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    padding-right: 1ch;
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

  .reveal {
    text-decoration: underline dotted;
    text-underline-offset: 3px;
  }

  .reveal:hover,
  .reveal:focus-visible {
    background: var(--cyan);
    color: var(--black);
  }

  .empty {
    padding-top: 16px;
    color: var(--cyan);
    white-space: normal;
    max-width: var(--measure);
  }

  .empty p {
    margin: 0 0 16px;
  }
</style>
