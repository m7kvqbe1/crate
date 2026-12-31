export type KeyHandler = (event: KeyboardEvent) => void;
export type KeyMap = Record<string, KeyHandler>;

export const PRIORITY = { app: 0, view: 10, panel: 20, dialog: 100 } as const;

type Layer = { id: number; priority: number; modal: boolean; keys: () => KeyMap };

const PASSES_INPUTS = new Set([
  "Escape",
  "Enter",
  "ArrowDown",
  "ArrowUp",
  "Tab",
  "Shift+Tab",
  "Alt+Tab",
  "Alt+Shift+Tab",
  "PageDown",
  "PageUp",
]);
const FUNCTION_KEY = /^F\d{1,2}$/;
const TYPED = "input:not([type=radio]):not([type=checkbox]), textarea, select";
const ARROWS = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"];
const NATIVE: Record<string, string[]> = {
  "input[type=radio]": [" ", ...ARROWS],
  "input[type=checkbox]": [" "],
  "[role=log]": ["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End"],
};
const NAMED = /^[A-Z][A-Za-z0-9]+$/;
const LETTER = /^[a-z]$/i;

function cased(key: string, shifted: boolean): string {
  if (!LETTER.test(key)) {
    return key;
  }
  return shifted ? key.toUpperCase() : key.toLowerCase();
}

export function combo(
  event: Pick<KeyboardEvent, "key" | "code" | "altKey" | "ctrlKey" | "metaKey" | "shiftKey">,
): string {
  const letter = /^Key([A-Z])$/.exec(event.code)?.[1];
  const digit = /^Digit(\d)$/.exec(event.code)?.[1];
  const key = event.altKey ? (letter ?? digit ?? event.key) : cased(event.key, event.shiftKey);
  const modifiers = [
    event.ctrlKey ? "Ctrl" : "",
    event.metaKey ? "Meta" : "",
    event.altKey ? "Alt" : "",
    event.shiftKey && NAMED.test(key) ? "Shift" : "",
  ].filter(Boolean);
  return [...modifiers, key].join("+");
}

export function typingIn(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && (target.isContentEditable || target.matches(TYPED));
}

export function passesInputs(name: string): boolean {
  return PASSES_INPUTS.has(name) || FUNCTION_KEY.test(name);
}

function keptBy(target: EventTarget | null, name: string): boolean {
  if (!(target instanceof HTMLElement)) {
    return false;
  }
  return Object.entries(NATIVE).some(([selector, kept]) => kept.includes(name) && target.closest(selector));
}

function passedBy(target: EventTarget | null, name: string): boolean {
  return target instanceof HTMLElement && (target.dataset.passes ?? "").split(" ").includes(name);
}

function reaches(name: string, target: EventTarget | null): boolean {
  if (typingIn(target)) {
    return passesInputs(name) || passedBy(target, name);
  }
  return !keptBy(target, name);
}

export class KeyStack {
  readonly #layers: Layer[] = [];
  #next = 0;
  #pointing = false;
  #keyboardFocus: EventTarget | null = null;

  watch(target: Window): () => void {
    this.#pointing = false;
    this.#keyboardFocus = null;
    const point = () => {
      this.#pointing = true;
    };
    const type = () => {
      this.#pointing = false;
    };
    const focus = (event: FocusEvent) => {
      this.#keyboardFocus = this.#pointing ? null : event.target;
    };
    target.addEventListener("pointerdown", point, true);
    target.addEventListener("keydown", type, true);
    target.addEventListener("focusin", focus, true);
    return () => {
      target.removeEventListener("pointerdown", point, true);
      target.removeEventListener("keydown", type, true);
      target.removeEventListener("focusin", focus, true);
    };
  }

  #pressesButton(name: string, target: EventTarget | null): boolean {
    const button = target instanceof Element ? target.closest("button") : null;
    return name === " " && button !== null && button === this.#keyboardFocus;
  }

  push(keys: () => KeyMap, priority: number, modal = false): () => void {
    const layer = { id: this.#next++, priority, modal, keys };
    this.#layers.push(layer);
    return () => {
      const index = this.#layers.indexOf(layer);
      if (index >= 0) {
        this.#layers.splice(index, 1);
      }
    };
  }

  handle(event: KeyboardEvent): boolean {
    if (event.defaultPrevented || event.isComposing) {
      return false;
    }
    const name = combo(event);
    if (!reaches(name, event.target) || this.#pressesButton(name, event.target)) {
      return false;
    }
    const ordered = [...this.#layers].sort((a, b) => b.priority - a.priority || b.id - a.id);
    const blocking = ordered.findIndex((layer) => layer.modal);
    const reachable = blocking >= 0 ? ordered.slice(0, blocking + 1) : ordered;
    const handler = reachable.map((layer) => layer.keys()[name]).find(Boolean);
    if (!handler) {
      return false;
    }
    event.preventDefault();
    handler(event);
    return true;
  }
}

export const keys = new KeyStack();
