<script lang="ts">
  import { tick, untrack } from "svelte";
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
    asking: boolean;
    started: number;
    now: number;
  }>({
    preview: null,
    undo: null,
    error: "",
    busy: false,
    sorting: true,
    asking: false,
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

  function moveFocus(id: string): void {
    void tick().then(() => document.getElementById(id)?.focus());
  }

  function ask(): void {
    found.asking = true;
    moveFocus("resort-back");
  }

  function back(): void {
    if (found.busy) {
      return;
    }
    found.asking = false;
    moveFocus("resort-undo");
  }

  function undo(event: MouseEvent): void {
    const doubleClicked = event.detail > 1;
    if (!doubleClicked) {
      void change(api.undoResort);
    }
  }

  function names(list: ResortNamed[]): string {
    return list.map((each) => each.name).join(", ");
  }

  function question(undo: ResortUndo): string {
    const crates = `${undo.crates} crate${undo.crates === 1 ? "" : "s"}`;
    const warning = undo.changed
      ? "You'll lose the changes you've saved since, and this can't be undone."
      : "This can't be undone.";
    return `Put back the ${crates} you had before re-sorting? ${warning}`;
  }
</script>

<Dialog
  title="Re-sort crates"
  width={64}
  onconfirm={found.asking ? back : apply}
  oncancel={found.asking ? back : onclose}
>
  {#if found.error}
    <p class="message problem">{found.error}</p>
  {/if}
  {#if found.asking && found.undo}
    <p class="message">{question(found.undo)}</p>
  {:else if found.preview}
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
  {#if found.undo && !found.asking}
    <p class="message">
      Undo puts back the crates you had before re-sorting{found.undo.changed
        ? ", and loses the changes you've saved since"
        : ""}.
    </p>
  {/if}
  {#snippet buttons()}
    {#if found.asking}
      <Button label="  Undo  " disabled={found.busy} onclick={undo} />
      <Button id="resort-back" label="  Back  " primary disabled={found.busy} onclick={back} />
    {:else}
      <Button
        label={found.sorting ? " Sorting… " : " Re-sort "}
        primary
        disabled={!found.preview || found.busy}
        onclick={apply}
      />
      {#if found.undo}
        <Button id="resort-undo" label="  Undo  " disabled={found.busy} onclick={ask} />
      {/if}
      <Button label=" Cancel " onclick={onclose} />
    {/if}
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
    overflow-x: hidden;
    list-style: none;
  }

  .count,
  .time {
    color: var(--cyan);
  }
</style>
