<script lang="ts">
  import { untrack } from "svelte";
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";

  type Props = {
    title: string;
    initial: string;
    note?: string;
    onsave: (name: string) => void;
    onclose: () => void;
  };

  const { title, initial, note, onsave, onclose }: Props = $props();
  const draft = $state(untrack(() => ({ name: initial })));

  function save(): void {
    if (draft.name.trim()) {
      onsave(draft.name);
    }
  }
</script>

<Dialog {title} width={52} onconfirm={save} oncancel={onclose}>
  {#if note}
    <div class="hint">{note}</div>
  {/if}
  <label class="label" for="rename-name"><u>N</u>ame</label>
  <input
    id="rename-name"
    class="field"
    bind:value={draft.name}
    spellcheck="false"
    autocomplete="off"
    onfocus={(event) => event.currentTarget.select()}
  />
  {#snippet buttons()}
    <Button label="   OK   " primary onclick={save} disabled={!draft.name.trim()} />
    <Button label=" Cancel " onclick={onclose} />
  {/snippet}
</Dialog>
