<script lang="ts">
  import KeyText from "../components/KeyText.svelte";
  import { keys, PRIORITY } from "../lib/keys";
  import { TIP_MS, TIPS, wrapped } from "../lib/tips";

  const shown = $state({ index: 0, flipped: false });
  const box = $state<{ value: HTMLElement | null }>({ value: null });
  const tip = $derived(TIPS[shown.index]);

  function flip(offset: -1 | 1): void {
    shown.index = wrapped(shown.index + offset, TIPS.length);
    shown.flipped = true;
  }

  $effect(() => {
    box.value?.scrollIntoView({ block: "nearest" });
  });

  $effect(() => {
    if (shown.flipped) {
      return;
    }
    const timer = setInterval(() => (shown.index = wrapped(shown.index + 1, TIPS.length)), TIP_MS);
    return () => clearInterval(timer);
  });

  $effect(() =>
    keys.push(
      () => ({
        ArrowLeft: () => flip(-1),
        ArrowRight: () => flip(1),
      }),
      PRIORITY.panel,
    ),
  );
</script>

<section class="tips" aria-label="While you wait" bind:this={box.value}>
  <div class="label">While you wait</div>
  <div class="card" aria-live={shown.flipped ? "polite" : "off"}>
    {#if tip}
      <div class="title">Tip {shown.index + 1} of {TIPS.length}: {tip.title}</div>
      <p class="text"><KeyText text={tip.text} /></p>
    {/if}
  </div>
  <div class="flip">
    <button type="button" class="link" aria-label="Previous tip" onclick={() => flip(-1)}>
      <KeyText text="[←] Previous" />
    </button>
    <button type="button" class="link" aria-label="Next tip" onclick={() => flip(1)}>
      <KeyText text="[→] Next" />
    </button>
  </div>
</section>

<style>
  .tips {
    margin: 8px 0 16px;
    padding-top: 8px;
    border-top: 1px solid var(--lcyan);
  }

  .label {
    color: var(--yellow);
  }

  .card {
    min-height: calc(var(--row) * 3);
  }

  .title {
    color: var(--lcyan);
  }

  .text {
    margin: 0;
    color: var(--white);
  }

  .flip {
    display: flex;
    gap: 2ch;
    padding-top: 8px;
  }

  .link {
    color: var(--lcyan);
  }

  .link:hover,
  .link:focus-visible {
    color: var(--white);
  }
</style>
