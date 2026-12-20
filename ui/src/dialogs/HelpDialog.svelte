<script lang="ts">
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { api } from "../lib/api";
  import help from "../lib/help.json";
  import type { KeyMap } from "../lib/keys";
  import { newVersion } from "../lib/newversion.svelte";
  import { UP_TO_DATE } from "../lib/news";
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
  {#if installed.version || newVersion.shown}
    <div class="label">Version</div>
  {/if}
  {#if installed.version}
    <p class="manual">This is Crate {installed.version}.</p>
  {/if}
  {#if newVersion.shown}
    <section class="news" aria-label="New version">
      {#if newVersion.version}
        <p class="manual">Crate {newVersion.version} is available.</p>
        {#if newVersion.blocked}
          <p class="manual hint">{newVersion.blocked}</p>
        {:else}
          <div class="row">
            <Button
              label={newVersion.installing ? " Installing… " : " Restart to update "}
              disabled={newVersion.installing || newVersion.waiting !== null}
              onclick={() => void newVersion.install()}
            />
          </div>
          {#if newVersion.waiting}
            <p class="manual hint">{newVersion.waiting}</p>
          {/if}
        {/if}
      {:else if newVersion.news.state === "latest"}
        <p class="manual">{UP_TO_DATE}.</p>
      {/if}
      {#if !newVersion.version}
        <div class="row">
          <Button
            label={newVersion.checking ? " Checking… " : " Check for a new version "}
            disabled={newVersion.checking}
            onclick={() => void newVersion.check()}
          />
        </div>
      {/if}
      {#if newVersion.problem}
        <p class="manual error" role="alert">{newVersion.problem}</p>
      {/if}
    </section>
  {/if}
  <div class="label">Manual</div>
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
    <Button label="   OK   " primary autofocus onclick={onclose} />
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

  .news .hint {
    color: var(--black);
  }

  .row {
    padding: 8px 2ch;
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
