<script lang="ts">
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";
  import help from "../lib/help.json";
  import { desktop } from "../lib/session.svelte";

  type Props = { onclose: () => void };

  const SECTIONS = [
    ...help.sections,
    { title: "Zoom", keys: desktop() ? help.zoom.desktop : help.zoom.browser },
  ];

  const { onclose }: Props = $props();
</script>

<Dialog title="Help" width={64} onconfirm={onclose} oncancel={onclose}>
  {#each SECTIONS as section (section.title)}
    <div class="label">{section.title}</div>
    <dl>
      {#each section.keys as row (row.keys)}
        <dt>{row.keys}</dt>
        <dd>{row.does}</dd>
      {/each}
    </dl>
  {/each}
  {#snippet buttons()}
    <Button label="   OK   " primary onclick={onclose} />
  {/snippet}
</Dialog>

<style>
  dl {
    display: grid;
    grid-template-columns: 16ch 1fr;
    margin: 0;
    padding: 0 2ch;
  }

  dt {
    color: var(--white);
  }

  dd {
    margin: 0;
  }
</style>
