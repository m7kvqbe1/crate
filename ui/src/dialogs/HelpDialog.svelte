<script lang="ts">
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { api } from "../lib/api";
  import help from "../lib/help.json";
  import type { KeyMap } from "../lib/keys";
  import { desktop } from "../lib/session.svelte";

  type Props = { onclose: () => void };

  const MANUAL = "m7kvqbe1.github.io/crate/docs";

  const SECTIONS = [
    ...help.sections,
    { title: "Zoom", keys: desktop() ? help.zoom.desktop : help.zoom.browser },
  ];

  const { onclose }: Props = $props();

  const installed = $state<{ version: string | null }>({ version: null });

  $effect(() => {
    api
      .version()
      .then(({ version }) => {
        installed.version = version;
      })
      .catch(() => undefined);
  });

  function linkKeys(): KeyMap {
    const focused = document.activeElement;
    return focused instanceof HTMLAnchorElement ? { Enter: () => focused.click() } : {};
  }
</script>

<Dialog title="Help" width={64} onconfirm={onclose} oncancel={onclose} extraKeys={linkKeys}>
  {#if installed.version}
    <p class="manual">This is Crate {installed.version}.</p>
  {/if}
  <p class="manual">
    The manual covers everything Crate does:
    <a href="https://{MANUAL}/" target="_blank" rel="noreferrer">{MANUAL}</a>
  </p>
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
  .manual {
    margin: 0;
    padding: 0 2ch;
  }

  .manual a {
    color: var(--blue);
  }

  .manual a:hover,
  .manual a:focus-visible {
    background: var(--cyan);
    color: var(--black);
    outline: 0;
  }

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
