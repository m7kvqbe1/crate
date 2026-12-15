<script lang="ts">
  import type { FKey } from "../lib/commands";

  type Props = { keys: (FKey | null)[]; onpress: (key: FKey) => void };

  const { keys, onpress }: Props = $props();
</script>

<footer class="fkeys" aria-label="Function keys">
  {#each keys as key, index (index)}
    <button
      type="button"
      class="slot"
      disabled={!key?.enabled}
      aria-keyshortcuts={key ? `F${key.key}` : undefined}
      onclick={() => key && onpress(key)}
    >
      <em>{index + 1}</em><b>{key?.label ?? ""}</b>
    </button>
  {/each}
</footer>

<style>
  .fkeys {
    display: flex;
    background: var(--black);
    white-space: pre;
    height: 16px;
  }

  .slot {
    flex: 1;
    display: flex;
    min-width: 0;
  }

  em {
    color: var(--white);
    padding-left: 1ch;
  }

  b {
    flex: 1;
    background: var(--cyan);
    color: var(--black);
    overflow: hidden;
    text-align: left;
  }

  .slot:disabled {
    cursor: default;
  }

  .slot:disabled b {
    color: var(--blue);
  }

  .slot:not(:disabled):active b,
  .slot:focus-visible b {
    background: var(--lcyan);
  }
</style>
