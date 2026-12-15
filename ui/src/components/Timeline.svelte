<script lang="ts">
  import { clock, groupBy, VERDICT_COLOUR } from "../lib/format";
  import { mixLength } from "../lib/mixes.svelte";
  import { mixTrackAt } from "../lib/player.svelte";
  import type { Check, MixDocument } from "../lib/types";

  type Props = { mix: MixDocument; time: number | null; onseek: (seconds: number) => void };

  const CELL = 8;
  const STEPS = [300, 600, 900, 1800, 3600, 7200];

  const { mix, time, onseek }: Props = $props();
  const box = $state<{ element: HTMLElement | null; cells: number }>({ element: null, cells: 96 });
  const total = $derived(mixLength(mix));
  const perCell = $derived(total / box.cells);
  const playing = $derived(time === null ? -1 : mixTrackAt(mix, time));
  const runs = $derived(
    groupBy(
      Array.from({ length: box.cells }, (_, cell) => Math.max(0, mixTrackAt(mix, (cell + 0.5) * perCell))),
      (index) => String(index),
    ),
  );
  const step = $derived(STEPS.find((seconds) => total / seconds <= 8) ?? 14400);
  const ticks = $derived(
    Array.from({ length: Math.floor(total / step) + 1 }, (_, index) => index * step).filter(
      (seconds) => cellOf(seconds) + clock(seconds).length <= box.cells,
    ),
  );

  function checkOf(index: number): Check | null {
    return mix.transitions[index]?.check ?? mix.report?.transitions[index] ?? null;
  }

  function cellOf(seconds: number): number {
    return Math.min(box.cells - 1, Math.max(0, Math.floor(seconds / perCell)));
  }

  function seek(event: MouseEvent): void {
    const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
    onseek(((event.clientX - rect.left) / rect.width) * total);
  }

  function nudge(event: KeyboardEvent): void {
    const steps: Record<string, number> = { ArrowLeft: -30, ArrowRight: 30 };
    const offset = steps[event.key];
    if (offset !== undefined && time !== null) {
      event.preventDefault();
      event.stopPropagation();
      onseek(time + offset);
    }
  }

  $effect(() => {
    const element = box.element;
    if (!element) {
      return;
    }
    const observer = new ResizeObserver(() => {
      box.cells = Math.max(16, Math.floor(element.clientWidth / CELL));
    });
    observer.observe(element);
    return () => observer.disconnect();
  });
</script>

<div
  class="timeline"
  role="slider"
  tabindex="0"
  aria-label="Mix timeline"
  aria-valuemin={0}
  aria-valuemax={Math.round(total)}
  aria-valuenow={Math.round(time ?? 0)}
  aria-valuetext={clock(time ?? 0)}
  bind:this={box.element}
  onclick={seek}
  onkeydown={nudge}
>
  <div class="marks" aria-hidden="true">
    {#each mix.transitions as transition, index (transition.index)}
      {@const verdict = checkOf(index)?.verdict}
      <span
        class="mark {verdict ? VERDICT_COLOUR[verdict] : 'unchecked'}"
        style:left="{cellOf(transition.swap) * CELL}px"
      >
        ▼
      </span>
    {/each}
  </div>
  <div class="segments" aria-hidden="true">
    {#each runs as [key, cells], order (order)}
      {@const index = Number(key)}
      <span class="segment" class:alt={index % 2 === 1} class:now={index === playing}>
        {"█".repeat(cells.length)}
      </span>
    {/each}
    {#if time !== null}
      <span class="playhead" style:left="{cellOf(time) * CELL}px">█</span>
    {/if}
  </div>
  <div class="ruler" aria-hidden="true">
    {#each ticks as seconds (seconds)}
      <span style:left="{cellOf(seconds) * CELL}px">{clock(seconds)}</span>
    {/each}
  </div>
</div>

<style>
  .timeline {
    display: grid;
    grid-template-rows: 16px 16px 16px;
    cursor: pointer;
    overflow: hidden;
  }

  .marks,
  .segments,
  .ruler {
    position: relative;
    white-space: pre;
    height: 16px;
  }

  .segments {
    display: flex;
    white-space: normal;
  }

  .segment {
    white-space: pre;
  }

  .marks span,
  .ruler span,
  .playhead {
    position: absolute;
    top: 0;
  }

  .unchecked {
    color: var(--grey);
  }

  .segment {
    color: var(--cyan);
  }

  .segment.alt {
    color: var(--lblue);
  }

  .segment.now {
    color: var(--yellow);
  }

  .playhead {
    color: var(--white);
  }

  .ruler {
    color: var(--cyan);
  }

  .timeline:focus-visible .playhead {
    color: var(--lred);
  }
</style>
