<script lang="ts">
  import Button from "../components/Button.svelte";
  import Meter from "../components/Meter.svelte";
  import ScrollBar from "../components/ScrollBar.svelte";
  import Timeline from "../components/Timeline.svelte";
  import Window from "../components/Window.svelte";
  import { playOrPause, run } from "../lib/actions";
  import { mixFileUrl } from "../lib/api";
  import { dated, litCells, monthOf, signed, stamp, VERDICT_COLOUR } from "../lib/format";
  import {
    adjustments,
    checkOf,
    handover,
    jobLine,
    jobShare,
    mixes,
    mixLength,
    NEW_MIX,
  } from "../lib/mixes.svelte";
  import { player } from "../lib/session.svelte";
  import { store } from "../lib/store.svelte";
  import type { MixDocument } from "../lib/types";

  type Props = { onmake: () => void };

  const { onmake }: Props = $props();
  const scroller = $state<{ value: HTMLElement | null }>({ value: null });
  const focused = $derived(store.pane === "tracks");
  const mix = $derived(mixes.document);
  const playable = $derived(Boolean(mix?.file));
  const playingThis = $derived(mix !== null && player.mix?.id === mix.id);
  const facts = $derived(mix ? describe(mix) : "");
  const cursorTrack = $derived(mix?.tracks[mixes.cursor]);
  const running = $derived(mixes.job.state === "running");

  function describe(document: MixDocument): string {
    const report = document.report;
    const options = document.options;
    return [
      dated(document.created),
      `${Math.round(mixLength(document) / 60)} min`,
      `${document.tracks.length} tracks`,
      options.family,
      options.run && "from a saved run",
      options.arc && `${options.arc} arc`,
      report && `${signed(report.lufs)} LUFS`,
      report && `peak ${signed(report.peak_dbtp)} dBTP`,
    ]
      .filter(Boolean)
      .join(" · ");
  }

  function playFrom(seconds: number): void {
    if (mix) {
      player.playMix(mix, Math.max(0, seconds));
    }
  }

  function playTrack(index: number): void {
    const track = mix?.tracks[index];
    if (track) {
      mixes.cursor = index;
      playFrom(track.start);
    }
  }

  function marker(index: number): string {
    if (playingThis && index === player.mixIndex) {
      return player.paused ? "♪" : "♫";
    }
    return index === mixes.cursor ? "►" : "";
  }

  function tempo(bpm: number, played: number): string {
    return Math.abs(played - bpm) >= 0.05 ? `${bpm.toFixed(1)}→${played.toFixed(1)}` : bpm.toFixed(1);
  }

  $effect(() => {
    scroller.value?.querySelector(`[data-index="${mixes.cursor}"]`)?.scrollIntoView({ block: "nearest" });
  });

  $effect(() => {
    if (playingThis && player.mixIndex >= 0 && !focused) {
      mixes.cursor = player.mixIndex;
    }
  });
</script>

{#if mixes.current === NEW_MIX}
  <Window title="Make a mix" {focused} class="track-window">
    <div class="intro">
      <p>
        Picks tracks from one dance family, orders them along an energy arc, beatmatches every transition and
        renders one MP3 with a cue sheet and tracklist.
      </p>
      {#if running}
        <div class="progress" aria-hidden="true">
          <span class="lit">{"■".repeat(litCells(mixes.job.share, 40))}</span><span class="unlit">
            {"■".repeat(40 - litCells(mixes.job.share, 40))}
          </span>
        </div>
        <p class="job">
          <span role="status">{jobLine(mixes.job, mixes.making)}</span>{` · ${jobShare(mixes.job)}`}
        </p>
      {:else if mixes.job.state === "failed"}
        <p class="failed" role="alert">{jobLine(mixes.job, mixes.making)}</p>
      {/if}
      {#if mixes.problem}
        <p class="failed" role="alert">{mixes.problem}</p>
      {/if}
      <div class="buttons">
        <Button label="&Make a mix…" primary onclick={onmake} disabled={running} />
        {#if running}
          <Button label=" Stop " onclick={() => run("stop")} />
        {/if}
      </div>
      <p class="hint">
        New tracks are analysed once and cached, so the first mix from a family takes longest.
      </p>
    </div>
  </Window>
{:else if mix}
  <Window
    title="Mix"
    foot={mix.tracks.length ? `${mixes.cursor + 1} / ${mix.tracks.length}` : ""}
    {focused}
    class="track-window"
  >
    <div class="head">
      <div class="crumb">
        <span class="folder-name">{monthOf(mix.created)} ›</span>
        <span class="name">{mix.name}</span>
        {#if mix.report?.verdict}
          <span class="verdict {VERDICT_COLOUR[mix.report.verdict]}">[{mix.report.verdict}]</span>
        {:else if !mix.file}
          <span class="verdict plan">[plan only]</span>
        {/if}
      </div>
      <div class="meta">{facts}</div>
      <div class="buttons">
        {#if mix.file}
          <Button
            label={playingThis && !player.paused ? "║ Pause" : "► Play"}
            primary
            title="Play or pause this mix (Space). N and P jump between its tracks."
            onclick={playOrPause}
          />
          <Button
            label="MP&3"
            href={mixFileUrl(mix.id, "mix.mp3")}
            download="{mix.name}.mp3"
            title="Download the mix as an MP3 (3)"
          />
          <Button
            label="Cue &sheet"
            href={mixFileUrl(mix.id, "mix.cue")}
            download="{mix.name}.cue"
            title="Download the cue sheet, which marks where each track starts (S)"
          />
        {:else}
          <span class="hint">Planned only: no audio was rendered.</span>
        {/if}
        <Button
          label="&Tracklist"
          href={mixFileUrl(mix.id, "tracklist.txt")}
          download="{mix.name}.txt"
          title="Download the tracklist (T)"
        />
        <Button
          label="Save as &run"
          title="Save this mix's tracklist as a run (R)"
          onclick={() => run("save-run")}
        />
        <Button label="Show in &Finder" onclick={() => run("reveal")} />
        <Button label="&Delete" title="Move this mix to the Bin (D)" onclick={() => run("delete")} />
      </div>
    </div>
    <Timeline {mix} time={player.position(mix.id)} onseek={mix.file ? playFrom : undefined} />
    <div class="rule"></div>
    <div class="grid header" class:why={mixes.why} aria-hidden="true">
      <span class="th r">#</span><span class="th"></span><span class="th r">Time</span><span class="th">
        Artist
      </span><span class="th">Title</span><span class="th r">BPM</span><span class="th">Key</span><span
        class="th"
      >
        Energy
      </span><button
        type="button"
        class="th swap"
        tabindex="-1"
        title={mixes.why ? "Show each track's phase again (W)" : "Show why each track was picked (W)"}
        onclick={() => (mixes.why = !mixes.why)}
      >
        {mixes.why ? "Why" : "Phase"}
      </button>
    </div>
    <div
      class="scroll grid tracks-grid"
      class:why={mixes.why}
      role="listbox"
      tabindex="0"
      aria-label="Tracks in this mix"
      aria-activedescendant={mix.tracks.length ? `mixrow-${mixes.cursor}` : undefined}
      bind:this={scroller.value}
      onfocus={() => (store.pane = "tracks")}
    >
      {#each mix.tracks as track, index (index)}
        {@const transition = mix.transitions[index]}
        {@const check = checkOf(mix, index)}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <div
          id="mixrow-{index}"
          class="row"
          class:sel={index === mixes.cursor}
          class:now={playingThis && index === player.mixIndex}
          role="option"
          aria-selected={index === mixes.cursor}
          aria-label="{track.artist} — {track.title}"
          tabindex="-1"
          data-index={index}
          onclick={() => {
            store.pane = "tracks";
            mixes.cursor = index;
          }}
          ondblclick={() => playTrack(index)}
        >
          <span class="n">{String(index + 1).padStart(3, "0")}</span>
          {#if playable}
            <button
              type="button"
              class="mk"
              tabindex="-1"
              aria-label="Play from here"
              title="Play from here (Enter)"
              onclick={(event) => {
                event.stopPropagation();
                playTrack(index);
              }}
            >
              {marker(index)}
            </button>
          {:else}
            <span></span>
          {/if}
          <span class="tm">{stamp(track.start)}</span>
          <span class="ar">{track.artist}</span>
          <span class="ti">{track.title}</span>
          <span class="bp">{tempo(track.bpm, track.tempo)}</span>
          <span class="ky">
            {track.shift && track.played_key ? `${track.key}→${track.played_key}` : (track.key ?? "")}
          </span>
          <span class="en"><Meter level={track.energy} /></span>
          <span class="ph">{mixes.why ? track.reason : track.phase}</span>
        </div>
        {#if transition}
          <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
          <div
            class="handover"
            class:seekable={playable}
            title={playable ? "Jump to this transition" : undefined}
            onclick={playable ? () => playFrom(transition.origin) : undefined}
          >
            <span></span><span></span><span class="tm">{stamp(transition.origin)}</span>
            <span class="what">
              ↳ {handover(transition)}{#if check?.verdict}<span class="said {VERDICT_COLOUR[check.verdict]}">
                  {check.verdict}
                </span>{/if}{#each [...(check?.notes ?? []), ...transition.reasons] as note, order (order)}<span
                  class="said"
                >
                  {note}
                </span>{/each}
            </span>
          </div>
        {/if}
      {/each}
    </div>
    <ScrollBar target={scroller.value} rows={mix.tracks.length} />
    <div class="status">
      {#if cursorTrack}
        <span class="k">Why</span> <span class="v">{cursorTrack.reason}</span>
        {#each adjustments(cursorTrack) as { label, value } (label)}
          <span class="k">{label}</span> <span class="v">{value}</span>
        {/each}
      {/if}
    </div>
  </Window>
{:else if mixes.missing.includes(mixes.current)}
  <Window title="Mix" {focused} class="track-window">
    <p class="failed">Couldn't load this mix.</p>
  </Window>
{:else}
  <Window title="Mix" {focused} class="track-window">
    <p class="hint">Loading the mix…</p>
  </Window>
{/if}

<style>
  .intro {
    padding-top: 8px;
    max-width: var(--measure);
  }

  .intro p {
    margin: 0 0 16px;
  }

  .progress {
    white-space: pre;
    padding-bottom: 8px;
  }

  .lit {
    color: var(--lcyan);
  }

  .unlit {
    color: var(--lblue);
  }

  .job {
    color: var(--white);
  }

  .failed {
    color: var(--yellow);
  }

  .hint {
    color: var(--cyan);
  }

  .head {
    padding: 8px 0;
  }

  .crumb {
    white-space: pre;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .folder-name {
    color: var(--cyan);
  }

  .name {
    color: var(--white);
  }

  .verdict {
    padding-left: 1ch;
  }

  .plan {
    color: var(--grey);
  }

  .meta {
    padding-top: 16px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .buttons {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 16px 3ch;
    padding: 16px 0 16px;
  }

  .rule {
    border-top: 1px solid var(--lcyan);
    margin: 8px -1ch 0;
  }

  .grid {
    display: grid;
    grid-template-columns: 4ch 2ch 8ch minmax(12ch, 24ch) minmax(16ch, 1fr) 12ch 8ch 9ch 9ch;
    padding-right: 1ch;
  }

  .grid.why {
    grid-template-columns: 4ch 2ch 8ch minmax(12ch, 24ch) minmax(16ch, 1fr) 12ch 8ch 9ch minmax(9ch, 1fr);
  }

  .tracks-grid {
    grid-auto-rows: 16px;
    align-content: start;
  }

  .th {
    color: var(--yellow);
    white-space: pre;
    padding: 8px 1ch 8px 0;
  }

  .swap:hover {
    color: var(--white);
  }

  .r,
  .tm,
  .bp {
    text-align: right;
  }

  .row,
  .handover {
    display: grid;
    grid-column: 1 / -1;
    grid-template-columns: subgrid;
  }

  .row {
    cursor: default;
  }

  .row > :global(*),
  .handover > :global(*) {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    padding-right: 1ch;
  }

  .n {
    color: var(--cyan);
  }

  .tm {
    color: var(--cyan);
  }

  .ar,
  .bp {
    color: var(--white);
  }

  .ky {
    color: var(--lcyan);
  }

  .ph {
    color: var(--cyan);
  }

  .row:hover .mk:empty::after {
    content: "►";
    color: var(--lcyan);
  }

  .row.now > :global(*) {
    color: var(--yellow);
  }

  .row.sel {
    color: var(--yellow);
  }

  :global(.focus) .row.sel {
    background: var(--cyan);
  }

  :global(.focus) .row.sel > :global(*) {
    color: var(--black);
  }

  :global(.focus) .row.sel :global(.off) {
    color: var(--blue);
  }

  .handover {
    color: var(--lblue);
  }

  .handover.seekable {
    cursor: pointer;
  }

  .handover .what {
    grid-column: 4 / -1;
  }

  .handover.seekable:hover .what {
    color: var(--lcyan);
  }

  .said::before {
    content: " · ";
    white-space: pre;
    color: var(--lblue);
  }

  .status {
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
</style>
