<script lang="ts">
  import { tick } from "svelte";
  import Button from "../components/Button.svelte";
  import Choice from "../components/Choice.svelte";
  import { litCells } from "../lib/format";
  import { keys, PRIORITY, type KeyMap } from "../lib/keys";
  import { updater } from "../lib/pipeline.svelte";
  import { modelLine, shortPath, sources } from "../lib/sources.svelte";
  import { store } from "../lib/store.svelte";

  type Props = { numbered?: boolean; width?: number };

  const BAR = 24;

  const { numbered = false, width = 30 }: Props = $props();
  const token = $state({ value: "", editing: false });
  const status = $derived(sources.status);
  const count = new Intl.NumberFormat("en-GB");
  const job = $derived(status?.models.job);
  const canDownload = $derived(Boolean(status && !status.models.ready && !sources.downloading));

  function addFolder(): void {
    if (!sources.choosing) {
      void sources.addFolder();
    }
  }

  function download(): void {
    if (canDownload) {
      void sources.downloadModels();
    }
  }

  async function changeToken(): Promise<void> {
    token.editing = true;
    await tick();
    document.getElementById("discogs-token")?.focus();
  }

  async function cancelToken(): Promise<void> {
    token.value = "";
    token.editing = false;
    sources.tokenNote = null;
    await tick();
    document.getElementById("discogs-change")?.focus();
  }

  function discogsHint(configured: boolean, on: boolean): string {
    if (configured) {
      return "Slower: Discogs allows about one request a second. It helps most when your files have no genre tags.";
    }
    return on ? "Discogs needs a token: save one above, or untick this." : "Saving a token turns this on.";
  }

  async function switchDiscogs(): Promise<void> {
    await sources.switchDiscogs();
    updater.unpick("discogs");
  }

  function panelKeys(): KeyMap {
    return { a: addFolder, d: download };
  }

  $effect(() => keys.push(panelKeys, PRIORITY.view));

  function heading(number: number, text: string): string {
    return numbered ? `${number}. ${text}` : text;
  }

  async function saveToken(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (await sources.saveToken(token.value)) {
      token.value = "";
      token.editing = false;
      updater.unpick("discogs");
    }
  }
</script>

{#if status}
  {#if !status.ffmpeg.ready}
    <section aria-label="ffmpeg">
      <p class="note error" role="alert">{status.ffmpeg.message}, then press Try again.</p>
      <div class="buttons">
        <Button label="Try again" onclick={() => void sources.load()} />
      </div>
    </section>
  {/if}
  <section aria-labelledby="folders-label">
    <div class="label" id="folders-label">{heading(1, "Music folders")}</div>
    <ul class="folders">
      {#each status.roots as root (root.path)}
        <li>
          <span class="path" title={root.path}>{shortPath(root.path, width)}</span>
          <span class="leader"></span>
          {#if root.exists && !status.library.tracks}
            <span class="fresh">not scanned yet</span>
          {:else if root.exists}
            <span class="count">{count.format(root.tracks)}</span>
          {:else}
            <span class="missing">missing</span>
          {/if}
          <button
            type="button"
            class="remove"
            aria-label="Stop using {root.path}"
            title={status.roots.length < 2 ? "Add another folder first" : "Stop using this folder"}
            disabled={status.roots.length < 2}
            onclick={() => void sources.removeFolder(root.path)}
          >
            ✕
          </button>
        </li>
      {/each}
    </ul>
    {#if !status.roots.length}
      <p class="hint">Add the folders your music lives in.</p>
    {/if}
    <div class="buttons">
      <Button
        label={sources.choosing ? " Choosing… " : "&Add a folder…"}
        disabled={sources.choosing}
        onclick={addFolder}
      />
    </div>
    {#if sources.folderNote}
      <p class="note {sources.folderNote.tone}" role="alert">{sources.folderNote.text}</p>
    {/if}
  </section>

  <section aria-labelledby="discogs-label">
    <div class="label" id="discogs-label">{heading(2, "Discogs")}</div>
    {#if status.discogs.configured && !token.editing}
      <p class="row">
        <span>Token {status.discogs.masked}</span>
        <button id="discogs-change" type="button" class="link" onclick={() => void changeToken()}>
          Change
        </button>
      </p>
    {:else}
      <p class="hint">
        Optional. A free personal token from discogs.com/settings/developers lets Crate read each release's
        styles.
      </p>
      <form class="token" onsubmit={(event) => void saveToken(event)}>
        <input
          id="discogs-token"
          class="field"
          type="password"
          aria-label="Discogs token"
          placeholder="Paste your token"
          bind:value={token.value}
          autocomplete="off"
          spellcheck="false"
        />
        <button type="submit" class="btn" disabled={!token.value.trim()}>Save</button>
        {#if status.discogs.configured}
          <button type="button" class="btn" onclick={() => void cancelToken()}>Cancel</button>
        {/if}
      </form>
    {/if}
    <div class="switch">
      <Choice
        kind="check"
        label="Look up styles on Discogs"
        checked={store.settings.discogs === true}
        disabled={!status.discogs.configured && store.settings.discogs !== true}
        onchange={() => void switchDiscogs()}
      />
    </div>
    <p class="hint">{discogsHint(status.discogs.configured, store.settings.discogs === true)}</p>
    {#if sources.tokenNote}
      <p class="note {sources.tokenNote.tone}" role={sources.tokenNote.tone === "error" ? "alert" : "status"}>
        {sources.tokenNote.text}
      </p>
    {/if}
  </section>

  <section aria-labelledby="models-label">
    <div class="label" id="models-label">{heading(3, "Models")}</div>
    <p class="row" class:ready={status.models.ready}>
      {#if status.models.ready}<span class="lgreen" aria-hidden="true">√</span>{/if}
      <span>{modelLine(status.models)}</span>
    </p>
    {#if job?.state === "running" && job.total}
      <div class="bar" aria-hidden="true">
        <span class="lit">{"■".repeat(litCells(job.done / job.total, BAR))}</span><span class="unlit">
          {"■".repeat(BAR - litCells(job.done / job.total, BAR))}
        </span>
      </div>
    {/if}
    {#if canDownload}
      <p class="hint">Crate listens to each track and makes mixes with these. They download once.</p>
      <div class="buttons">
        <Button label="&Download the models" onclick={download} />
      </div>
    {/if}
    {#if sources.modelNote}
      <p class="note {sources.modelNote.tone}" role="alert">{sources.modelNote.text}</p>
    {/if}
  </section>
{:else}
  <p class="hint">Reading the setup…</p>
{/if}

<style>
  section {
    padding-bottom: 16px;
  }

  .label {
    color: var(--yellow);
  }

  .folders {
    list-style: none;
    margin: 0;
    padding: 0 0 0 2ch;
  }

  .folders li {
    display: flex;
    white-space: pre;
  }

  .path {
    color: var(--white);
    overflow: hidden;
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

  .missing {
    color: var(--yellow);
  }

  .fresh {
    color: var(--cyan);
  }

  .remove {
    color: var(--lcyan);
    padding: 0 0 0 1ch;
  }

  .remove:disabled {
    color: var(--lblue);
    cursor: default;
  }

  .remove:enabled:hover,
  .remove:focus-visible {
    color: var(--white);
  }

  .hint {
    color: var(--cyan);
    margin: 0;
    padding-left: 2ch;
  }

  .row {
    display: flex;
    gap: 2ch;
    margin: 0;
    padding-left: 2ch;
  }

  .link {
    color: var(--lcyan);
    text-decoration: underline;
  }

  .link:hover,
  .link:focus-visible {
    color: var(--white);
  }

  .token {
    display: flex;
    gap: 2ch;
    padding: 8px 0 0 2ch;
  }

  .token .field {
    flex: 1;
    min-width: 0;
    background: var(--black);
  }

  .buttons {
    display: flex;
    gap: 3ch;
    padding: 8px 0 0 2ch;
  }

  .switch {
    padding: 8px 0 0 2ch;
  }

  .bar {
    padding-left: 2ch;
    white-space: pre;
  }

  .lit {
    color: var(--lcyan);
  }

  .unlit {
    color: var(--lblue);
  }

  .note {
    margin: 8px 0 0;
    padding-left: 2ch;
  }

  .note.ok {
    color: var(--lgreen);
  }

  .note.error {
    color: var(--yellow);
  }
</style>
