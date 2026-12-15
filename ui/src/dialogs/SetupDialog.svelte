<script lang="ts">
  import Button from "../components/Button.svelte";
  import Choice from "../components/Choice.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { prefs, savePrefs } from "../lib/prefs.svelte";
  import { store } from "../lib/store.svelte";
  import type { ClipLength } from "../lib/types";

  type Props = { onclose: () => void };
  type Flag = "auto" | "crt" | "textMouse";

  const CLIPS: [ClipLength, string][] = [
    [15, "15 seconds"],
    [30, "30 seconds"],
    [60, "1 minute"],
    [120, "2 minutes"],
    ["full", "Full track"],
  ];
  const FLAGS: [Flag, string][] = [
    ["auto", "Auto-advance to the next track"],
    ["crt", "CRT scanlines"],
    ["textMouse", "Text-mode mouse cursor"],
  ];

  const { onclose }: Props = $props();
  const draft = $state({ clip: store.settings.clip, ...prefs });

  function apply(): void {
    savePrefs({ auto: draft.auto, crt: draft.crt, textMouse: draft.textMouse });
    void store.saveClip(draft.clip);
    onclose();
  }
</script>

<Dialog title="Setup" onconfirm={apply} oncancel={onclose}>
  <div class="label" id="clip-label"><u>C</u>lip length</div>
  <div class="opts" role="radiogroup" aria-labelledby="clip-label">
    {#each CLIPS as [value, label] (value)}
      <Choice
        kind="radio"
        name="clip"
        {label}
        checked={draft.clip === value}
        onchange={() => (draft.clip = value)}
      />
    {/each}
  </div>
  <div class="opts hint">Clips start about a third of the way in. Full tracks play from the start.</div>
  <div class="label">Options</div>
  <div class="opts">
    {#each FLAGS as [key, label] (key)}
      <Choice kind="check" {label} checked={draft[key]} onchange={() => (draft[key] = !draft[key])} />
    {/each}
  </div>
  {#snippet buttons()}
    <Button label="   OK   " primary onclick={apply} />
    <Button label=" Cancel " onclick={onclose} />
  {/snippet}
</Dialog>

<style>
  .opts {
    padding: 0 2ch;
  }
</style>
