<script lang="ts">
  import { clock, groupBy, stamp } from "../lib/format";
  import { checkOf, handover, mixLength } from "../lib/mixes.svelte";
  import { mixTrackAt } from "../lib/player.svelte";
  import { scrub } from "../lib/scrub";
  import type { MixDocument, Transition } from "../lib/types";

  type Props = { mix: MixDocument; time: number | null; onseek?: (seconds: number) => void };

  const CELL = 8;
  const STEPS = [300, 600, 900, 1800, 3600, 7200];

  const { mix, time, onseek }: Props = $props();
  const box = $state<{ element: HTMLElement | null; cells: number }>({ element: null, cells: 96 });
  const total = $derived(mixLength(mix));
  const perCell = $derived(total / box.cells);
  const playing = $derived(time === null ? -1 : mixTrackAt(mix, time));
  const runs = $derived(
    groupBy(
      Array.from({ length: box.cells }, (_, cell) => ({
        index: Math.max(0, mixTrackAt(mix, (cell + 0.5) * perCell)),
        blend: blends(cell * perCell, (cell + 1) * perCell),
      })),
      (cell) => String(cell.index),
    ),
  );
  const step = $derived(STEPS.find((seconds) => total / seconds <= 8) ?? 14400);
  const ticks = $derived(
    Array.from({ length: Math.floor(total / step) + 1 }, (_, index) => index * step).filter(
      (seconds) => cellOf(seconds) + stamp(seconds).length <= box.cells,
    ),
  );

  function blends(from: number, to: number): boolean {
    return mix.transitions.some(
      (transition) => transition.end > transition.origin && transition.origin < to && transition.end > from,
    );
  }

  function trackTitle(index: number): string {
    const track = mix.tracks[index];
    if (!track) {
      return "";
    }
    const name = [track.artist, track.title].filter(Boolean).join(" — ");
    return `${index + 1}. ${name}\n${stamp(track.enters)} – ${stamp(track.leaves)}`;
  }

  function markTitle(transition: Transition, index: number): string {
    const check = checkOf(mix, index);
    return [
      `${mix.tracks[index]?.title ?? "?"} → ${mix.tracks[index + 1]?.title ?? "?"}`,
      check ? handover(transition) : `${handover(transition)} · not checked`,
      `${stamp(transition.origin)} – ${stamp(transition.end)}`,
      ...(check?.notes ?? []),
      ...transition.reasons,
    ].join("\n");
  }

  function cellOf(seconds: number): number {
    return Math.min(box.cells - 1, Math.max(0, Math.floor(seconds / perCell)));
  }

  function nudge(event: KeyboardEvent): void {
    const steps: Record<string, number> = { ArrowLeft: -30, ArrowRight: 30 };
    const offset = steps[event.key];
    if (offset !== undefined && time !== null) {
      event.preventDefault();
      event.stopPropagation();
      onseek?.(time + offset);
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

{#snippet rows()}
  <div class="marks" aria-hidden="true">
    {#each mix.transitions as transition, index (transition.index)}
      {@const check = checkOf(mix, index)}
      <span
        class="mark"
        class:unchecked={!check}
        class:noted={check?.notes.length}
        style:left="{cellOf(transition.swap) * CELL}px"
        title={markTitle(transition, index)}
      >
        ▼
      </span>
    {/each}
  </div>
  <div class="segments" aria-hidden="true">
    {#each runs as [key, cells] (key)}
      {@const index = Number(key)}
      <span
        class="segment"
        class:alt={index % 2 === 1}
        class:now={index === playing}
        title={trackTitle(index)}
      >
        {cells.map((cell) => (cell.blend ? "▒" : "█")).join("")}
      </span>
    {/each}
    {#if time !== null}
      <span class="playhead" style:left="{cellOf(time) * CELL}px">█</span>
    {/if}
  </div>
  <div class="ruler" aria-hidden="true">
    {#each ticks as seconds (seconds)}
      <span style:left="{cellOf(seconds) * CELL}px">{stamp(seconds)}</span>
    {/each}
  </div>
{/snippet}

{#if onseek}
  <div
    class="timeline seekable"
    role="slider"
    tabindex="0"
    aria-label="Mix timeline"
    aria-valuemin={0}
    aria-valuemax={Math.round(total)}
    aria-valuenow={Math.round(time ?? 0)}
    aria-valuetext={clock(time ?? 0)}
    bind:this={box.element}
    {@attach scrub((at) => onseek(at * total))}
    onkeydown={nudge}
  >
    {@render rows()}
  </div>
{:else}
  <div class="timeline" role="img" aria-label="Mix timeline" bind:this={box.element}>
    {@render rows()}
  </div>
{/if}

<style>
  .timeline {
    display: grid;
    grid-template-rows: 16px 16px 16px;
    overflow: hidden;
  }

  .seekable {
    cursor: pointer;
    touch-action: none;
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

  .mark {
    color: var(--white);
  }

  .unchecked {
    color: var(--grey);
  }

  .noted {
    color: var(--cyan);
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
