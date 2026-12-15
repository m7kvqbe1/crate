<script lang="ts">
  import { untrack } from "svelte";
  import Button from "../components/Button.svelte";
  import Choice from "../components/Choice.svelte";
  import Window from "../components/Window.svelte";
  import { run } from "../lib/actions";
  import { dated, litCells } from "../lib/format";
  import { keys, PRIORITY } from "../lib/keys";
  import { elapsed, stepLine, STEPS, updater } from "../lib/pipeline.svelte";
  import { store } from "../lib/store.svelte";
  import type { PipelineStep, StepName, StepState } from "../lib/types";

  const BAR = 24;
  const GLYPHS: Record<StepState, { glyph: string; colour: string }> = {
    waiting: { glyph: "·", colour: "off" },
    running: { glyph: "►", colour: "yellow" },
    done: { glyph: "√", colour: "lgreen" },
    failed: { glyph: "!", colour: "lred" },
    skipped: { glyph: "-", colour: "off" },
    stopped: { glyph: "■", colour: "yellow" },
  };

  const clockNow = $state({ value: Date.now() });
  const log = $state<{ element: HTMLElement | null }>({ element: null });
  const facts = $derived(updater.facts);
  const running = $derived(updater.running);
  const live = $derived<Partial<Record<StepName, PipelineStep>>>(
    Object.fromEntries(updater.status.steps.map((step) => [step.name, step])),
  );
  const count = new Intl.NumberFormat("en-GB");

  function share(step: PipelineStep): number {
    return Math.max(0, Math.min(1, step.share ?? 0));
  }

  $effect(() => {
    untrack(() => {
      store.pane = "lists";
    });
    void updater.boot();
  });

  $effect(() => {
    if (!running) {
      return;
    }
    const timer = setInterval(() => (clockNow.value = Date.now()), 1000);
    return () => clearInterval(timer);
  });

  $effect(() => {
    void updater.status.log.length;
    const element = log.element;
    if (element) {
      element.scrollTop = element.scrollHeight;
    }
  });

  $effect(() =>
    keys.push(
      () => ({
        u: () => run("update"),
      }),
      PRIORITY.view,
    ),
  );
</script>

<div class="library">
  <Window title="Library" foot={facts ? `${count.format(facts.tracks)} tracks` : ""}>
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
      <p class="hint">Reading the library…</p>
    {/if}
    <p class="hint">
      rekordbox reads the library from ~/.crate-sort/rekordbox.xml. Point it there once under Preferences ›
      Advanced › Database.
    </p>
  </Window>

  <Window title="Update" focused>
    <p class="intro">
      Turns your music folders into crates and a rekordbox library. Each track is looked up and analysed once,
      so later updates only do what's new.
    </p>
    <div class="label" id="steps-label">Steps</div>
    <div class="steps" role="group" aria-labelledby="steps-label">
      {#each STEPS as step (step.name)}
        {@const now = live[step.name]}
        <div class="step">
          <Choice
            kind="check"
            label={step.label}
            checked={updater.chosen[step.name]}
            disabled={running}
            onchange={() => (updater.chosen[step.name] = !updater.chosen[step.name])}
          />
          <span class="about">{step.about}</span>
        </div>
        {#if now}
          {@const look = GLYPHS[now.state]}
          <div class="progress">
            <span class={look.colour} aria-hidden="true">{look.glyph}</span>
            <span class="visually-hidden">{step.label} {now.state}:</span>
            {#if now.state === "running"}
              <span class="bar" aria-hidden="true">
                <span class="lit">{"■".repeat(litCells(share(now), BAR))}</span><span class="unlit">
                  {"■".repeat(BAR - litCells(share(now), BAR))}
                </span>
              </span>
              <span class="pct">{Math.round(share(now) * 100)}%</span>
            {/if}
            <span class="line">{stepLine(now)}</span>
            <span class="time">{elapsed(now, clockNow.value)}</span>
          </div>
        {/if}
      {/each}
    </div>
    <div class="buttons">
      <Button
        label="&Update the library"
        primary
        disabled={running || !updater.steps.length}
        onclick={() => run("update")}
      />
      <Button label=" Stop " disabled={!running} onclick={() => run("stop")} />
    </div>
    {#if updater.problem}
      <p class="problem" role="alert">{updater.problem}</p>
    {/if}
    {#if updater.status.error && !running}
      <p class="problem">{updater.status.error}</p>
    {/if}
    {#if updater.status.log.length}
      <div class="label">Output</div>
      <div class="log scroll" role="log" aria-label="Output" tabindex="-1" bind:this={log.element}>
        {#each updater.status.log as line, index (index)}
          <div>{line}</div>
        {/each}
      </div>
    {/if}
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
    margin: 0;
  }

  .intro {
    margin: 8px 0 16px;
    max-width: 80ch;
  }

  .label {
    color: var(--yellow);
  }

  .steps {
    display: grid;
    grid-template-columns: 14ch minmax(0, 1fr);
    padding: 0 0 8px 2ch;
  }

  .step {
    display: contents;
  }

  .about {
    color: var(--cyan);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .progress {
    grid-column: 1 / -1;
    display: flex;
    gap: 1ch;
    padding-left: 4ch;
    white-space: pre;
    overflow: hidden;
  }

  .lit {
    color: var(--lcyan);
  }

  .unlit {
    color: var(--lblue);
  }

  .pct {
    color: var(--white);
    min-width: 4ch;
    text-align: right;
  }

  .line {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .time {
    color: var(--cyan);
  }

  .off {
    color: var(--lblue);
  }

  .buttons {
    display: flex;
    gap: 3ch;
    padding: 8px 0 16px;
  }

  .problem {
    color: var(--yellow);
    margin: 0 0 8px;
  }

  .log {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    color: var(--grey);
    background: var(--black);
    padding: 0 1ch;
    margin-top: 4px;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
</style>
