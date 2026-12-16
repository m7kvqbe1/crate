<script lang="ts">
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
  const parts = $derived(label.split("&"));
  const hotkey = $derived(parts.length > 1 ? (parts[1]?.[0] ?? "") : "");
  const before = $derived(parts[0] ?? "");
  const after = $derived(parts.length > 1 ? (parts[1]?.slice(1) ?? "") : "");
</script>

{#snippet text()}
  {before}{#if hotkey}<u>{hotkey}</u>{/if}{after}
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
