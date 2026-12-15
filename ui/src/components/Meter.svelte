<script lang="ts">
  import { energyCells } from "../lib/format";

  type Props = { level: number };

  const { level }: Props = $props();
  const cells = $derived(energyCells(level));
</script>

<span
  class="meter"
  role="meter"
  aria-label="Energy"
  aria-valuemin={0}
  aria-valuemax={100}
  aria-valuenow={Math.round(level * 100)}
  title="Energy {level.toFixed(2)}"
>
  {#each cells as colour, index (index)}<b class={colour}>■</b>{/each}
</span>
