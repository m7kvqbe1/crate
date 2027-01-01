<script lang="ts">
  import { tick, untrack } from "svelte";
  import FKeyBar from "./components/FKeyBar.svelte";
  import MenuBar from "./components/MenuBar.svelte";
  import TextMouse from "./components/TextMouse.svelte";
  import ConfirmDialog from "./dialogs/ConfirmDialog.svelte";
  import CrateDialog from "./dialogs/CrateDialog.svelte";
  import HelpDialog from "./dialogs/HelpDialog.svelte";
  import PhoneDialog from "./dialogs/PhoneDialog.svelte";
  import MakeMixDialog from "./dialogs/MakeMixDialog.svelte";
  import PickCrateDialog from "./dialogs/PickCrateDialog.svelte";
  import RenameDialog from "./dialogs/RenameDialog.svelte";
  import ResortDialog from "./dialogs/ResortDialog.svelte";
  import SetupDialog from "./dialogs/SetupDialog.svelte";
  import {
    applyZoom,
    deleteMix,
    losing,
    playOrPause,
    quit,
    run,
    skip,
    startUpdate,
    zoom,
  } from "./lib/actions";
  import { fkeys, type FKey } from "./lib/commands";
  import { newCrateFolder, UNSORTED } from "./lib/crates";
  import { rememberDeck } from "./lib/deck.svelte";
  import { phoneRemote } from "./lib/remote.svelte";
  import { crateName } from "./lib/format";
  import { combo, keys, PRIORITY, type KeyMap } from "./lib/keys";
  import { mixes } from "./lib/mixes.svelte";
  import { newVersion } from "./lib/newversion.svelte";
  import { HOUR_MS, isNews } from "./lib/news";
  import { updater } from "./lib/pipeline.svelte";
  import { sources } from "./lib/sources.svelte";
  import { prefs } from "./lib/prefs.svelte";
  import { quitMessage, quitReason } from "./lib/quitting";
  import { desktop, guardQuit, player, quitApp, shown } from "./lib/session.svelte";
  import { plural, shortcut, store, TABS, type Dialog, type Next, type Tab } from "./lib/store.svelte";
  import { freeName } from "./lib/runs";
  import { usb } from "./lib/usb.svelte";
  import Deck from "./views/Deck.svelte";
  import Library from "./views/Library.svelte";
  import Mixes from "./views/Mixes.svelte";
  import Usb from "./views/Usb.svelte";
  import Welcome from "./views/Welcome.svelte";
  import Playlists from "./views/Playlists.svelte";

  const inDesktop = desktop();
  const functionKeys = $derived(
    fkeys({
      tab: store.tab,
      pane: store.pane,
      dirty: store.unsaved,
      hasPlaylist: Boolean(store.playlist),
      hasTrack: Boolean(store.cursorPath),
      hasCrate: Boolean(store.cursorPath && store.crateOf(store.cursorPath)),
      playable: Boolean(store.cursorPath && store.cursorPath in store.tracks),
      unsorted: store.playlist?.id === UNSORTED,
      desktop: inDesktop,
      updating: updater.running,
      built: Boolean(sources.status?.library.playlists),
      welcome: sources.welcome,
      exploring: store.exploring !== null,
      mixing: mixes.busy,
      hasMix: Boolean(mixes.opened),
      stick: usb.volume !== null,
      stickReady: usb.ready,
      writing: usb.running,
      undoable: store.undoable,
      failed: Boolean(updater.facts?.analysis_errors),
    }),
  );
  const status = $derived.by(() => {
    if (store.message) {
      return store.message;
    }
    if (store.runsUnsaved) {
      return { text: "Runs not saved · [F9] tries again", tone: "error" as const };
    }
    if (store.dirty) {
      return { text: "Unsaved changes · [F9] saves", tone: "dirty" as const };
    }
    return store.pinned;
  });
  const offer = $derived(
    newVersion.version
      ? {
          version: newVersion.version,
          blocked: newVersion.blocked,
          waiting: newVersion.waiting,
          installing: newVersion.installing,
        }
      : null,
  );
  const dialog = $derived(store.dialog);
  const editing = $derived(
    dialog?.kind === "edit-crate" ? store.crates.find((crate) => crate.id === dialog.id) : undefined,
  );
  const renaming = $derived(
    dialog?.kind === "rename-run" ? store.runs.find((each) => each.id === dialog.id) : undefined,
  );
  const dissolving = $derived(
    dialog?.kind === "dissolve" ? store.crates.find((crate) => crate.id === dialog.id) : undefined,
  );
  const deleting = $derived(
    dialog?.kind === "delete-run" ? store.runs.find((each) => each.id === dialog.id) : undefined,
  );
  const emptying = $derived(
    dialog?.kind === "empty-run" ? store.runs.find((each) => each.id === dialog.id) : undefined,
  );
  const binning = $derived(
    dialog?.kind === "delete-mix" ? mixes.list.find((mix) => mix.id === dialog.id) : undefined,
  );

  function selectTab(tab: Tab): void {
    sources.welcome = false;
    store.setTab(tab);
  }

  function focusSearch(): void {
    const box = document.querySelector<HTMLInputElement>("#filter");
    box?.focus();
    box?.select();
  }

  function findTracks(): void {
    selectTab("tracks");
    store.pane = "lists";
    void tick().then(focusSearch);
  }

  const count = new Intl.NumberFormat("en-GB");

  type Writing = Extract<Dialog, { kind: "write-usb" }>;

  function files(dropping: number): string {
    return dropping === 1 ? "1 file" : `${count.format(dropping)} files`;
  }

  function removing(name: string, dropping: number): string {
    return `This write takes ${files(dropping)} off ${name}, deck cues included, and keeps no copy. Check your music is reachable. Write anyway?`;
  }

  function writeMessage({ name, dropping }: Writing): string {
    if (store.unsaved && dropping) {
      return `Crate saves your changes first. ${removing(name, dropping)}`;
    }
    if (store.unsaved) {
      return `Save your changes first so ${name} gets them?`;
    }
    if (dropping) {
      return removing(name, dropping);
    }
    return `Write your library to ${name}? The old one, rekordbox's included, is backed up to your Mac. Other files stay.`;
  }

  function writeLabel({ dropping }: Writing): string {
    if (store.unsaved) {
      return dropping ? " Save, remove and write " : " Save and write ";
    }
    return dropping ? " Remove and write " : " Write ";
  }

  async function write({ target, stick, dropping }: Writing): Promise<void> {
    close();
    if (store.unsaved) {
      await store.saveChanges();
    }
    if (!store.unsaved) {
      void usb.start(false, dropping, target, stick);
    }
  }

  function close(): void {
    store.dialog = null;
  }

  function closeNextMessage(next: Next): string {
    const name = store.runs.find((run) => run.id === next.extending?.id)?.name;
    return next.extending && name
      ? `Add the ${plural(store.picked, "track")} you picked to ${name} before closing?`
      : `Save the ${next.trail.length} tracks in your run before closing?`;
  }

  function press(key: FKey): void {
    if (key.enabled) {
      run(key.action);
    }
  }

  function appKeys(): KeyMap {
    const functionMap = Object.fromEntries(
      functionKeys.flatMap((key) => (key ? [[`F${key.key}`, () => press(key)]] : [])),
    );
    const tabMap = Object.fromEntries(TABS.map((tab) => [shortcut(tab), () => selectTab(tab.id)]));
    return {
      ...functionMap,
      ...tabMap,
      ...(store.next ? {} : { "Meta+f": findTracks, "Ctrl+f": findTracks }),
      " ": playOrPause,
      n: () => skip(1),
      p: () => skip(-1),
      c: () => run("auto"),
      S: () => run("shuffle"),
      "-": () => player.nudgeVolume(-1),
      "=": () => player.nudgeVolume(1),
      "+": () => player.nudgeVolume(1),
      "0": () => player.toggleMute(),
      ",": () => run("setup"),
      "?": () => run("help"),
    };
  }

  function zoomIn(event: KeyboardEvent): void {
    if (inDesktop && combo(event) === "Meta++") {
      event.preventDefault();
      void zoom("in");
    }
  }

  $effect(() => {
    void store.load();
    void sources.load();
    void mixes.poll();
    const forget = rememberDeck();
    const stopRemote = phoneRemote.start();
    const remove = keys.push(appKeys, PRIORITY.app);
    const unwatch = keys.watch(window);
    const listen = (event: KeyboardEvent) => {
      zoomIn(event);
      keys.handle(event);
    };
    const guard = (event: BeforeUnloadEvent) => {
      if (store.unsaved) {
        event.preventDefault();
      }
    };
    window.addEventListener("keydown", listen);
    window.addEventListener("beforeunload", guard);
    window.crate = {
      quit,
      zoom: (step) => void zoom(step),
      newVersion: (news) => {
        if (isNews(news)) {
          newVersion.hear(news, true);
        }
      },
    };
    return () => {
      forget();
      stopRemote();
      remove();
      unwatch();
      window.removeEventListener("keydown", listen);
      window.removeEventListener("beforeunload", guard);
      Reflect.deleteProperty(window, "crate");
    };
  });

  $effect(() => guardQuit(quitReason(losing())));

  $effect(() => {
    void newVersion.load();
    const timer = setInterval(() => newVersion.daily(), HOUR_MS);
    return () => clearInterval(timer);
  });

  $effect(() => newVersion.daily());

  $effect(() => {
    const open = store.dialog;
    if (open?.kind !== "write-usb") {
      return;
    }
    if (!usb.volumes.some((volume) => volume.path === open.target && volume.id === open.stick)) {
      store.dialog = null;
      store.flash(`${open.name} isn't plugged in any more. Nothing was written.`, "error");
    }
  });

  $effect(() => {
    document.body.classList.toggle("text-mouse", prefs.textMouse);
  });

  $effect(() => {
    const saved = prefs.zoom;
    if (inDesktop && store.prefsLoaded && saved !== untrack(() => shown.zoom)) {
      void applyZoom(saved);
    }
  });
</script>

<div class="screen">
  <MenuBar
    tab={sources.welcome ? null : store.tab}
    onselect={selectTab}
    {status}
    zoom={shown.zoom ?? 1}
    {offer}
    onrestart={() => void newVersion.install()}
  />
  <main class="desk" inert={dialog !== null}>
    {#if sources.welcome}
      <Welcome />
    {:else if store.loadError}
      <div class="problem" role="alert">
        <p>{store.loadError}</p>
        <button type="button" class="btn" onclick={() => void store.load()}>Try again</button>
      </div>
    {:else if !store.library}
      <div class="problem" aria-busy="true">Reading your library…</div>
    {:else if store.listTab}
      {#key store.listTab}
        <Playlists tab={store.listTab} />
      {/key}
    {:else if store.tab === "mixes"}
      <Mixes />
    {:else if store.tab === "usb"}
      <Usb onwrite={() => run("write")} />
    {:else}
      <Library />
    {/if}
  </main>
  {#if !sources.welcome}
    <div inert={dialog !== null}>
      <Deck />
    </div>
  {/if}
  <FKeyBar keys={functionKeys} onpress={press} />
  {#if phoneRemote.info}
    <button type="button" class="phone" onclick={() => (store.dialog = { kind: "phone" })}>
      Phone: {phoneRemote.info.urls[0]?.replace("http://", "")} · code {phoneRemote.info.code} · QR
    </button>
  {/if}
</div>

{#if dialog?.kind === "setup"}
  <SetupDialog onclose={close} />
{:else if dialog?.kind === "help"}
  <HelpDialog onclose={close} />
{:else if dialog?.kind === "phone"}
  <PhoneDialog onclose={close} />
{:else if dialog?.kind === "move"}
  <PickCrateDialog
    title="Move {dialog.paths.length === 1 ? 'track' : `${dialog.paths.length} tracks`} to"
    exclude={store.playlist?.id ?? null}
    offerNew
    onpick={(id) => {
      store.moveTo(dialog.paths, id);
      close();
    }}
    onnew={() => (store.dialog = { kind: "new-crate", paths: dialog.paths })}
    onclose={close}
  />
{:else if dialog?.kind === "merge"}
  <PickCrateDialog
    title="Merge into"
    exclude={dialog.source}
    offerNew={false}
    onpick={(id) => {
      store.merge(dialog.source, id);
      close();
    }}
    onnew={close}
    onclose={close}
  />
{:else if dialog?.kind === "new-crate"}
  <CrateDialog
    title="New crate"
    initial={{ name: "", folder: newCrateFolder(store.playlist) }}
    count={dialog.paths.length}
    onsave={(fields) => {
      store.createCrate(dialog.paths, fields);
      close();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "edit-crate" && editing}
  <CrateDialog
    title="Edit crate"
    initial={{ name: crateName(editing), folder: editing.folder }}
    count={null}
    crate={editing}
    onsave={(fields) => {
      store.editCrate(editing.id, fields);
      close();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "dissolve" && dissolving}
  <ConfirmDialog
    title="Dissolve"
    message="Dissolve {crateName(dissolving)}? Its {dissolving.tracks.length} tracks move to Unsorted."
    confirm=" Dissolve "
    onconfirm={() => {
      store.dissolve(dissolving.id);
      close();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "resort"}
  <ResortDialog
    ondone={() => {
      close();
      void store.load();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "save-run" && store.next}
  <RenameDialog
    title="Save run"
    initial={store.trailName}
    note="{store.next.trail.length} tracks go into it, in the order you built them."
    onsave={(name) => {
      close();
      void store.saveTrailAsRun(name);
    }}
    onclose={close}
  />
{:else if dialog?.kind === "close-next" && store.next}
  <ConfirmDialog
    title="Close What goes next"
    message={closeNextMessage(store.next)}
    confirm={store.next.extending ? " Save to run " : " Save run… "}
    onconfirm={() => {
      if (store.next?.extending) {
        close();
        void store.addTrailToRun();
        return;
      }
      store.dialog = { kind: "save-run" };
    }}
    alternative={{
      label: " Throw away ",
      run: () => {
        close();
        store.next = null;
      },
    }}
    onclose={close}
  />
{:else if dialog?.kind === "add-to-run"}
  <PickCrateDialog
    title="Add {dialog.paths.length === 1 ? 'track' : `${dialog.paths.length} tracks`} to"
    playlists={store.runs}
    noun="run"
    exclude={store.tab === "runs" ? (store.playlist?.id ?? null) : null}
    offerNew
    onpick={(id) => {
      void store.addToRun(id, dialog.paths);
      close();
    }}
    onnew={() => (store.dialog = { kind: "new-run", paths: dialog.paths })}
    onclose={close}
  />
{:else if dialog?.kind === "new-run"}
  <RenameDialog
    title="New run"
    initial={store.nameFrom(dialog.paths[0])}
    onsave={(name) => {
      void store.saveRun(name, dialog.paths);
      close();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "mix-run"}
  <RenameDialog
    title="Save as run"
    initial={freeName(
      dialog.name,
      store.runs.map((each) => each.name),
    )}
    note="{dialog.tracks.length} {dialog.tracks.length === 1
      ? 'track goes'
      : 'tracks go'} into it, in the mix's order."
    onsave={(name) => {
      void store.saveRun(name, dialog.tracks);
      close();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "rename-run" && renaming}
  <RenameDialog
    title="Rename run"
    initial={renaming.name}
    onsave={(name) => {
      void store.renameRun(renaming.id, name);
      close();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "delete-run" && deleting}
  <ConfirmDialog
    title="Delete run"
    message="Delete {deleting.name}? This can't be undone."
    confirm=" Delete "
    onconfirm={() => {
      void store.deleteRun(deleting.id);
      close();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "empty-run" && emptying}
  <ConfirmDialog
    title="Take out"
    message="Taking out its last track deletes {emptying.name}. [F7] puts it back. Take it out?"
    confirm=" Delete run "
    onconfirm={() => {
      void store.removeFromRun(emptying.id, dialog.paths);
      close();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "delete-mix" && binning}
  <ConfirmDialog
    title="Delete mix"
    message="Move {binning.name} to the Bin? You can restore it until you empty the Bin."
    confirm=" Move to Bin "
    onconfirm={() => {
      void deleteMix(binning.id);
      close();
    }}
    onclose={close}
  />
{:else if dialog?.kind === "make-mix"}
  <MakeMixDialog run={dialog.run} onclose={close} />
{:else if dialog?.kind === "update-unsaved"}
  <ConfirmDialog
    title="Update"
    message="Save your crate changes first so the update keeps them?"
    confirm=" Save and update "
    onconfirm={async () => {
      const { retry } = dialog;
      close();
      await store.save();
      if (!store.dirty) {
        void startUpdate(retry);
      }
    }}
    onclose={close}
  />
{:else if dialog?.kind === "write-usb"}
  <ConfirmDialog
    title="Write to {dialog.name}"
    message={writeMessage(dialog)}
    confirm={writeLabel(dialog)}
    onconfirm={() => void write(dialog)}
    onclose={close}
  />
{:else if dialog?.kind === "quit"}
  {#key dialog}
    <ConfirmDialog
      title="Quit"
      message={quitMessage(losing())}
      confirm={store.unsaved ? " Save and quit " : " Quit anyway "}
      onconfirm={async () => {
        close();
        if (store.unsaved) {
          await store.saveChanges();
        }
        if (!store.unsaved) {
          quitApp();
        }
      }}
      alternative={store.unsaved ? { label: " Don't save ", run: quitApp } : undefined}
      unprompted={dialog.unprompted}
      onclose={close}
    />
  {/key}
{/if}

{#if prefs.textMouse}
  <TextMouse />
{/if}

<style>
  .phone {
    position: fixed;
    right: 0;
    bottom: 16px;
    padding: 0 8px;
    font: inherit;
    color: var(--yellow);
    background: var(--black);
    border: 0;
    cursor: pointer;
  }

  .screen {
    display: grid;
    grid-template-rows: 16px minmax(0, 1fr) auto 16px;
    height: 100vh;
    overflow: clip;
  }

  .desk {
    min-height: 0;
  }

  .screen > :global(.fkeys) {
    grid-row: -2 / -1;
  }

  .problem {
    display: grid;
    place-content: center;
    gap: 16px;
    height: 100%;
    color: var(--white);
    text-align: center;
  }

  .problem p {
    margin: 0;
  }
</style>
