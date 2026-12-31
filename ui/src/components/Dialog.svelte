<script lang="ts">
  import type { Snippet } from "svelte";
  import { keys, PRIORITY, typingIn, type KeyMap } from "../lib/keys";
  import ScrollBar from "./ScrollBar.svelte";

  type Props = {
    title: string;
    width?: number;
    onconfirm?: () => void;
    oncancel: () => void;
    extraKeys?: () => KeyMap;
    children: Snippet;
    buttons: Snippet;
  };

  const ROW = 16;
  const CONTROLS = "a[href], button, input, select, textarea, [tabindex]";
  const { title, width = 50, onconfirm, oncancel, extraKeys, children, buttons }: Props = $props();
  const element = $state<{ value: HTMLElement | null }>({ value: null });
  const body = $state<{ value: HTMLElement | null }>({ value: null });
  const content = $state<{ value: HTMLElement | null }>({ value: null });
  const overflow = $state({ value: false });
  const pointer: { at: Node | null } = { at: null };

  function scrollTo(scroller: HTMLElement, top: number): void {
    scroller.scrollTop = Math.max(0, Math.min(scroller.scrollHeight - scroller.clientHeight, top));
  }

  function scrollKeys(): KeyMap {
    const scroller = body.value;
    if (!scroller || scroller.scrollHeight <= scroller.clientHeight) {
      return {};
    }
    const top = scroller.scrollTop;
    const page = Math.max(ROW, scroller.clientHeight - ROW);
    const arrows: KeyMap = typingIn(document.activeElement)
      ? {}
      : { ArrowDown: () => scrollTo(scroller, top + ROW), ArrowUp: () => scrollTo(scroller, top - ROW) };
    return {
      ...arrows,
      PageDown: () => scrollTo(scroller, top + page),
      PageUp: () => scrollTo(scroller, top - page),
      Home: () => scrollTo(scroller, 0),
      End: () => scrollTo(scroller, scroller.scrollHeight),
    };
  }

  function hotkeyTarget(root: HTMLElement, underline: Element): HTMLElement | null {
    const label = underline.closest<HTMLElement>("label, .label");
    if (label instanceof HTMLLabelElement) {
      return label.control;
    }
    const group = label?.id ? root.querySelector<HTMLElement>(`[aria-labelledby~="${label.id}"]`) : null;
    return (
      group?.querySelector<HTMLElement>("input:checked") ??
      group?.querySelector<HTMLElement>("input, button:enabled") ??
      null
    );
  }

  function hotkeys(): KeyMap {
    const root = element.value;
    if (!root) {
      return {};
    }
    return Object.fromEntries(
      [...root.querySelectorAll("label u, .label u")].flatMap((underline) => {
        const target = hotkeyTarget(root, underline);
        const letter = underline.textContent?.trim().toUpperCase();
        return target && letter ? [[`Alt+${letter}`, () => target.focus()]] : [];
      }),
    );
  }

  function grouped(control: Element | null): control is HTMLInputElement {
    return control instanceof HTMLInputElement && control.type === "radio" && control.name !== "";
  }

  function chosen(controls: HTMLElement[], radio: HTMLInputElement): HTMLInputElement | undefined {
    const group = controls.filter(grouped).filter((control) => control.name === radio.name);
    return group.find((control) => control.checked) ?? group[0];
  }

  function controlsIn(root: HTMLElement): HTMLElement[] {
    return [...root.querySelectorAll<HTMLElement>(CONTROLS)].filter(
      (control) => control.tabIndex >= 0 && !control.matches(":disabled, [type=hidden]"),
    );
  }

  function firstFocus(root: HTMLElement): HTMLElement {
    const first =
      root.querySelector<HTMLElement>("[data-autofocus]") ?? root.querySelector<HTMLElement>("input, button");
    const target = grouped(first) ? (chosen(controlsIn(root), first) ?? first) : first;
    return target && !target.matches(":disabled") ? target : root;
  }

  function startingPoint(root: HTMLElement, controls: HTMLElement[]): Node | null {
    const active = document.activeElement;
    if (active === root) {
      return pointer.at && root.contains(pointer.at) ? pointer.at : root;
    }
    if (!active || !root.contains(active)) {
      return null;
    }
    return grouped(active) ? (chosen(controls, active) ?? active) : active;
  }

  function beyond(from: Node, stop: Node, backwards: boolean): boolean {
    const position = from.compareDocumentPosition(stop);
    if ((position & Node.DOCUMENT_POSITION_CONTAINED_BY) !== 0) {
      return backwards;
    }
    return (
      (position & (backwards ? Node.DOCUMENT_POSITION_PRECEDING : Node.DOCUMENT_POSITION_FOLLOWING)) !== 0
    );
  }

  function nextStop(root: HTMLElement, backwards: boolean): HTMLElement {
    const controls = controlsIn(root);
    const stops = controls.filter((control) => !grouped(control) || control === chosen(controls, control));
    const from = startingPoint(root, controls);
    const ahead = from ? stops.filter((stop) => beyond(from, stop, backwards)) : [];
    return (backwards ? (ahead.at(-1) ?? stops.at(-1)) : (ahead[0] ?? stops[0])) ?? root;
  }

  function tab(backwards: boolean): void {
    if (!element.value) {
      return;
    }
    const stop = nextStop(element.value, backwards);
    stop.focus({ focusVisible: true });
    if (stop instanceof HTMLInputElement && typingIn(stop)) {
      stop.select();
    }
  }

  $effect(() => {
    const scroller = body.value;
    const inner = content.value;
    if (!scroller || !inner) {
      return;
    }
    const measure = () => (overflow.value = scroller.scrollHeight > scroller.clientHeight);
    const observer = new ResizeObserver(measure);
    observer.observe(scroller);
    observer.observe(inner);
    measure();
    return () => observer.disconnect();
  });

  $effect(() => {
    const restore = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (element.value) {
      firstFocus(element.value).focus();
    }
    const remove = keys.push(
      () => ({
        Escape: () => oncancel(),
        Enter: (event) => {
          if (!(event.target instanceof HTMLButtonElement && element.value?.contains(event.target))) {
            onconfirm?.();
            return;
          }
          event.target.click();
        },
        Tab: () => tab(false),
        "Shift+Tab": () => tab(true),
        "Alt+Tab": () => tab(false),
        "Alt+Shift+Tab": () => tab(true),
        ...scrollKeys(),
        ...hotkeys(),
        ...extraKeys?.(),
      }),
      PRIORITY.dialog,
      true,
    );
    return () => {
      remove();
      restore?.focus();
    };
  });
</script>

<div class="modal">
  <div
    class="dialog"
    class:scrolls={overflow.value}
    role="dialog"
    aria-modal="true"
    aria-label={title}
    tabindex="-1"
    style:width="{width}ch"
    bind:this={element.value}
    onpointerdown={(event) => (pointer.at = event.target instanceof Node ? event.target : null)}
  >
    <div class="title" aria-hidden="true"><span>{title}</span></div>
    <div class="body scroll" bind:this={body.value}>
      <div class="content" bind:this={content.value}>{@render children()}</div>
    </div>
    <div class="buttons">{@render buttons()}</div>
    <ScrollBar target={body.value} content={content.value} />
  </div>
</div>

<style>
  .modal {
    position: fixed;
    inset: 0;
    display: grid;
    place-items: center;
    z-index: 20;
  }

  .dialog {
    position: relative;
    max-width: calc(100vw - 48px);
    max-height: calc(100vh - 54px);
    display: flex;
    flex-direction: column;
    background: var(--grey);
    color: var(--black);
    border: 3px double var(--white);
    outline: 5px solid var(--grey);
    margin: 8px;
    padding: 16px 3ch;
    box-shadow: 21px 21px 0 rgba(0, 0, 0, 0.8);
  }

  .content {
    position: relative;
    display: flex;
    flex-direction: column;
    overflow-wrap: break-word;
  }

  .title {
    position: absolute;
    top: -14px;
    left: 0;
    right: 0;
    text-align: center;
    white-space: pre;
  }

  .title span {
    background: var(--grey);
    color: var(--white);
    padding: 0 1ch;
  }

  .buttons {
    display: flex;
    justify-content: center;
    gap: 3ch;
    padding: 24px 0 8px;
    white-space: pre;
  }

  .scrolls .buttons {
    border-top: 1px solid var(--white);
    margin: 0 -3ch;
    padding-top: 15px;
  }

  .dialog :global(.label) {
    color: var(--black);
    padding: 8px 0;
  }

  .dialog :global(.label u) {
    text-decoration: none;
    color: var(--white);
  }

  .dialog :global(.hint) {
    color: var(--dgrey);
    padding-top: 8px;
  }

  .dialog :global(.error) {
    color: var(--red);
    padding-top: 8px;
  }
</style>
