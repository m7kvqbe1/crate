<script lang="ts">
  import { untrack } from "svelte";
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { api } from "../lib/api";
  import { clock, crateName } from "../lib/format";
  import { problemText } from "../lib/sources.svelte";
  import type { ResortNamed, ResortPreview, ResortUndo } from "../lib/types";

  type Props = {
    ondone: () => void;
    onclose: () => void;
  };

  const { ondone, onclose }: Props = $props();
  const found = $state<{
    preview: ResortPreview | null;
    undo: ResortUndo | null;
    error: string;
    busy: boolean;
    sorting: boolean;
    started: number;
    now: number;
  }>({
    preview: null,
    undo: null,
    error: "",
    busy: false,
    sorting: true,
    started: Date.now(),
    now: Date.now(),
  });
  const share = new Intl.NumberFormat("en-GB", { style: "percent" });
  const crates = $derived(found.preview?.vibes.filter((vibe) => vibe.id !== "unsorted") ?? []);
  const waited = $derived(clock((found.now - found.started) / 1000));

  function sort(): void {
    const now = Date.now();
    found.sorting = true;
    found.started = now;
    found.now = now;
    void api
      .previewResort()
      .then(
        (preview) => (found.preview = preview),
        (error: unknown) => (found.error = problemText(error)),
      )
      .finally(() => (found.sorting = false));
  }

  $effect(() => {
    untrack(() => {
      void api.resort().then(
        (state) => (found.undo = state.undo),
        () => undefined,
      );
      sort();
    });
  });

  $effect(() => {
    if (!found.sorting) {
      return;
    }
    const timer = setInterval(() => (found.now = Date.now()), 1000);
    return () => clearInterval(timer);
  });

  async function change(send: () => Promise<unknown>, failed: () => void = () => undefined): Promise<void> {
    found.busy = true;
    found.error = "";
    try {
      await send();
      ondone();
    } catch (error) {
      found.error = problemText(error);
      found.busy = false;
      failed();
    }
  }

  function sortAgain(): void {
    found.preview = null;
    sort();
  }

  function apply(): void {
    const preview = found.preview;
    if (preview && !found.busy) {
      void change(() => api.applyResort(preview), sortAgain);
    }
  }

  function names(list: ResortNamed[]): string {
    return list.map((each) => each.name).join(", ");
  }
</script>

<Dialog title="Re-sort crates" width={64} onconfirm={apply} oncancel={onclose}>
  {#if found.error}
    <p class="message problem">{found.error}</p>
  {/if}
  {#if found.preview}
    <dl class="plan">
      <dt>Crates</dt>
      <dd>{found.preview.before.crates} → {found.preview.after.crates}</dd>
      <dt>Unsorted</dt>
      <dd>{found.preview.before.unsorted} → {found.preview.after.unsorted}</dd>
      <dt>Kept together</dt>
      <dd>{share.format(found.preview.staying)} of the tracks in your saved crates</dd>
    </dl>
    {#if found.preview.carried.length}
      <p class="message">Your names that stay: {names(found.preview.carried)}.</p>
    {/if}
    {#if found.preview.dropped.length}
      <p class="message">Your names that go, as their tracks spread out: {names(found.preview.dropped)}.</p>
    {/if}
    <ul class="crates" aria-label="New crates">
      {#each crates as vibe (vibe.id)}
        <li>{vibe.folder} › {crateName(vibe)} <span class="count">{vibe.tracks.length}</span></li>
      {/each}
    </ul>
    <p class="message">rekordbox gets the new crates at your next update, and a stick at its next write.</p>
  {:else if found.sorting}
    <p class="message">Sorting your whole library from scratch… <span class="time">{waited}</span></p>
  {/if}
  {#if found.undo}
    <p class="message">
      Undo puts back the crates you had before re-sorting{found.undo.changed
        ? ", and loses the changes you've saved since"
        : ""}.
    </p>
  {/if}
  {#snippet buttons()}
    <Button
      label={found.sorting ? " Sorting… " : " Re-sort "}
      primary
      disabled={!found.preview || found.busy}
      onclick={apply}
    />
    {#if found.undo}
      <Button label="  Undo  " disabled={found.busy} onclick={() => void change(api.undoResort)} />
    {/if}
    <Button label=" Cancel " onclick={onclose} />
  {/snippet}
</Dialog>

<style>
  .message {
    margin: 8px 0 0;
    white-space: normal;
  }

  .problem {
    color: var(--yellow);
  }

  .plan {
    display: grid;
    grid-template-columns: 16ch auto;
    margin: 8px 0;
  }

  .plan dt {
    color: var(--cyan);
  }

  .plan dd {
    margin: 0;
    color: var(--white);
  }

  .crates {
    max-height: 12em;
    margin: 8px 0;
    padding: 0;
    overflow-y: auto;
    list-style: none;
  }

  .count,
  .time {
    color: var(--cyan);
  }
</style>
