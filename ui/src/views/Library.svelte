<script lang="ts">
  import { untrack } from "svelte";
  import Button from "../components/Button.svelte";
  import Window from "../components/Window.svelte";
  import { run } from "../lib/actions";
  import { dated } from "../lib/format";
  import { keys, PRIORITY } from "../lib/keys";
  import { updater } from "../lib/pipeline.svelte";
  import { sources } from "../lib/sources.svelte";
  import { store } from "../lib/store.svelte";
  import { usb } from "../lib/usb.svelte";
  import SourcesPanel from "./SourcesPanel.svelte";
  import UpdatePanel from "./UpdatePanel.svelte";

  const facts = $derived(updater.facts);
  const failures = $derived(facts?.analysis_failures ?? []);
  const unlisted = $derived(Math.max(0, (facts?.analysis_errors ?? 0) - failures.length));
  const count = new Intl.NumberFormat("en-GB");

  function fileName(path: string): string {
    return path.split("/").pop() || path;
  }

  $effect(() => {
    untrack(() => {
      store.pane = "lists";
    });
    void updater.boot();
    void sources.load();
  });

  $effect(() =>
    keys.push(
      () => ({
        u: () => run("update"),
        r: () => run("retry"),
      }),
      PRIORITY.view,
    ),
  );
</script>

<div class="library">
  <Window title="Library" foot={facts ? `${count.format(facts.tracks)} tracks` : ""}>
    <div class="scroll column">
      {#if facts}
        <dl class="facts">
          <dt>Tracks</dt>
          <dd>{count.format(facts.tracks)}</dd>
          <dt>Analysed</dt>
          <dd>{count.format(facts.analysed)}</dd>
          {#if facts.analysis_errors}
            <dt>Couldn't analyse</dt>
            <dd class="yellow">{count.format(facts.analysis_errors)}</dd>
          {/if}
          <dt>Releases</dt>
          <dd>{count.format(facts.releases)}</dd>
          <dt>With Discogs styles</dt>
          <dd>{count.format(facts.releases_with_styles)}</dd>
          <dt>Crates</dt>
          <dd>{facts.playlists ? "Built" : "Not built yet"}</dd>
          <dt>rekordbox library</dt>
          <dd>{facts.last_export ? dated(facts.last_export) : "Not written yet"}</dd>
        </dl>
      {:else}
        <p class="hint" class:problem={updater.factsUnreadable}>
          {updater.factsUnreadable
            ? "Couldn't read the library's numbers. Is Crate still running?"
            : "Reading the library…"}
        </p>
      {/if}
      <SourcesPanel />
      {#if facts?.rekordbox}
        <p class="hint">
          rekordbox reads the library from <span class="path">{facts.rekordbox}</span>. Point it there once
          under Preferences › Advanced › Database.
        </p>
      {/if}
      {#if failures.length}
        <section aria-labelledby="failed-label">
          <div class="label" id="failed-label">Couldn't analyse</div>
          <ul class="failures" aria-labelledby="failed-label">
            {#each failures as failure (failure.path)}
              <li>
                <span class="name" title={failure.path}>{fileName(failure.path)}</span>
                <span class="why" title={failure.error}>{failure.error}</span>
              </li>
            {/each}
            {#if unlisted}
              <li class="why">…and {count.format(unlisted)} more</li>
            {/if}
          </ul>
          <div class="buttons">
            <Button
              label="&Retry them"
              disabled={updater.running || usb.running}
              onclick={() => run("retry")}
            />
          </div>
        </section>
      {/if}
    </div>
  </Window>

  <Window title="Update" focused>
    <p class="intro">
      Turns your music folders into crates and a rekordbox library. Each track is looked up and analysed once,
      so later updates only do what's new.
    </p>
    <UpdatePanel choosable start="&Update the library" ready={!usb.running}>
      {#if usb.activity}
        <p class="hint">{usb.activity}. You can update the library once that's done.</p>
      {/if}
    </UpdatePanel>
  </Window>
</div>

<style>
  .library {
    display: grid;
    grid-template-columns: 46ch minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr);
    gap: 0 16px;
    padding: 12px 6px 0;
    min-height: 0;
    height: 100%;
  }

  .column {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    margin-right: -1ch;
    padding-right: 1ch;
  }

  .facts {
    display: grid;
    grid-template-columns: 1fr auto;
    margin: 8px 0 16px;
    white-space: pre;
  }

  dt {
    display: flex;
    overflow: hidden;
  }

  dt::after {
    content: " ································································";
    flex: 1;
    overflow: hidden;
    color: var(--lblue);
  }

  dd {
    margin: 0;
    padding-left: 1ch;
    color: var(--white);
    text-align: right;
  }

  dd.yellow {
    color: var(--yellow);
  }

  .hint {
    color: var(--cyan);
    margin: 0 0 16px;
  }

  section {
    padding-bottom: 16px;
  }

  .label {
    color: var(--yellow);
  }

  .buttons {
    padding: 8px 0 0 2ch;
  }

  .failures {
    list-style: none;
    margin: 0;
    padding: 0 0 0 2ch;
  }

  .name {
    display: block;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    color: var(--white);
  }

  .why {
    display: block;
    padding-left: 2ch;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    color: var(--cyan);
  }

  .hint.problem {
    color: var(--yellow);
  }

  .path {
    white-space: nowrap;
  }

  .intro {
    margin: 8px 0 16px;
    max-width: var(--measure);
  }
</style>
