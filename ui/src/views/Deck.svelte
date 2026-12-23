<script lang="ts">
  import { untrack } from "svelte";
  import BigClock from "../components/BigClock.svelte";
  import Meter from "../components/Meter.svelte";
  import Window from "../components/Window.svelte";
  import { deckCanPlay, keysDriveDeck, playOrPause, run, skip } from "../lib/actions";
  import { clock } from "../lib/format";
  import { VOLUME_STEPS } from "../lib/player.svelte";
  import { prefs } from "../lib/prefs.svelte";
  import { scrub } from "../lib/scrub";
  import { player } from "../lib/session.svelte";
  import { sources } from "../lib/sources.svelte";
  import { store } from "../lib/store.svelte";
  import { fixGrid, resetGrid, toggleClick, toggleDeck } from "../lib/gridactions";
  import { gridFixer, gridLine, moved, nudged, retimed } from "../lib/gridfix.svelte";

  const CLIPS: Record<string, string> = {
    "15": "15 second clips",
    "30": "30 second clips",
    "60": "1 minute clips",
    "120": "2 minute clips",
    full: "full tracks",
  };

  const track = $derived(player.path ? store.tracks[player.path] : undefined);
  const mixTrack = $derived(player.mix ? player.mix.tracks[player.mixIndex] : undefined);
  const share = $derived(player.duration ? Math.min(1, player.time / player.duration) : 0);
  const length = $derived(player.mix ? "whole mix" : CLIPS[String(player.clip ?? store.settings.clip)]);
  const loud = $derived(Math.round(prefs.volume * VOLUME_STEPS));
  const keyed = $derived(keysDriveDeck());
  const idle = $derived(!deckCanPlay());
  const noFfmpeg = $derived(
    player.path && sources.status?.ffmpeg.ready === false ? sources.status.ffmpeg.message : "",
  );
  const trouble = $derived(
    player.error && noFfmpeg ? `Couldn't play that. ${noFfmpeg}, then try again.` : player.error,
  );
  const progress = $state<{ value: HTMLElement | null }>({ value: null });
  const cells = $state({ count: 60 });

  $effect(() => {
    if (player.error) {
      void sources.load();
    }
  });

  const clickedPath = $derived(player.clicking ? player.path : null);

  $effect(() => {
    const path = clickedPath;
    if (path) {
      untrack(() => void gridFixer.load(path));
    }
  });

  $effect(() => {
    const bar = progress.value;
    if (!bar) {
      return;
    }
    const observer = new ResizeObserver(() => {
      cells.count = Math.max(1, Math.floor(bar.clientWidth / 8));
    });
    observer.observe(bar);
    return () => observer.disconnect();
  });

  function hint(action: string, key: string): string {
    return keyed ? `${action} (${key})` : action;
  }

  function arrows(change: (direction: number) => void): (event: KeyboardEvent) => void {
    return (event) => {
      const directions: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1 };
      const direction = directions[event.key];
      if (direction !== undefined) {
        event.preventDefault();
        event.stopPropagation();
        change(direction);
      }
    };
  }

  const lit = $derived(Math.round(share * cells.count));
</script>

<Window title="Deck" class="deck">
  <div class="body">
    <BigClock seconds={player.time} />
    <div class="now">
      <div class="what">
        {#if mixTrack && player.mix}
          <span class="mixname">{player.mix.name} ▸</span>
          <span class="ar">{mixTrack.artist}</span> — {mixTrack.title}
        {:else if track}
          <span class="ar">{track.artist}</span> — {track.title}
        {:else if idle}
          No track loaded. Open a crate and press Enter on a track.
        {:else}
          No track loaded. Press Enter on a track, or Space to play from the top.
        {/if}
      </div>
      <div
        class="progress"
        role="slider"
        tabindex="0"
        aria-label="Position"
        aria-valuemin={0}
        aria-valuemax={Math.round(player.duration)}
        aria-valuenow={Math.round(player.time)}
        aria-valuetext="{clock(player.time)} of {clock(player.duration)}"
        bind:this={progress.value}
        {@attach scrub((at) => player.seekShare(at))}
        onkeydown={arrows((direction) => player.seek(player.time + direction * 5))}
      >
        <span class="lit">{"■".repeat(lit)}</span><span class="unlit">
          {"■".repeat(Math.max(0, cells.count - lit))}
        </span>
      </div>
      <div class="times">
        {#if trouble}
          <span class="error" role="alert">{trouble}</span>
        {:else}
          {#if player.playing}
            <b>{clock(player.time)}</b> of {clock(player.duration)} ·
          {/if}
          {length}{#if !player.mix}<span class="sep">·</span><button
              type="button"
              class="auto"
              title="Turn auto-advance {prefs.auto ? 'off' : 'on'} (C)"
              onclick={() => run("auto")}
            >
              auto-advance {prefs.auto ? "on" : "off"}
            </button><span class="sep">·</span><button
              type="button"
              class="auto"
              class:on={prefs.shuffle}
              aria-label="Shuffle"
              aria-pressed={prefs.shuffle}
              title="Turn shuffle {prefs.shuffle ? 'off' : 'on'} (Shift+S)"
              onclick={() => run("shuffle")}
            >
              shuffle {prefs.shuffle ? "on" : "off"}
            </button>{#if track}<span class="sep">·</span><button
                type="button"
                class="auto"
                class:on={player.clicking}
                aria-label="Grid click"
                aria-pressed={player.clicking}
                title="Hear the beat grid as a click {player.clicking ? 'off' : 'on'} (Shift+T)"
                onclick={toggleClick}
              >
                click {player.clicking ? "on" : "off"}
              </button>{/if}{/if}
        {/if}
      </div>
      {#if track && player.clicking}
        {@const state = gridFixer.state?.path === player.path ? gridFixer.state : null}
        <div class="gridfix" role="group" aria-label="Beat grid">
          <span class="line">{gridLine(state)}</span>
          {#if state?.analysed}
            <span class="fixes">
              <button
                type="button"
                class="auto"
                title="Bar 1 a beat earlier ([)"
                disabled={gridFixer.saving}
                onclick={() => fixGrid((fix) => moved(fix, -1))}
              >
                ◄ bar 1
              </button>
              <button
                type="button"
                class="auto"
                title="Bar 1 a beat later (])"
                disabled={gridFixer.saving}
                onclick={() => fixGrid((fix) => moved(fix, 1))}
              >
                bar 1 ►
              </button>
              <button
                type="button"
                class="auto"
                title={"Grid 5 ms earlier ({)"}
                disabled={gridFixer.saving}
                onclick={() => fixGrid((fix) => nudged(fix, -1))}
              >
                ◄ 5 ms
              </button>
              <button
                type="button"
                class="auto"
                title="Grid 5 ms later (})"
                disabled={gridFixer.saving}
                onclick={() => fixGrid((fix) => nudged(fix, 1))}
              >
                5 ms ►
              </button>
              <button
                type="button"
                class="auto"
                title="Half the tempo (<)"
                disabled={gridFixer.saving}
                onclick={() => fixGrid((fix) => retimed(fix, 0.5))}
              >
                ½×
              </button>
              <button
                type="button"
                class="auto"
                title="Double the tempo (>)"
                disabled={gridFixer.saving}
                onclick={() => fixGrid((fix) => retimed(fix, 2))}
              >
                2×
              </button>
              <button type="button" class="auto" disabled={gridFixer.saving} onclick={toggleDeck}>
                {state.gridded ? "No grid" : "Use this grid"}
              </button>
              <button type="button" class="auto" disabled={gridFixer.saving} onclick={resetGrid}>
                Reset
              </button>
            </span>
          {/if}
          {#if gridFixer.problem}
            <span class="error" role="alert">{gridFixer.problem}</span>
          {/if}
        </div>
      {/if}
    </div>
    <div class="transport">
      <button
        type="button"
        class="btn"
        aria-label="Previous"
        disabled={idle}
        title={hint("Previous track", "P")}
        onclick={() => (keyed ? skip(-1) : player.step(-1))}
      >
        ◄◄
      </button>
      <button
        type="button"
        class="btn"
        aria-label={player.paused ? "Play" : "Pause"}
        disabled={idle}
        title={hint("Play or pause", "Space")}
        onclick={() => (keyed ? playOrPause() : player.toggle())}
      >
        {player.paused ? " ► " : " ║ "}
      </button>
      <button
        type="button"
        class="btn"
        aria-label="Next"
        disabled={idle}
        title={hint("Next track", "N")}
        onclick={() => (keyed ? skip(1) : player.step(1))}
      >
        ►►
      </button>
    </div>
    <div class="info">
      {#if mixTrack}
        <span class="k">BPM</span><span class="v">{mixTrack.tempo.toFixed(1)}</span>
        <span class="k">Key</span><span class="v">{mixTrack.played_key ?? mixTrack.key ?? "?"}</span>
        <span class="k">Energy</span><span class="v"><Meter level={mixTrack.energy} /></span>
      {:else if track}
        <span class="k">BPM</span><span class="v">{track.bpm.toFixed(1)}</span>
        <span class="k">Key</span><span class="v">{track.key ?? "?"}</span>
        <span class="k">Energy</span><span class="v"><Meter level={track.energy} /></span>
      {/if}
      <button
        type="button"
        class="k sound"
        class:off={prefs.muted}
        aria-label="Mute volume"
        aria-pressed={prefs.muted}
        title={prefs.muted ? "Unmute (0)" : "Mute (0)"}
        onclick={() => player.toggleMute()}
      >
        Volume
      </button>
      <span
        class="v level"
        role="slider"
        tabindex="0"
        aria-label="Volume"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(prefs.volume * 100)}
        aria-valuetext={prefs.muted ? "Muted" : `${Math.round(prefs.volume * 100)}%`}
        title="Click or drag to set the volume (- and +)"
        {@attach scrub((at) => player.setVolume(Math.ceil(at * VOLUME_STEPS) / VOLUME_STEPS))}
        onkeydown={arrows((direction) => player.nudgeVolume(direction))}
      >
        {#if prefs.muted}
          <span class="muted">{"muted".padEnd(VOLUME_STEPS)}</span>
        {:else}
          <span class="lit">{"■".repeat(loud)}</span><span class="unlit">
            {"■".repeat(VOLUME_STEPS - loud)}
          </span>
        {/if}
      </span>
    </div>
  </div>
</Window>

<style>
  :global(.deck) {
    margin: 20px 6px 12px;
  }

  .body {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto auto;
    gap: 0 4ch;
    align-items: start;
    padding: 3px 0;
  }

  .now {
    display: grid;
    gap: 8px 0;
    min-width: 0;
  }

  .what {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .mixname {
    color: var(--cyan);
  }

  .ar {
    color: var(--white);
  }

  .error {
    color: var(--yellow);
  }

  .progress {
    white-space: pre;
    overflow: hidden;
    cursor: pointer;
    height: 16px;
    touch-action: none;
  }

  .lit {
    color: var(--lcyan);
  }

  .unlit {
    color: var(--lblue);
  }

  .progress:focus-visible .lit {
    color: var(--white);
  }

  .times {
    white-space: pre;
    color: var(--cyan);
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .times b {
    color: var(--white);
  }

  .sep {
    padding: 0 1ch;
  }

  .auto {
    text-decoration: underline dotted;
    text-underline-offset: 3px;
  }

  .auto.on {
    color: var(--white);
  }

  .auto:hover,
  .auto:focus-visible {
    background: var(--cyan);
    color: var(--black);
  }

  .transport {
    display: flex;
    gap: 2ch;
    padding-top: 16px;
  }

  .info {
    display: grid;
    grid-template-columns: auto auto;
    grid-auto-rows: 16px;
    gap: 0 2ch;
    white-space: pre;
  }

  .k {
    color: var(--cyan);
  }

  .v {
    color: var(--white);
  }

  .sound,
  .level {
    grid-row: 4;
  }

  .sound {
    text-decoration: underline dotted;
    text-underline-offset: 3px;
  }

  .sound.off {
    color: var(--yellow);
  }

  .sound:hover,
  .sound:focus-visible {
    background: var(--cyan);
    color: var(--black);
  }

  .level {
    cursor: pointer;
    touch-action: none;
  }

  .muted {
    color: var(--yellow);
  }

  .level:focus-visible .lit,
  .level:focus-visible .muted {
    color: var(--white);
  }
  .gridfix {
    display: flex;
    flex-wrap: wrap;
    gap: 0 1ch;
    align-items: baseline;
  }
  .gridfix .fixes {
    display: flex;
    gap: 0 1ch;
  }
  .gridfix button:disabled {
    cursor: default;
    opacity: 0.5;
  }
</style>
