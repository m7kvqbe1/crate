<script lang="ts">
  type Props = {
    label: string;
    onclick: () => void;
    primary?: boolean;
    disabled?: boolean;
    title?: string;
  };

  const { label, onclick, primary = false, disabled = false, title }: Props = $props();
  const parts = $derived(label.split("&"));
  const hotkey = $derived(parts.length > 1 ? (parts[1]?.[0] ?? "") : "");
  const before = $derived(parts[0] ?? "");
  const after = $derived(parts.length > 1 ? (parts[1]?.slice(1) ?? "") : "");
</script>

<button type="button" class="btn" class:default={primary} {disabled} {title} {onclick}>
  {before}{#if hotkey}<u>{hotkey}</u>{/if}{after}
</button>
