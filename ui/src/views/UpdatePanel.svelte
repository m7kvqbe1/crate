<script lang="ts">
  import type { Snippet } from "svelte";
  import Button from "../components/Button.svelte";
  import Choice from "../components/Choice.svelte";
  import { run } from "../lib/actions";
  import { litCells } from "../lib/format";
  import { elapsed, stepLine, STEPS, updater } from "../lib/pipeline.svelte";
  import type { PipelineStep, StepName, StepState } from "../lib/types";

  type Props = {
    choosable: boolean;
    start: string;
    ready?: boolean;
    onstart?: () => void;
    children?: Snippet;
  };

  const BAR = 24;
  const GLYPHS: Record<StepState, { glyph: string; colour: string }> = {
    waiting: { glyph: "·", colour: "off" },
    running: { glyph: "►", colour: "yellow" },
    done: { glyph: "√", colour: "lgreen" },
    failed: { glyph: "!", colour: "lred" },
    skipped: { glyph: "-", colour: "off" },
    stopped: { glyph: "■", colour: "yellow" },
  };

  const { choosable, start, ready = true, onstart = () => run("update"), children }: Props = $props();
  const clockNow = $state({ value: Date.now() });
  const log = $state<{ element: HTMLElement | null }>({ element: null });
  const running = $derived(updater.running);
  const live = $derived<Partial<Record<StepName, PipelineStep>>>(
    Object.fromEntries(updater.status.steps.map((step) => [step.name, step])),
  );
  const shown = $derived(
    choosable ? STEPS : STEPS.filter((step) => updater.chosen[step.name] || live[step.name]),
  );

  function share(step: PipelineStep): number {
    return Math.max(0, Math.min(1, step.share ?? 0));
  }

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
</script>

<div class="steps" role="group" aria-label="Steps">
  {#each shown as step (step.name)}
    {@const now = live[step.name]}
    <div class="step">
      {#if choosable}
        <Choice
          kind="check"
          label={step.label}
          checked={updater.chosen[step.name]}
          disabled={running}
          onchange={() => updater.toggle(step.name)}
        />
      {:else}
        <span class="name">{step.label}</span>
      {/if}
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
        <span class="line" class:settled={now.state !== "running"}>{stepLine(now)}</span>
        <span class="time">{elapsed(now, clockNow.value)}</span>
      </div>
    {/if}
  {/each}
</div>
<div class="buttons">
  <Button label={start} primary disabled={running || !ready || !updater.steps.length} onclick={onstart} />
  <Button label=" Stop " disabled={!running} onclick={() => run("stop")} />
</div>
{@render children?.()}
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

<style>
  .label {
    color: var(--yellow);
  }

  .steps {
    display: grid;
    grid-template-columns: 14ch minmax(0, 1fr);
    column-gap: 1ch;
    padding: 0 0 8px 2ch;
  }

  .step {
    display: contents;
  }

  .name {
    color: var(--white);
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
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .line.settled {
    white-space: pre-wrap;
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
    max-height: var(--log-height, none);
    overflow-y: auto;
    overflow-x: hidden;
    color: var(--grey);
    background: var(--black);
    padding: 0 1ch;
    margin-top: 4px;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
</style>
