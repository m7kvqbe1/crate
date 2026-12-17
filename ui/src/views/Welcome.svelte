<script lang="ts">
  import Button from "../components/Button.svelte";
  import Window from "../components/Window.svelte";
  import { run } from "../lib/actions";
  import { UNSORTED } from "../lib/crates";
  import { keys, PRIORITY } from "../lib/keys";
  import { updater } from "../lib/pipeline.svelte";
  import { sources } from "../lib/sources.svelte";
  import { store } from "../lib/store.svelte";
  import SourcesPanel from "./SourcesPanel.svelte";
  import UpdatePanel from "./UpdatePanel.svelte";

  const status = $derived(sources.status);
  const hasMusic = $derived(Boolean(status?.roots.some((root) => root.exists)));
  const modelsReady = $derived(Boolean(status?.models.ready));
  const ffmpegReady = $derived(Boolean(status?.ffmpeg.ready));
  const ready = $derived(hasMusic && modelsReady && ffmpegReady);
  const finished = $derived(updater.status.state === "done" && !updater.finishing);
  const empty = $derived(finished && !status?.library.tracks);
  const sorted = $derived(
    updater.status.steps.some((step) => step.name === "cluster" && step.state === "done"),
  );
  const crates = $derived(store.crates.some((crate) => crate.id !== UNSORTED));
  const built = $derived(finished && !empty && crates);
  const alone = $derived(finished && !empty && !crates && sorted);
  const waitingFor = $derived(
    [
      ffmpegReady ? "" : "ffmpeg",
      hasMusic ? "" : "a music folder that exists",
      modelsReady ? "" : "the analysis models",
    ].filter(Boolean),
  );
  const listed = new Intl.ListFormat("en-GB");

  function finish(): void {
    sources.welcome = false;
    store.setTab("crates");
    void sources.load();
  }

  function build(): void {
    updater.chooseAll();
    run("update");
  }

  $effect(() => {
    void updater.boot();
  });

  $effect(() =>
    keys.push(
      () => ({
        b: () => {
          if (ready && !built && !updater.running) {
            build();
          }
        },
        ...(built ? { o: finish } : {}),
      }),
      PRIORITY.view,
    ),
  );
</script>

<div class="welcome">
  <Window title="Welcome to Crate Dig" focused>
    <div class="scroll body">
      <p class="intro">
        Crate Dig listens to your music and sorts it into crates you can browse, audition, mix and take to
        rekordbox. Three things to set up, then it builds your crates.
      </p>
      <SourcesPanel numbered width={48} />
      <section aria-labelledby="build-label">
        <div class="label" id="build-label">4. Build your crates</div>
        <p class="hint">
          The first build analyses every track, so it can take a while. Later updates only look at what's new.
        </p>
        {#if waitingFor.length && !built}
          <p class="waiting">Waiting for {listed.format(waitingFor)}.</p>
        {/if}
        <div class="panel">
          <UpdatePanel choosable={false} start="&Build my crates" ready={ready && !built} onstart={build}>
            {#if empty}
              <p class="waiting" role="status">
                Crate Dig didn't find any music in your folders. Add the folder your music is in, then build
                again.
              </p>
            {/if}
            {#if alone}
              <p class="waiting" role="status">
                Too few of your tracks sound alike to make crates yet. Add more music, then build again.
              </p>
            {/if}
            {#if built}
              <p class="done" role="status">Your crates are ready.</p>
              <div class="buttons">
                <Button label="&Open my crates" primary onclick={finish} />
              </div>
            {/if}
          </UpdatePanel>
        </div>
      </section>
    </div>
    {#if !built}
      <div class="skip">
        <button type="button" class="link" onclick={finish}>Skip setup for now</button>
      </div>
    {/if}
  </Window>
</div>

<style>
  .welcome {
    display: grid;
    justify-items: center;
    padding: 12px 6px 0;
    height: 100%;
    min-height: 0;
  }

  .welcome > :global(.win) {
    width: min(100%, 96ch);
  }

  .body {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    padding-right: 1ch;
  }

  .intro {
    margin: 8px 0 16px;
    color: var(--white);
  }

  .label {
    color: var(--yellow);
  }

  .hint {
    color: var(--cyan);
    margin: 0 0 8px;
    padding-left: 2ch;
  }

  .waiting {
    color: var(--yellow);
    margin: 0 0 8px;
    padding-left: 2ch;
  }

  .panel {
    padding-left: 2ch;
    --log-height: calc(var(--row) * 12);
  }

  .done {
    color: var(--lgreen);
    margin: 0;
  }

  .buttons {
    padding: 8px 0 16px;
  }

  .skip {
    text-align: right;
    padding-top: 8px;
  }

  .link {
    color: var(--lcyan);
    text-decoration: underline;
  }

  .link:hover,
  .link:focus-visible {
    color: var(--white);
  }
</style>
