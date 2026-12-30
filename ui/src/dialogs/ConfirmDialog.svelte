<script lang="ts">
  import KeyText from "../components/KeyText.svelte";
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";

  type Props = {
    title: string;
    message: string;
    confirm: string;
    onconfirm: () => void;
    onclose: () => void;
    alternative?: { label: string; run: () => void };
    unprompted?: boolean;
  };

  const { title, message, confirm, onconfirm, onclose, alternative, unprompted = false }: Props = $props();
</script>

<Dialog {title} width={52} onconfirm={unprompted ? onclose : onconfirm} oncancel={onclose}>
  <p class="message"><KeyText text={message} /></p>
  {#snippet buttons()}
    <Button label={confirm} primary={!unprompted} onclick={onconfirm} />
    {#if alternative}
      <Button label={alternative.label} onclick={alternative.run} />
    {/if}
    <Button label=" Cancel " primary={unprompted} autofocus={unprompted} onclick={onclose} />
  {/snippet}
</Dialog>

<style>
  .message {
    margin: 8px 0 0;
    white-space: normal;
  }
</style>
