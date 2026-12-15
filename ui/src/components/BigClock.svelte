<script lang="ts">
  import { bigText, clock } from "../lib/format";

  type Props = { seconds: number };

  const { seconds }: Props = $props();
  const text = $derived(clock(seconds));
  const rows = $derived(bigText(text));
</script>

<div class="clockface" role="timer" aria-label={text}>
  {#each rows as row, index (index)}<div aria-hidden="true">{row}</div>{/each}
</div>

<style>
  .clockface {
    color: var(--yellow);
    white-space: pre;
  }
</style>
