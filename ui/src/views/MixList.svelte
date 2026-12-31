<script lang="ts">
  import ScrollBar from "../components/ScrollBar.svelte";
  import Window from "../components/Window.svelte";
  import { dated, groupBy, monthOf } from "../lib/format";
  import { jobLine, jobShare, mixes, NEW_MIX } from "../lib/mixes.svelte";
  import { store } from "../lib/store.svelte";
  import type { JobState, MixJob, MixSummary } from "../lib/types";

  type Props = { visible: MixSummary[] };

  type Badge = { glyph: string; colour: string; title: string | undefined };

  const PLANNED: Badge = { glyph: "p", colour: "plan", title: "Planned only" };
  const CLIPPED: Badge = { glyph: "!", colour: "lred", title: "Peaks above −0.5 dBTP, so it may clip" };
  const RENDERED: Badge = { glyph: " ", colour: "", title: undefined };
  const JOB_MARKS: Partial<Record<JobState, (job: MixJob) => string>> = {
    running: jobShare,
    failed: () => "failed",
  };

  const { visible }: Props = $props();
  const scroller = $state<{ value: HTMLElement | null }>({ value: null });
  const focused = $derived(store.pane === "lists");
  const groups = $derived(groupBy(visible, (mix) => monthOf(mix.created)));
  const progress = $derived(JOB_MARKS[mixes.job.state]?.(mixes.job) ?? "");
  const failed = $derived(mixes.job.state === "failed");

  function minutes(mix: MixSummary): number {
    return Math.round((mix.seconds ?? 0) / 60);
  }

  function summary(mix: MixSummary): string {
    const facts = [dated(mix.created), `${minutes(mix)} min`, `${mix.tracks} tracks`].filter(Boolean);
    return `${mix.name}\n${facts.join(" · ")}`;
  }

  function badgeOf(mix: MixSummary): Badge {
    if (!mix.file) {
      return PLANNED;
    }
    return mix.clipped ? CLIPPED : RENDERED;
  }

  function choose(id: string): void {
    store.pane = "lists";
    void mixes.open(id);
  }

  $effect(() => {
    const items = scroller.value?.querySelectorAll<HTMLElement>("[data-id]") ?? [];
    [...items].find((item) => item.dataset.id === mixes.current)?.scrollIntoView({ block: "nearest" });
  });
</script>

<Window title="Mixes" foot="{visible.length} of {mixes.list.length}" {focused}>
  <div class="filter">
    <label for="filter">Filter:</label>
    <input
      id="filter"
      class="filter-input"
      bind:value={store.filter}
      spellcheck="false"
      autocomplete="off"
      onfocus={() => (store.pane = "lists")}
    />
  </div>
  <div
    class="scroll list-scroll"
    role="listbox"
    tabindex="0"
    aria-label="Mixes"
    aria-activedescendant="mix-{mixes.current}"
    bind:this={scroller.value}
    onfocus={() => (store.pane = "lists")}
  >
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <div
      id="mix-{NEW_MIX}"
      class="item make"
      class:on={mixes.current === NEW_MIX}
      role="option"
      aria-selected={mixes.current === NEW_MIX}
      tabindex="-1"
      data-id={NEW_MIX}
      title={failed ? jobLine(mixes.job, "") : undefined}
      onclick={() => choose(NEW_MIX)}
    >
      <span class="name">+ Make a mix</span>
      <span class="leader"></span>
      <span class="count" class:failed>{progress}</span>
    </div>
    {#each groups as [month, items] (month)}
      <div class="folder" role="presentation">■ {month}</div>
      {#each items as mix (mix.id)}
        {@const badge = badgeOf(mix)}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <div
          id="mix-{mix.id}"
          class="item"
          class:on={mix.id === mixes.current}
          role="option"
          aria-selected={mix.id === mixes.current}
          tabindex="-1"
          data-id={mix.id}
          title={summary(mix)}
          onclick={() => choose(mix.id)}
        >
          <span class="name">{mix.name}</span>
          {#if mix.id === mixes.fresh}<span class="fresh">new</span>{/if}
          <span class="leader"></span>
          {#if mix.created}<span class="when">{dated(mix.created)}</span>{/if}
          <span class="count">{minutes(mix)}m</span>
          <span class="badge {badge.colour}" title={badge.title}>{badge.glyph}</span>
        </div>
      {/each}
    {/each}
    {#if !mixes.list.length}
      <div class="empty">Mixes you make show up here, newest first.</div>
    {/if}
  </div>
  <ScrollBar target={scroller.value} rows={visible.length} />
</Window>

<style>
  .filter {
    display: flex;
    gap: 1ch;
    white-space: pre;
    padding: 0 1ch 8px;
    margin: 0 -1ch;
    border-bottom: 1px solid var(--lcyan);
  }

  .filter label {
    color: var(--yellow);
  }

  .filter-input {
    flex: 1;
    min-width: 0;
    color: var(--white);
    background: transparent;
    border: 0;
    outline: 0;
    padding: 0;
    caret-color: var(--yellow);
  }

  .folder {
    color: var(--yellow);
    padding: 16px 1ch 0;
    white-space: pre;
  }

  .list-scroll {
    margin: 0 -1ch;
  }

  .item {
    display: flex;
    white-space: pre;
    cursor: pointer;
    padding: 0 1ch;
  }

  .make {
    margin-top: 8px;
    color: var(--lcyan);
  }

  .name {
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .fresh {
    color: var(--yellow);
    padding-left: 1ch;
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

  .when {
    color: var(--cyan);
    padding-right: 1ch;
  }

  .count {
    color: var(--white);
  }

  .count.failed {
    color: var(--yellow);
  }

  .badge {
    padding-left: 1ch;
  }

  .plan {
    color: var(--grey);
  }

  .item.on {
    color: var(--yellow);
  }

  :global(.focus) .item.on {
    background: var(--cyan);
    color: var(--black);
  }

  :global(.focus) .item.on > span {
    color: var(--black);
  }

  :global(.focus) .item.on .leader {
    color: var(--blue);
  }

  .empty {
    padding: 16px 1ch 0;
    color: var(--cyan);
    white-space: normal;
  }
</style>
