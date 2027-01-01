<script lang="ts">
  import { ALL_DONE_MS, FIRST_STEPS, firstSteps } from "../lib/firstSteps.svelte";

  const done = $derived(firstSteps.done ?? []);

  $effect(() => {
    if (!firstSteps.finished) {
      return;
    }
    const timer = setTimeout(() => firstSteps.hide(), ALL_DONE_MS);
    return () => clearTimeout(timer);
  });
</script>

<section class="started" aria-label="Get started">
  <span class="label">Get started:</span>
  {#if firstSteps.finished}
    <p class="done" role="status">All done. Enjoy your crates.</p>
  {:else}
    <ul class="steps" aria-label="First steps">
      {#each FIRST_STEPS as step (step.id)}
        {@const ticked = done.includes(step.id)}
        <li class:ticked>
          <span class="mark" aria-hidden="true">{ticked ? "√" : "·"}</span>
          <span class="visually-hidden">{ticked ? "Done:" : "To do:"}</span>
          {step.text}
        </li>
      {/each}
    </ul>
    <button type="button" class="link" onclick={() => firstSteps.hide()}>Hide</button>
  {/if}
</section>

<style>
  .started {
    display: flex;
    gap: 2ch;
    height: var(--row);
    margin-top: 10px;
    padding: 0 1ch;
    white-space: pre;
    overflow: hidden;
    background: var(--blue);
  }

  .label {
    color: var(--yellow);
  }

  .steps {
    display: flex;
    gap: 2ch;
    margin: 0;
    padding: 0;
    list-style: none;
    color: var(--white);
  }

  .mark {
    color: var(--grey);
  }

  .ticked {
    color: var(--cyan);
  }

  .ticked .mark {
    color: var(--lgreen);
  }

  .done {
    margin: 0;
    color: var(--lgreen);
  }

  .link {
    margin-left: auto;
    color: var(--lcyan);
    text-decoration: underline;
  }

  .link:hover,
  .link:focus-visible {
    color: var(--white);
  }
</style>
