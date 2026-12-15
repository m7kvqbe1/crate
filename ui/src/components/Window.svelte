<script lang="ts">
  import type { Snippet } from "svelte";

  type Props = {
    title: string;
    foot?: string;
    focused?: boolean;
    class?: string;
    children: Snippet;
  };

  const { title, foot = "", focused = false, class: className = "", children }: Props = $props();
</script>

<section class="win {className}" class:focus={focused} aria-label={title}>
  <div class="title" aria-hidden="true"><span>{title}</span></div>
  {#if foot}
    <div class="foot" aria-hidden="true"><span>{foot}</span></div>
  {/if}
  {@render children()}
</section>

<style>
  .win {
    position: relative;
    border: 3px double var(--lcyan);
    padding: 13px 1ch;
    min-height: 0;
    min-width: 0;
    display: flex;
    flex-direction: column;
    background: var(--blue);
  }

  .title,
  .foot {
    position: absolute;
    left: 0;
    right: 0;
    text-align: center;
    pointer-events: none;
    white-space: pre;
    z-index: 2;
  }

  .title {
    top: -9.5px;
  }

  .foot {
    bottom: -9.5px;
    text-align: right;
    padding-right: 3ch;
  }

  .title span,
  .foot span {
    background: var(--blue);
    color: var(--white);
    padding: 0 1ch;
  }

  .foot span {
    color: var(--grey);
  }

  .focus > .title span {
    background: var(--cyan);
    color: var(--black);
  }
</style>
