<script lang="ts">
  import Button from "../components/Button.svelte";
  import Dialog from "../components/Dialog.svelte";
  import { desktop } from "../lib/session.svelte";

  type Props = { onclose: () => void };

  const ZOOM: [string, string][] = desktop()
    ? [
        ["⌘=  ⌘−", "Zoom in or out, from 100% to 200%"],
        ["⌘0", "Back to 100%"],
      ]
    : [["⌘+  ⌘−", "Zoom in or out with your browser"]];
  const SECTIONS: [string, [string, string][]][] = [
    [
      "Moving around",
      [
        ["Tab", "Switch between the list and the tracks"],
        ["↑ ↓ PgUp PgDn", "Move the highlight"],
        ["Home End", "Jump to the top or bottom"],
        ["/", "Filter the list"],
        ["Alt+letter", "Open a section from the menu bar"],
        ["O", "Order by artist, title, BPM, key or energy"],
        ["Shift+O", "Reverse the order"],
      ],
    ],
    [
      "Listening",
      [
        ["Enter", "Play the highlighted track"],
        ["Space", "Play or pause"],
        ["n  p", "Next or previous track"],
        ["A", "Audition the whole list from the top"],
        ["C", "Turn auto-advance on or off"],
        ["Shift+S", "Shuffle the rest of the list, or play it in order"],
        ["-  +  0", "Volume down, up, or mute"],
      ],
    ],
    [
      "Building runs",
      [
        ["F3  →", "What goes next after this track"],
        ["→  F", "Add the highlighted track to your run"],
        ["←  B", "Take the last track off your run"],
        ["S", "Save the run to the Runs tab"],
        ["Esc", "Close without saving the run"],
      ],
    ],
    [
      "Sorting crates",
      [
        ["X  Ins", "Mark or unmark a track"],
        ["Shift+↑ ↓", "Mark as you move"],
        ["Ctrl+A", "Mark or unmark everything"],
        ["Esc", "Clear the marks"],
        ["Ctrl/⌘+click", "Mark or unmark the track you click"],
        ["Shift+click", "Mark up to the track you click"],
        ["F6", "Move marked tracks, or merge a crate"],
        ["F7", "New crate from the marked tracks"],
        ["F9", "Save your changes"],
      ],
    ],
    [
      "Mixes and the library",
      [
        ["F5", "Make a mix, or update the library"],
        ["F8", "Stop a library update"],
        ["A", "Add a music folder (Library tab)"],
        ["F", "Show the highlighted track or the open mix in Finder"],
        ["W", "Show why each track in a mix was picked, or its phase"],
        ["3  S  T", "Download the open mix's MP3, cue sheet or tracklist"],
        ["F8  D", "Move the open mix to the Bin"],
        ["D", "Download the analysis models"],
      ],
    ],
    [
      "USB sticks",
      [
        ["↑ ↓", "Pick a stick"],
        ["F5  W", "Write your crates to the stick"],
        ["F6  K", "Check what a write would do first"],
        ["F7  E", "Eject the stick"],
        ["F8", "Stop writing, after the files in progress"],
        ["R", "Look for sticks again"],
      ],
    ],
    ["Zoom", ZOOM],
  ];

  const { onclose }: Props = $props();
</script>

<Dialog title="Help" width={64} onconfirm={onclose} oncancel={onclose}>
  {#each SECTIONS as [heading, rows] (heading)}
    <div class="label">{heading}</div>
    <dl>
      {#each rows as [key, meaning] (key)}
        <dt>{key}</dt>
        <dd>{meaning}</dd>
      {/each}
    </dl>
  {/each}
  {#snippet buttons()}
    <Button label="   OK   " primary onclick={onclose} />
  {/snippet}
</Dialog>

<style>
  dl {
    display: grid;
    grid-template-columns: 16ch 1fr;
    margin: 0;
    padding: 0 2ch;
  }

  dt {
    color: var(--white);
  }

  dd {
    margin: 0;
  }
</style>
