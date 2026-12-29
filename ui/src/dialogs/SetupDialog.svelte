<script lang="ts">
  import Button from "../components/Button.svelte";
  import Choice from "../components/Choice.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { CLIP_LENGTHS, CRATE_COUNTS, DEFAULT_CRATES } from "../lib/format";
  import { newVersion } from "../lib/newversion.svelte";
  import { prefs } from "../lib/prefs.svelte";
  import { phoneRemote } from "../lib/remote.svelte";
  import { store } from "../lib/store.svelte";

  type Props = { onclose: () => void };
  type Flag = "auto" | "textMouse";

  const FLAGS: [Flag, string][] = [
    ["auto", "Auto-advance to the next track"],
    ["textMouse", "Text-mode mouse cursor"],
  ];

  const { onclose }: Props = $props();
  const opened = newVersion.everyDay;
  const phoneWas = phoneRemote.on;
  const draft = $state({
    clip: store.settings.clip,
    crates: store.settings.crates ?? DEFAULT_CRATES,
    ...prefs,
    newVersions: opened,
    phone: phoneWas,
  });

  async function save(): Promise<void> {
    await store.saveClip(draft.clip);
    await store.saveCrates(draft.crates);
    if (draft.newVersions !== opened) {
      await newVersion.keep(draft.newVersions);
    }
  }

  async function switchPhone(): Promise<void> {
    if (draft.phone === phoneWas) {
      return;
    }
    if ((await phoneRemote.turn(draft.phone)) && draft.phone) {
      store.dialog = { kind: "phone" };
    }
  }

  function apply(): void {
    store.savePrefs({ auto: draft.auto, textMouse: draft.textMouse });
    void save();
    onclose();
    void switchPhone();
  }
</script>

<Dialog title="Setup" width={64} onconfirm={apply} oncancel={onclose}>
  <div class="label" id="clip-label"><u>C</u>lip length</div>
  <div class="opts" role="radiogroup" aria-labelledby="clip-label">
    {#each CLIP_LENGTHS as [value, label] (value)}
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
  <div class="label" id="crates-label">C<u>r</u>ates</div>
  <div class="opts" role="radiogroup" aria-labelledby="crates-label">
    {#each CRATE_COUNTS as count (count)}
      <Choice
        kind="radio"
        name="crates"
        label={`About ${count}`}
        checked={draft.crates === count}
        onchange={() => (draft.crates = count)}
      />
    {/each}
  </div>
  <div class="opts hint">
    How many crates a sort from scratch aims for. Crates you've saved stay as they are.
  </div>
  <div class="label">Options</div>
  <div class="opts">
    {#each FLAGS as [key, label] (key)}
      <Choice kind="check" {label} checked={draft[key]} onchange={() => (draft[key] = !draft[key])} />
    {/each}
    {#if newVersion.shown}
      <Choice
        kind="check"
        label="Check for a new version once a day"
        checked={draft.newVersions}
        onchange={() => (draft.newVersions = !draft.newVersions)}
      />
    {/if}
  </div>
  {#if newVersion.shown}
    <div class="opts hint">Crate asks GitHub for the newest version and sends nothing about you.</div>
  {/if}
  <div class="label">Phone remote</div>
  <div class="opts">
    <Choice
      kind="check"
      label="Control Crate from a phone on the same Wi-Fi"
      checked={draft.phone}
      onchange={() => (draft.phone = !draft.phone)}
    />
  </div>
  <div class="opts hint">
    Pair a phone once by scanning a QR code. Only phones on your Wi-Fi can reach Crate.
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
