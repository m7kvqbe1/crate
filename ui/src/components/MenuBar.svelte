<script lang="ts">
  import { TABS, type Tab } from "../lib/store.svelte";

  type Props = {
    tab: Tab | null;
    onselect: (tab: Tab) => void;
    status: { text: string; tone: "ok" | "error" | "dirty" } | null;
  };

  const { tab, onselect, status }: Props = $props();
  const now = $state({ value: new Date() });

  $effect(() => {
    const timer = setInterval(() => {
      now.value = new Date();
    }, 10_000);
    return () => clearInterval(timer);
  });

  const stamp = $derived(
    `${now.value.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "2-digit" })} ${now.value.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}`,
  );
</script>

<nav class="menu" aria-label="Sections">
  {#each TABS as item (item.id)}
    <button
      type="button"
      class="item"
      class:on={item.id === tab}
      aria-current={item.id === tab ? "page" : undefined}
      aria-keyshortcuts="Alt+{item.label[item.hotkey]}"
      title={item.about ? `${item.about} (Alt+${item.label[item.hotkey]})` : undefined}
      onclick={() => onselect(item.id)}
    >
      {item.label.slice(0, item.hotkey)}<u>{item.label[item.hotkey]}</u>{item.label.slice(item.hotkey + 1)}
    </button>
  {/each}
  <span class="gap"></span>
  {#if status}
    <span class="status {status.tone}" role="status">{status.text}</span>
  {/if}
  <span class="clock">Crate Sort │ {stamp}</span>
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

  .clock {
    padding: 0 1ch;
  }
</style>
