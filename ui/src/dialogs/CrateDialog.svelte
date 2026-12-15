<script lang="ts">
  import { untrack } from "svelte";
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { folderNames, storedName, type CrateFields } from "../lib/crates";
  import { store } from "../lib/store.svelte";
  import type { Playlist } from "../lib/types";

  type Props = {
    title: string;
    initial: CrateFields;
    count: number | null;
    crate?: Pick<Playlist, "name" | "folder">;
    onsave: (fields: CrateFields) => void;
    onclose: () => void;
  };

  const { title, initial, count, crate, onsave, onclose }: Props = $props();
  const draft = $state(untrack(() => ({ ...initial })));
  const folders = $derived(folderNames(store.crates));
  const typed = $derived(draft.folder.trim().toLowerCase());
  const matching = $derived(
    folders.some((folder) => folder.toLowerCase() === typed)
      ? folders
      : folders.filter((folder) => folder.toLowerCase().includes(typed)),
  );
  const problem = $derived(draft.name.trim() ? "" : "Give the crate a name.");

  const folderInput = $state<{ value: HTMLInputElement | null }>({ value: null });

  function pickFolder(folder: string): void {
    draft.folder = folder;
    folderInput.value?.focus();
  }

  function save(): void {
    if (!problem) {
      onsave({ name: draft.name, folder: draft.folder });
    }
  }
</script>

<Dialog {title} width={52} onconfirm={save} oncancel={onclose}>
  {#if count !== null}
    <div class="hint">{count === 1 ? "1 track goes into it." : `${count} tracks go into it.`}</div>
  {/if}
  <label class="label" for="crate-name"><u>N</u>ame</label>
  <input id="crate-name" class="field" bind:value={draft.name} spellcheck="false" autocomplete="off" />
  {#if crate}
    <div class="hint">In rekordbox: {storedName(crate, draft.name)}</div>
  {/if}
  <label class="label" for="crate-folder"><u>F</u>older</label>
  <input
    id="crate-folder"
    class="field"
    bind:this={folderInput.value}
    bind:value={draft.folder}
    spellcheck="false"
    autocomplete="off"
    aria-describedby="crate-folders"
  />
  <div class="folders" id="crate-folders">
    {#each matching as folder (folder)}
      <button
        type="button"
        class="folder"
        class:on={folder === draft.folder}
        onclick={() => pickFolder(folder)}
      >
        {folder}
      </button>
    {:else}
      <span class="new-folder">A new folder called “{draft.folder.trim() || "Unfiled"}”</span>
    {/each}
  </div>
  {#if problem}
    <div class="error" role="alert">{problem}</div>
  {/if}
  {#snippet buttons()}
    <Button label="   OK   " primary onclick={save} disabled={Boolean(problem)} />
    <Button label=" Cancel " onclick={onclose} />
  {/snippet}
</Dialog>

<style>
  .folders {
    display: flex;
    flex-wrap: wrap;
    gap: 0 2ch;
    padding-top: 8px;
    min-height: 24px;
  }

  .folder {
    color: var(--blue);
    white-space: pre;
  }

  .folder:hover,
  .folder:focus-visible,
  .folder.on {
    color: var(--white);
  }

  .new-folder {
    color: var(--dgrey);
  }
</style>
