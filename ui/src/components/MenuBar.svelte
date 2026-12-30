<script lang="ts">
  import KeyText from "./KeyText.svelte";
  import { offerShape, room, type Offer, type Shown } from "../lib/offer";
  import { shortcut, TABS, type Tab } from "../lib/store.svelte";
  import type { Zoom } from "../lib/types";
  import { percent } from "../lib/zoom";

  type Props = {
    tab: Tab | null;
    onselect: (tab: Tab) => void;
    status: Shown | null;
    zoom: Zoom;
    offer?: Offer | null;
    onrestart?: () => void;
  };

  const { tab, onselect, status, zoom, offer = null, onrestart }: Props = $props();
  const now = $state({ value: new Date() });
  const viewport = $state({ width: window.innerWidth });

  $effect(() => {
    const timer = setInterval(() => {
      now.value = new Date();
    }, 10_000);
    return () => clearInterval(timer);
  });

  const clock = $derived(
    `${now.value.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "2-digit" })} ${now.value.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}`,
  );
  const shape = $derived(offer ? offerShape(offer, room(viewport.width, clock, zoom), status) : null);
</script>

<svelte:window bind:innerWidth={viewport.width} />

<nav class="menu" aria-label="Sections">
  {#each TABS as item (item.id)}
    <button
      type="button"
      class="item"
      class:on={item.id === tab}
      aria-current={item.id === tab ? "page" : undefined}
      aria-keyshortcuts={shortcut(item)}
      title={item.about ? `${item.about} (${shortcut(item)})` : undefined}
      onclick={() => onselect(item.id)}
    >
      {item.label.slice(0, item.hotkey)}<u>{item.label[item.hotkey]}</u>{item.label.slice(item.hotkey + 1)}
    </button>
  {/each}
  <span class="gap"></span>
  {#if status}
    <span class="status {status.tone}" role="status" title={status.full}><KeyText text={status.text} /></span>
  {/if}
  {#if offer && shape?.text}
    <span class="news" title={offer.blocked ?? `Crate ${offer.version} is available`}>{shape.text}</span>
  {/if}
  {#if offer && shape?.button}
    <button
      type="button"
      class="restart"
      aria-disabled={offer.installing || offer.waiting !== null}
      title={offer.waiting ?? undefined}
      onclick={() => onrestart?.()}
    >
      {shape.button}
    </button>
  {/if}
  {#if zoom !== 1}
    <span class="zoom" title="Zoom {percent(zoom)} · ⌘0 goes back to 100%">{percent(zoom)}</span>
  {/if}
  <span class="clock">{clock}</span>
</nav>

<style>
  .menu {
    display: flex;
    background: var(--grey);
    color: var(--black);
    white-space: pre;
    height: 16px;
    overflow: hidden;
  }

  .item {
    padding: 0 1ch;
  }

  .item u {
    text-decoration: none;
    color: var(--white);
  }

  .item.on,
  .item:focus-visible {
    background: var(--black);
    color: var(--white);
  }

  .gap {
    flex: 1;
  }

  .status {
    padding: 0 1ch;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--black);
  }

  .status.dirty::before {
    content: "◆ ";
    color: var(--white);
  }

  .status.error {
    background: var(--black);
    color: var(--yellow);
  }

  .news,
  .restart,
  .zoom,
  .clock {
    flex-shrink: 0;
  }

  .news {
    padding: 0 1ch;
  }

  .restart {
    padding: 0 1ch;
    background: var(--black);
    color: var(--lcyan);
  }

  .restart:hover,
  .restart:focus-visible {
    color: var(--white);
  }

  .restart[aria-disabled="true"] {
    color: var(--dgrey);
    cursor: default;
  }

  .zoom {
    padding: 0 1ch;
    background: var(--black);
    color: var(--white);
  }

  .clock {
    padding: 0 1ch;
  }
</style>
