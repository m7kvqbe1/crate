<script lang="ts">
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { matchesFilter } from "../lib/crates";
  import { crateName } from "../lib/format";
  import { store } from "../lib/store.svelte";
  import type { Playlist } from "../lib/types";

  type Props = {
    title: string;
    exclude: string | null;
    offerNew: boolean;
    onpick: (id: string) => void;
    onnew: () => void;
    onclose: () => void;
    playlists?: Playlist[];
    noun?: "crate" | "run";
  };

  const NEW = "\u0000new";

  const {
    title,
    exclude,
    offerNew,
    onpick,
    onnew,
    onclose,
    playlists = store.crates,
    noun = "crate",
  }: Props = $props();
  const NAMES = { crate: "Crates", run: "Runs" };
  const view = $state({ filter: "", cursor: 0 });
  const list = $state<{ value: HTMLElement | null }>({ value: null });
  const crates = $derived(
    playlists.filter((crate) => crate.id !== exclude && matchesFilter(crate, view.filter)),
  );
  const options = $derived([...(offerNew ? [NEW] : []), ...crates.map((crate) => crate.id)]);

  function move(index: number): void {
    view.cursor = Math.max(0, Math.min(options.length - 1, index));
  }

  function choose(id: string | undefined = options[view.cursor]): void {
    if (id === NEW) {
      onnew();
      return;
    }
    if (id) {
      onpick(id);
    }
  }

  $effect(() => {
    void view.filter;
    view.cursor = 0;
  });

  $effect(() => {
    list.value?.querySelector(`[data-index="${view.cursor}"]`)?.scrollIntoView({ block: "nearest" });
  });
</script>

<Dialog
  {title}
  width={56}
  onconfirm={() => choose()}
  oncancel={onclose}
  extraKeys={() => ({
    ArrowDown: () => move(view.cursor + 1),
    ArrowUp: () => move(view.cursor - 1),
    PageDown: () => move(view.cursor + 8),
    PageUp: () => move(view.cursor - 8),
  })}
>
  <label class="label" for="pick-filter"><u>F</u>ind a {noun}</label>
  <input
    id="pick-filter"
    class="field"
    role="combobox"
    aria-expanded="true"
    aria-controls="pick-list"
    aria-activedescendant={options.length ? `pick-${view.cursor}` : undefined}
    bind:value={view.filter}
    spellcheck="false"
    autocomplete="off"
  />
  <div class="list" id="pick-list" role="listbox" aria-label={NAMES[noun]} bind:this={list.value}>
    {#each options as id, index (id)}
      {@const crate = playlists.find((each) => each.id === id)}
      <div
        id="pick-{index}"
        class="option"
        class:sel={index === view.cursor}
        role="option"
        aria-selected={index === view.cursor}
        tabindex="-1"
        data-index={index}
        onclick={() => choose(id)}
        onkeydown={(event) => event.key === "Enter" && choose(id)}
      >
        {#if id === NEW}
          <span class="new">+ New {noun}…</span>
        {:else if crate}
          <span class="folder">{crate.folder} ›</span>
          <span class="name" title={crateName(crate)}>{crateName(crate)}</span>
          {#if crate.new}<span class="fresh" title="New since the last update">new</span>{/if}
          <span class="count">{crate.tracks.length}</span>
        {/if}
      </div>
    {:else}
      <div class="none">No {noun}s match.</div>
    {/each}
  </div>
  {#snippet buttons()}
    <Button label="   OK   " primary onclick={() => choose()} disabled={!options.length} />
    <Button label=" Cancel " onclick={onclose} />
  {/snippet}
</Dialog>

<style>
  .list {
    margin-top: 16px;
    height: calc(16px * 12);
    overflow-y: auto;
    overflow-x: hidden;
    background: var(--blue);
    color: var(--grey);
    scrollbar-width: none;
  }

  .option {
    display: flex;
    gap: 1ch;
    white-space: pre;
    padding: 0 1ch;
    cursor: pointer;
  }

  .folder {
    color: var(--cyan);
  }

  .name {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--white);
  }

  .count {
    color: var(--grey);
  }

  .fresh {
    color: var(--yellow);
  }

  .new {
    color: var(--yellow);
  }

  .option.sel {
    background: var(--cyan);
  }

  .option.sel > span {
    color: var(--black);
  }

  .none {
    padding: 0 1ch;
    color: var(--cyan);
  }
</style>
