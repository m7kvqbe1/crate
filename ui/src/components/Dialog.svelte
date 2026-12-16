<script lang="ts">
  import type { Snippet } from "svelte";
  import { keys, PRIORITY, type KeyMap } from "../lib/keys";

  type Props = {
    title: string;
    width?: number;
    onconfirm?: () => void;
    oncancel: () => void;
    extraKeys?: () => KeyMap;
    children: Snippet;
    buttons: Snippet;
  };

  const { title, width = 50, onconfirm, oncancel, extraKeys, children, buttons }: Props = $props();
  const element = $state<{ value: HTMLElement | null }>({ value: null });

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

  $effect(() => {
    const restore = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const first =
      element.value?.querySelector<HTMLElement>("[data-autofocus]") ??
      element.value?.querySelector<HTMLElement>("input, button");
    (first ?? element.value)?.focus();
    const remove = keys.push(
      () => ({
        Escape: () => oncancel(),
        Enter: (event) => {
          if (!(event.target instanceof HTMLButtonElement)) {
            onconfirm?.();
            return;
          }
          event.target.click();
        },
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
    role="dialog"
    aria-modal="true"
    aria-label={title}
    tabindex="-1"
    style:width="{width}ch"
    bind:this={element.value}
  >
    <div class="title" aria-hidden="true"><span>{title}</span></div>
    {@render children()}
    <div class="buttons">{@render buttons()}</div>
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
    max-height: calc(100vh - 64px);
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
