<script lang="ts">
  import KeyText from "../components/KeyText.svelte";
  import { tick } from "svelte";
  import Button from "../components/Button.svelte";
  import Choice from "../components/Choice.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { lengthLabel, trackLabel } from "../lib/format";
  import { literal } from "../lib/hotkey";
  import type { KeyMap } from "../lib/keys";
  import {
    ARCS,
    clampMinutes,
    defaultName,
    jobLine,
    jobShare,
    LOUDNESS,
    mixes,
    MINUTES,
    type MixedRun,
  } from "../lib/mixes.svelte";
  import { store } from "../lib/store.svelte";

  type Props = { run?: MixedRun; onclose: () => void };

  const { run, onclose }: Props = $props();
  const search = $state({ query: "" });
  const named = $state({ run: "" });
  mixes.offerFamilies();
  const form = mixes.form;
  const picks = $derived.by(() => {
    const words = search.query.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) {
      return [];
    }
    return Object.entries(store.tracks)
      .filter(([path, track]) =>
        words.every((word) => `${track.artist} ${track.title} ${path}`.toLowerCase().includes(word)),
      )
      .slice(0, 8);
  });
  const start = $derived(form.start ? store.tracks[form.start] : undefined);
  const opener = $derived(
    [
      trackLabel(start, form.start ?? ""),
      ...(start ? [`${start.bpm.toFixed(1)} BPM`, start.key ?? "?"] : []),
    ].join(" · "),
  );
  const running = $derived(mixes.job.state === "running");

  function nudgeMinutes(offset: number): void {
    form.minutes = clampMinutes(form.minutes + offset);
  }

  async function choose(path: string | null): Promise<void> {
    mixes.pickStart(path);
    search.query = "";
    await tick();
    document.getElementById(path ? "mix-unpick" : "mix-start")?.focus();
  }

  function movePick(offset: number): void {
    const items = [...document.querySelectorAll<HTMLElement>("#mix-start, .pick")];
    const index = items.indexOf(document.activeElement as HTMLElement);
    items[Math.max(0, Math.min(items.length - 1, index + offset))]?.focus();
  }

  function pickFirst(): void {
    const first = picks[0];
    if (first) {
      void choose(first[0]);
    }
  }

  function pickerKeys(): KeyMap {
    const active = document.activeElement;
    if (!active?.closest(".picker")) {
      return {};
    }
    return {
      ArrowDown: () => movePick(1),
      ArrowUp: () => movePick(-1),
      ...(active.id === "mix-start" && search.query.trim() ? { Enter: pickFirst } : {}),
      ...(search.query ? { Escape: () => (search.query = "") } : {}),
    };
  }

  async function make(): Promise<void> {
    if (running) {
      return;
    }
    if (await (run ? mixes.makeFromRun(run, named.run) : mixes.makeFromForm())) {
      onclose();
    }
  }

  async function prepare(): Promise<void> {
    if (!running && (await mixes.prepare(form.family))) {
      onclose();
    }
  }

  function nameOf(): string {
    return run ? named.run : form.name;
  }

  function rename(value: string): void {
    if (run) {
      named.run = value;
      return;
    }
    form.name = value;
  }

  function lengthKeys(): KeyMap {
    return run
      ? {}
      : {
          "+": () => nudgeMinutes(MINUTES.step),
          "-": () => nudgeMinutes(-MINUTES.step),
        };
  }
</script>

<Dialog
  title="Make a mix"
  width={66}
  onconfirm={() => void make()}
  oncancel={onclose}
  extraKeys={() => ({
    ...lengthKeys(),
    ...pickerKeys(),
  })}
>
  {#if run}
    <div class="label">From the run</div>
    <div class="opts">{run.name}, in its own order</div>
  {:else}
    <div class="columns">
      <div>
        <div class="label" id="family-label"><u>F</u>amily</div>
        <div class="opts" role="radiogroup" aria-labelledby="family-label">
          {#each store.families as family (family)}
            <Choice
              kind="radio"
              name="family"
              label={family}
              checked={form.family === family}
              onchange={() => (form.family = family)}
            />
          {:else}
            <div class="hint">No dance family has enough tracks to mix yet.</div>
          {/each}
        </div>
      </div>
      <div>
        <div class="label" id="length-label"><u>L</u>ength</div>
        <div class="spinner" role="group" aria-labelledby="length-label">
          <button
            type="button"
            class="spin"
            aria-label="Shorter"
            disabled={form.minutes <= MINUTES.min}
            onclick={() => nudgeMinutes(-MINUTES.step)}
          >
            ◄
          </button>
          <output class="minutes" aria-live="polite">{lengthLabel(form.minutes)}</output>
          <button
            type="button"
            class="spin"
            aria-label="Longer"
            disabled={form.minutes >= MINUTES.max}
            onclick={() => nudgeMinutes(MINUTES.step)}
          >
            ►
          </button>
        </div>
      </div>
    </div>
  {/if}
  <div class="label" id="arc-label"><u>A</u>rc</div>
  <div class="opts" role="radiogroup" aria-labelledby="arc-label">
    {#each ARCS as [arc, label] (arc)}
      <Choice kind="radio" name="arc" {label} checked={form.arc === arc} onchange={() => (form.arc = arc)} />
    {/each}
  </div>
  {#if !run}
    <label class="label" for="mix-start"><u>S</u>tart with</label>
    {#if form.start}
      <div class="chosen">
        <span>{opener}</span>
        <button
          id="mix-unpick"
          type="button"
          class="unpick"
          aria-label="Let the arc choose the opener"
          onclick={() => void choose(null)}
        >
          ✕
        </button>
      </div>
    {:else}
      <div class="picker">
        <input
          id="mix-start"
          class="field"
          type="search"
          aria-label="Search the library for an opener"
          placeholder="Optional: search for an opener…"
          bind:value={search.query}
          spellcheck="false"
          autocomplete="off"
        />
        {#if picks.length}
          <div class="picks" role="listbox" aria-label="Openers">
            {#each picks as [path, track] (path)}
              <button
                type="button"
                class="pick"
                role="option"
                aria-selected="false"
                onclick={() => void choose(path)}
              >
                <span class="ar">{track.artist}</span> — {track.title}
                <span class="facts">
                  {track.bpm.toFixed(1)} BPM · {track.key ?? "?"}{track.family ? ` · ${track.family}` : ""} · {track.folder}
                </span>
              </button>
            {/each}
          </div>
        {/if}
        {#if search.query.trim() && !picks.length}
          <div class="picks none" role="status">
            <KeyText text="No tracks match. [Esc] clears the search." />
          </div>
        {/if}
      </div>
    {/if}
  {/if}
  <div class="row-fields">
    <label class="label" for="mix-name"><u>N</u>ame</label>
    <input
      id="mix-name"
      class="field"
      bind:value={nameOf, rename}
      placeholder={run?.name ?? defaultName(form)}
      spellcheck="false"
      autocomplete="off"
    />
    <label class="label" for="mix-seed">S<u>e</u>ed</label>
    <input id="mix-seed" class="field seed" type="number" min="0" step="1" bind:value={form.seed} />
  </div>
  <div class="hint">A new seed gives a different mix.</div>
  <div class="opts">
    <Choice
      kind="check"
      label="Quick preview: faster, lower-quality time-stretch"
      checked={form.preview}
      onchange={() => (form.preview = !form.preview)}
    />
    <Choice
      kind="check"
      label="Plan only: tracklist and transitions, no audio"
      checked={form.planOnly}
      onchange={() => (form.planOnly = !form.planOnly)}
    />
    <Choice
      kind="check"
      label="Take a vocal out where two vocals would clash"
      checked={form.stems}
      onchange={() => (form.stems = !form.stems)}
    />
    {#if !run}
      <Choice
        kind="check"
        label="Save the tracklist as a run on the Runs tab"
        checked={form.saveRun}
        onchange={() => (form.saveRun = !form.saveRun)}
      />
    {/if}
  </div>
  <div class="row-fields loudness">
    <label class="label" for="mix-loudness">L<u>o</u>udness</label>
    <input
      id="mix-loudness"
      class="field seed"
      type="number"
      min={LOUDNESS.min}
      max={LOUDNESS.max}
      step="0.5"
      bind:value={form.loudness}
    />
    <span class="unit">LUFS, from −24 to −6</span>
  </div>
  {#if mixes.problem}
    <div class="error" role="alert">{mixes.problem}</div>
  {/if}
  {#if running}
    <div class="busy">
      <span role="status">{jobLine(mixes.job, mixes.making || "a mix")}</span>{` · ${jobShare(mixes.job)}`}.
      One mix at a time.
    </div>
  {/if}
  {#snippet buttons()}
    <Button label=" Make the mix " primary disabled={running} onclick={() => void make()} />
    {#if !run}
      <Button
        label={` Prepare ${literal(form.family)} `}
        title="Analyse this family now so its mixes start sooner"
        disabled={running}
        onclick={() => void prepare()}
      />
    {/if}
    <Button label=" Cancel " onclick={onclose} />
  {/snippet}
</Dialog>

<style>
  .columns {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0 4ch;
  }

  .opts {
    padding: 0 2ch;
  }

  .spinner {
    display: flex;
    gap: 1ch;
    padding: 0 2ch;
    white-space: pre;
  }

  .spin {
    color: var(--blue);
  }

  .spin:disabled {
    color: var(--dgrey);
    cursor: default;
  }

  .minutes {
    color: var(--white);
    min-width: 10ch;
    text-align: center;
  }

  .chosen {
    display: flex;
    gap: 2ch;
    padding: 0 2ch;
    color: var(--black);
  }

  .unpick {
    color: var(--blue);
    padding: 0 1ch;
  }

  .unpick:hover,
  .unpick:focus-visible,
  .spin:enabled:hover,
  .spin:focus-visible {
    background: var(--cyan);
    color: var(--black);
  }

  .picks {
    display: grid;
    background: var(--blue);
    color: var(--grey);
  }

  .pick,
  .none {
    padding: 0 1ch;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .pick:hover,
  .pick:focus-visible {
    background: var(--cyan);
    color: var(--black);
  }

  .ar {
    color: var(--white);
  }

  .facts {
    color: var(--cyan);
  }

  .row-fields {
    display: grid;
    grid-template-columns: auto 1fr auto 10ch;
    gap: 0 2ch;
    align-items: center;
    padding-top: 8px;
  }

  .seed {
    text-align: right;
  }

  .loudness {
    grid-template-columns: auto 10ch 1fr;
  }

  .unit {
    color: var(--dgrey);
  }

  .hint {
    color: var(--dgrey);
    padding: 0 0 8px;
    text-align: right;
  }

  .busy {
    padding-top: 8px;
  }
</style>
