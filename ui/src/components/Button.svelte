<script lang="ts">
  import { hotkey } from "../lib/hotkey";

  type Props = {
    label: string;
    onclick?: () => void;
    primary?: boolean;
    disabled?: boolean;
    title?: string;
    href?: string;
    download?: string;
    autofocus?: boolean;
  };

  const {
    label,
    onclick,
    primary = false,
    disabled = false,
    title,
    href,
    download,
    autofocus = false,
  }: Props = $props();
  const parts = $derived(hotkey(label));
</script>

{#snippet text()}
  {parts.before}{#if parts.key}<u>{parts.key}</u>{/if}{parts.after}
{/snippet}

{#if href}
  <a class="btn" class:default={primary} {href} {download} {title}>{@render text()}</a>
{:else}
  <button
    type="button"
    class="btn"
    class:default={primary}
    {disabled}
    {title}
    {onclick}
    data-autofocus={autofocus || undefined}
  >
    {@render text()}
  </button>
{/if}

<style>
  a {
    text-decoration: none;
  }
</style>
