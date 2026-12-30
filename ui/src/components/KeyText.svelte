<script lang="ts">
  import { keyParts } from "../lib/keycaps";

  type Props = { text: string };

  const { text }: Props = $props();
  const parts = $derived(keyParts(text));
</script>

{#each parts as part, index (index)}{#if part.key}<kbd>{part.text}</kbd>{:else}{part.text}{/if}{/each}
