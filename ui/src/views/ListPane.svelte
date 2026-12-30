<script lang="ts">
  import KeyText from "../components/KeyText.svelte";
  import ScrollBar from "../components/ScrollBar.svelte";
  import Window from "../components/Window.svelte";
  import { bpmRange, crateName, folderLabel, groupBy } from "../lib/format";
  import type { Playlist } from "../lib/types";
  import { store, type ListTab } from "../lib/store.svelte";

  type Props = { tab: ListTab };

  const TITLES: Record<ListTab, string> = {
    crates: "Crates",
    tracks: "Artists",
    tempo: "Tempo",
    roles: "Roles",
    runs: "Runs",
  };

  const { tab }: Props = $props();
  const scroller = $state<{ value: HTMLElement | null }>({ value: null });
  const groups = $derived(groupBy(store.visible, (playlist) => playlist.folder));
  const currentId = $derived(store.playlist?.id ?? null);
  const focused = $derived(store.pane === "lists");

  function label(playlist: Playlist): string {
    return tab === "crates" ? crateName(playlist) : playlist.name;
  }

  function range(playlist: Playlist): string {
    return tab === "crates" ? bpmRange(playlist.tracks, store.tracks) : "";
  }

  function choose(id: string): void {
    store.pane = "lists";
    store.open(id);
  }

  $effect(() => {
    const items = scroller.value?.querySelectorAll<HTMLElement>("[data-id]") ?? [];
    [...items].find((item) => item.dataset.id === currentId)?.scrollIntoView({ block: "nearest" });
  });
</script>

<Window title={TITLES[tab]} foot="{store.visible.length} of {store.total(tab)}" {focused}>
  <div class="filter">
    <label for="filter">{tab === "tracks" ? "Search:" : "Filter:"}</label>
    <input
      id="filter"
      class="filter-input"
      bind:value={() => store.query, (text) => store.setQuery(text)}
      spellcheck="false"
      autocomplete="off"
      data-passes="Meta+f"
      onfocus={() => (store.pane = "lists")}
    />
  </div>
  <div
    class="scroll list-scroll"
    role="listbox"
    tabindex="0"
    aria-label={TITLES[tab]}
    aria-activedescendant={currentId ? `list-${currentId}` : undefined}
    bind:this={scroller.value}
    onfocus={() => (store.pane = "lists")}
  >
    {#each groups as [folder, playlists] (folder)}
      {#if folder}
        <div class="folder" role="presentation">■ {folderLabel(folder)}</div>
      {/if}
      {#each playlists as playlist (playlist.id)}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <div
          id="list-{playlist.id}"
          class="item"
          class:on={playlist.id === currentId}
          role="option"
          aria-selected={playlist.id === currentId}
          tabindex="-1"
          data-id={playlist.id}
          onclick={() => choose(playlist.id)}
        >
          <span class="name" title={label(playlist)}>{label(playlist)}</span>
          {#if playlist.new}<span class="fresh" title="New since the last update">new</span>{/if}
          {#if range(playlist)}<span class="range">{range(playlist)}</span>{/if}
          <span class="leader"></span>
          <span class="count">{playlist.tracks.length}</span>
        </div>
      {/each}
    {:else}
      <div class="empty">
        {#if store.filter}
          Nothing matches that filter.<br /><KeyText text="[⌘F] searches every track." />
        {:else}
          Nothing here yet.
        {/if}
      </div>
    {/each}
  </div>
  <ScrollBar target={scroller.value} rows={store.visible.length} />
</Window>

<style>
  .filter {
    display: flex;
    gap: 1ch;
    white-space: pre;
    padding: 0 1ch 8px;
    margin: 0 -1ch;
    border-bottom: 1px solid var(--lcyan);
  }

  .filter label {
    color: var(--yellow);
  }

  .filter-input {
    flex: 1;
    min-width: 0;
    color: var(--white);
    background: transparent;
    border: 0;
    outline: 0;
    padding: 0;
    caret-color: var(--yellow);
  }

  .folder {
    color: var(--yellow);
    padding: 16px 1ch 0;
    white-space: pre;
  }

  .folder:first-child {
    padding-top: 8px;
  }

  .item:first-child {
    margin-top: 8px;
  }

  .list-scroll {
    margin: 0 -1ch;
  }

  .item {
    display: flex;
    white-space: pre;
    cursor: pointer;
    padding: 0 1ch;
  }

  .name {
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .range {
    color: var(--cyan);
    padding-left: 1ch;
  }

  .fresh {
    color: var(--yellow);
    padding-left: 1ch;
  }

  .leader {
    flex: 1;
    overflow: hidden;
    color: var(--lblue);
    padding: 0 1ch;
  }

  .leader::after {
    content: "··································································";
  }

  .count {
    color: var(--white);
  }

  .item.on {
    color: var(--yellow);
  }

  :global(.focus) .item.on {
    background: var(--cyan);
    color: var(--black);
  }

  :global(.focus) .item.on .range,
  :global(.focus) .item.on .fresh,
  :global(.focus) .item.on .count {
    color: var(--black);
  }

  :global(.focus) .item.on .leader {
    color: var(--blue);
  }

  .empty {
    padding: 16px 1ch 0;
    color: var(--cyan);
  }
</style>
