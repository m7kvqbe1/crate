<script lang="ts">
  import KeyText from "../components/KeyText.svelte";
  import Button from "../components/Button.svelte";
  import ScrollBar from "../components/ScrollBar.svelte";
  import Window from "../components/Window.svelte";
  import { STYLE_SOURCES, styleTags, trackHover, trackLabel } from "../lib/format";
  import { keys, PRIORITY } from "../lib/keys";
  import { player } from "../lib/session.svelte";
  import { store, type Next } from "../lib/store.svelte";

  type Props = { next: Next };

  const SPINNER = ["▖", "▘", "▝", "▗"];

  const { next }: Props = $props();
  const scroller = $state<{ value: HTMLElement | null }>({ value: null });
  const spin = $state({ frame: 0 });
  const current = $derived(next.trail.at(-1) ?? "");
  const currentTrack = $derived(store.tracks[current]);
  const suggestions = $derived(next.suggestions ?? []);
  const queue = $derived(suggestions.map((item) => item.path));
  const chosen = $derived(suggestions[next.cursor]);
  const chosenTrack = $derived(chosen ? store.tracks[chosen.path] : undefined);
  const styles = $derived(chosenTrack ? styleTags(chosenTrack) : []);
  const from = $derived(next.extending?.from ?? 1);
  const runName = $derived(store.runs.find((run) => run.id === next.extending?.id)?.name ?? "Your run");
  const shown = $derived(next.trail.slice(from - 1));
  const hint = $derived.by(() => {
    if (next.extending) {
      return `Picks go in after track ${from}. [→] adds, [←] takes off, [S] saves to the run.`;
    }
    return next.trail.length > 1
      ? "Within ±6% pitch and a compatible key. [→] adds, [←] takes off, [S] saves the run."
      : "Within ±6% pitch and a compatible key. [→] adds the highlighted track to your run.";
  });

  function move(index: number): void {
    if (store.next) {
      store.next.cursor = Math.max(0, Math.min(suggestions.length - 1, index));
    }
  }

  function play(index: number): void {
    const item = suggestions[index];
    if (item) {
      move(index);
      player.playTrack(item.path, queue);
    }
  }

  function follow(): void {
    if (chosen) {
      void store.follow(chosen.path);
    }
  }

  function back(): void {
    if (store.picked > 0) {
      void store.back();
    }
  }

  function close(): void {
    store.closeNext();
  }

  function save(): void {
    if (store.picked < 1) {
      return;
    }
    if (next.extending) {
      void store.addTrailToRun();
      return;
    }
    store.dialog = { kind: "save-run" };
  }

  function stepTitle(path: string, index: number): string {
    const label = trackLabel(store.tracks[path], path);
    return index < next.trail.length - 1 ? `Back to ${label}` : label;
  }

  $effect(() => {
    if (next.suggestions !== null) {
      return;
    }
    const timer = setInterval(() => {
      spin.frame = (spin.frame + 1) % SPINNER.length;
    }, 150);
    return () => clearInterval(timer);
  });

  $effect(() => {
    scroller.value?.querySelector(`[data-index="${next.cursor}"]`)?.scrollIntoView({ block: "nearest" });
  });

  $effect(() => {
    scroller.value?.focus({ preventScroll: true });
    return keys.push(
      () => ({
        ArrowDown: () => move(next.cursor + 1),
        ArrowUp: () => move(next.cursor - 1),
        PageDown: () => move(next.cursor + 8),
        PageUp: () => move(next.cursor - 8),
        Home: () => move(0),
        End: () => move(suggestions.length - 1),
        Enter: () => play(next.cursor),
        ArrowRight: follow,
        a: follow,
        f: follow,
        ArrowLeft: back,
        Backspace: back,
        b: back,
        t: back,
        s: save,
        Escape: close,
        Tab: () => scroller.value?.focus(),
        "Shift+Tab": () => scroller.value?.focus(),
      }),
      PRIORITY.panel,
    );
  });
</script>

<Window
  title="What goes next"
  foot={suggestions.length ? `${next.cursor + 1} / ${suggestions.length}` : ""}
  focused
  class="next-window"
>
  <div class="trail" aria-label="Your run so far">
    <span class="trail-label">{runName}:</span>
    {#each shown as path, offset (`${offset}:${path}`)}
      {@const index = from - 1 + offset}
      <span class="hop">
        <button
          type="button"
          class="step"
          class:here={index === next.trail.length - 1}
          title={stepTitle(path, index)}
          onclick={() => void store.explore(next.trail.slice(0, index + 1))}
        >
          <b>{index + 1}</b>
          {store.tracks[path]?.title ?? "?"}
        </button>{#if index < next.trail.length - 1}<span class="arrow">►</span>{/if}
      </span>
    {/each}
    {#if next.extending?.after.length}
      <span class="arrow">►</span><span class="rest">then {next.extending.after.length} more</span>
    {/if}
  </div>
  <div class="after">
    After <span class="ar">{currentTrack?.artist ?? ""}</span> — {currentTrack?.title ?? ""}
    <span class="facts">· {currentTrack?.bpm.toFixed(1) ?? "?"} BPM · {currentTrack?.key ?? "?"}</span>
  </div>
  <div class="hint">
    <KeyText text={hint} />
  </div>
  <div class="rule"></div>
  <div class="grid header" aria-hidden="true">
    <span class="th r">#</span>
    <span class="th"></span>
    <span class="th">Artist</span>
    <span class="th">Title</span>
    <span class="th r">BPM</span>
    <span class="th">Key</span>
    <span class="th r">Score</span>
    <span class="th r">Alike</span>
    <span class="th">Key move</span>
    <span class="th">Tempo</span>
    <span class="th">Energy</span>
  </div>
  <div
    class="scroll grid rows"
    role="listbox"
    tabindex="0"
    aria-label="Suggestions"
    aria-activedescendant={chosen ? `next-${next.cursor}` : undefined}
    aria-busy={next.suggestions === null}
    bind:this={scroller.value}
  >
    {#if next.suggestions === null}
      <div class="empty">{SPINNER[spin.frame]} Listening through the library…</div>
    {:else}
      {#each suggestions as item, index (item.path)}
        {@const track = store.tracks[item.path]}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <div
          id="next-{index}"
          class="row"
          class:sel={index === next.cursor}
          role="option"
          aria-selected={index === next.cursor}
          aria-label={track ? `${track.artist} — ${track.title}` : item.path}
          title={trackHover(track, item.path)}
          tabindex="-1"
          data-index={index}
          onclick={() => move(index)}
          ondblclick={() => play(index)}
        >
          <span class="n">{String(index + 1).padStart(3, "0")}</span>
          <button
            type="button"
            class="mk"
            class:playing={player.path === item.path}
            tabindex="-1"
            aria-label={player.isPlaying(item.path) ? "Pause" : "Play"}
            onclick={(event) => {
              event.stopPropagation();
              play(index);
            }}
          >
            {player.path === item.path ? (player.paused ? "♪" : "♫") : ""}
          </button>
          <span class="ar">{track?.artist ?? ""}</span>
          <span class="ti">{track?.title ?? item.path}</span>
          <span class="bp">{track?.bpm.toFixed(1) ?? ""}</span>
          <span class="ky">{track?.key ?? ""}</span>
          <span class="sc">{item.score.toFixed(2)}</span>
          <span class="al">{Math.round(item.sound * 100)}%</span>
          <span class="mv">{item.key}</span>
          <span class="tp">{item.tempo}</span>
          <span class="en">{item.energy}</span>
        </div>
      {:else}
        <div class="empty">{next.error ?? "Nothing mixable found for this one."}</div>
      {/each}
    {/if}
  </div>
  <ScrollBar target={scroller.value} rows={suggestions.length} />
  <div class="status" aria-live="polite">
    {#if chosenTrack}
      <span class="k">Folder</span> <span class="v">{chosenTrack.folder}</span>
      {#if styles.length}<span class="k">Styles</span>
        <span class="v">
          {#each styles as tag, tagIndex (tagIndex)}
            <span class="tag" class:listed={tag.source !== "heard"} title={STYLE_SOURCES[tag.source]}>
              {tag.name}
            </span>
          {/each}
        </span>{/if}
      {#if chosenTrack.family}<span class="k">Family</span> <span class="v">{chosenTrack.family}</span>{/if}
    {/if}
  </div>
  <div class="buttons">
    <Button label="&Add to run ►" onclick={follow} disabled={!chosen} />
    <Button label="◄ &Take off" onclick={back} disabled={store.picked < 1} />
    <Button
      label={next.extending ? "&Save to run" : "&Save run…"}
      onclick={save}
      disabled={store.picked < 1}
    />
    <Button label="Close" onclick={close} />
  </div>
</Window>

<style>
  :global(.next-window) {
    grid-column: 2;
    grid-row: 1;
    z-index: 5;
    margin: 32px 0 16px 10ch;
    box-shadow: 16px 16px 0 rgba(0, 0, 0, 0.6);
  }

  @media (width < 1200px) {
    :global(.next-window) {
      grid-column: 1 / -1;
      margin-left: 24ch;
    }
  }

  .trail {
    display: flex;
    flex-wrap: wrap;
    padding-top: 8px;
  }

  .trail-label {
    color: var(--yellow);
    padding-right: 1ch;
  }

  .hop {
    display: flex;
  }

  .rest {
    color: var(--cyan);
  }

  .step {
    max-width: 24ch;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .step b {
    color: var(--white);
  }

  .step.here {
    color: var(--yellow);
  }

  .step:hover {
    background: var(--cyan);
    color: var(--black);
  }

  .step:hover b {
    color: var(--black);
  }

  .arrow {
    color: var(--cyan);
    padding: 0 1ch;
  }

  .after {
    padding-top: 8px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .ar {
    color: var(--white);
  }

  .facts,
  .hint {
    color: var(--cyan);
  }

  .hint {
    padding-top: 8px;
  }

  .rule {
    border-top: 1px solid var(--lcyan);
    margin: 8px -1ch 0;
  }

  .grid {
    display: grid;
    grid-template-columns:
      5ch 2ch minmax(8ch, 3fr) minmax(8ch, 4fr) 6ch 4ch 6ch 6ch minmax(4ch, 2fr) minmax(4ch, 2fr)
      minmax(4ch, 7ch);
    margin: 0 -1ch;
  }

  .rows {
    grid-auto-rows: 16px;
    align-content: start;
  }

  .th {
    color: var(--yellow);
    white-space: pre;
    overflow: hidden;
    text-overflow: ellipsis;
    padding: 8px 1ch 8px 0;
  }

  .r,
  .bp,
  .sc,
  .al {
    text-align: right;
  }

  .row {
    display: grid;
    grid-column: 1 / -1;
    grid-template-columns: subgrid;
  }

  .row > :global(*) {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    padding-right: 1ch;
  }

  .row > :global(:first-child) {
    padding-left: 1ch;
  }

  .n {
    color: var(--cyan);
  }

  .mk.playing {
    color: var(--yellow);
  }

  .row:hover .mk:empty::after {
    content: "►";
    color: var(--lcyan);
  }

  .bp,
  .sc {
    color: var(--white);
  }

  .ky {
    color: var(--lcyan);
  }

  .mv,
  .tp,
  .en {
    color: var(--cyan);
  }

  .row.sel {
    background: var(--cyan);
  }

  .row.sel > :global(*) {
    color: var(--black);
  }

  .row.sel .mk.playing {
    color: var(--white);
  }

  .status {
    min-height: 25px;
    white-space: pre;
    overflow: hidden;
    text-overflow: ellipsis;
    padding-top: 8px;
    margin: 0 -1ch;
    padding-left: 1ch;
    border-top: 1px solid var(--lcyan);
  }

  .k {
    color: var(--cyan);
  }

  .k:not(:first-child) {
    padding-left: 2ch;
  }

  .v {
    color: var(--white);
  }

  .tag {
    color: var(--cyan);
  }

  .tag + .tag::before {
    content: " · ";
    color: var(--cyan);
  }

  .listed {
    color: var(--white);
  }

  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 16px 3ch;
    padding: 16px 0 8px;
  }

  .empty {
    grid-column: 1 / -1;
    padding: 16px 1ch 0;
    color: var(--cyan);
    white-space: pre;
  }
</style>
