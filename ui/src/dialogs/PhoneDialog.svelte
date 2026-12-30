<script lang="ts">
  import KeyText from "../components/KeyText.svelte";
  import { encode } from "uqr";
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { pairingUrl, phoneRemote } from "../lib/remote.svelte";

  type Props = { onclose: () => void };

  const QUIET = 4;
  const { onclose }: Props = $props();
  const info = $derived(phoneRemote.info);
  const phones = $derived(phoneRemote.setup?.phones ?? 0);
  const paired = $derived(
    ({ 0: "No phones paired.", 1: "1 phone paired." } as Record<number, string>)[phones] ??
      `${phones} phones paired.`,
  );
  const url = $derived(info ? pairingUrl(info) : "");
  const modules = $derived(url ? encode(url, { ecc: "M" }).data : []);
  const size = $derived(modules.length + QUIET * 2);
  const dark = $derived(
    modules
      .flatMap((row, y) => row.flatMap((on, x) => (on ? [`M${x + QUIET} ${y + QUIET}h1v1h-1z`] : [])))
      .join(""),
  );
</script>

<Dialog title="Phone remote" width={52} onconfirm={onclose} oncancel={onclose}>
  {#if info}
    <p>Point your iPhone's camera at this and tap the link. It pairs by itself.</p>
    <svg
      class="qr"
      viewBox="0 0 {size} {size}"
      role="img"
      aria-label="QR code for the phone remote"
      shape-rendering="crispEdges"
    >
      <rect width={size} height={size} fill="#ffffff" />
      <path d={dark} fill="#000000" />
    </svg>
    <p>Or open <span class="url">{info.urls[0]}</span> and enter <span class="code">{info.code}</span>.</p>
    {#if info.urls[1]}
      <p>If that address doesn't load, try <span class="url">{info.urls[1]}</span>.</p>
    {/if}
  {:else}
    <p><KeyText text="The phone remote is off. Press [F2] and turn it on in Setup." /></p>
  {/if}
  <p>{paired}</p>
  {#snippet buttons()}
    <Button label=" Close " primary onclick={onclose} />
    <Button label=" Forget phones " disabled={!phones} onclick={() => void phoneRemote.forget()} />
  {/snippet}
</Dialog>

<style>
  p {
    margin: 8px 0 0;
    white-space: normal;
  }

  .qr {
    display: block;
    width: 264px;
    height: 264px;
    margin: 16px auto 8px;
  }

  .url {
    color: var(--lcyan);
    user-select: text;
  }

  .code {
    color: var(--yellow);
    user-select: text;
  }
</style>
