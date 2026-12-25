import { describe as group, expect, it, vi } from "vitest";
import { combo, KeyStack, PRIORITY } from "./keys";

function press(
  key: string,
  init: KeyboardEventInit = {},
  target: EventTarget = document.body,
): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...init });
  Object.defineProperty(event, "target", { value: target });
  return event;
}

function focused(kind: "checkbox" | "radio" | "log"): HTMLElement {
  if (kind === "log") {
    const log = document.createElement("div");
    log.setAttribute("role", "log");
    return log;
  }
  const input = document.createElement("input");
  input.type = kind;
  return input;
}

group("combo", () => {
  it.each([
    [{ key: "ArrowDown", code: "ArrowDown" }, "ArrowDown"],
    [{ key: "ArrowDown", code: "ArrowDown", shiftKey: true }, "Shift+ArrowDown"],
    [{ key: "N", code: "KeyN", shiftKey: true }, "N"],
    [{ key: " ", code: "Space" }, " "],
    [{ key: "ç", code: "KeyC", altKey: true }, "Alt+C"],
    [{ key: "a", code: "KeyA", metaKey: true }, "Meta+a"],
    [{ key: "Tab", code: "Tab", shiftKey: true }, "Shift+Tab"],
    [{ key: "F2", code: "F2" }, "F2"],
    [{ key: "-", code: "Minus", metaKey: true }, "Meta+-"],
    [{ key: "=", code: "Equal", metaKey: true }, "Meta+="],
    [{ key: "+", code: "Equal", metaKey: true, shiftKey: true }, "Meta++"],
    [{ key: "0", code: "Digit0", metaKey: true }, "Meta+0"],
    [{ key: "N", code: "KeyN" }, "n"],
    [{ key: "o", code: "KeyO", shiftKey: true }, "O"],
    [{ key: "A", code: "KeyA", metaKey: true }, "Meta+a"],
    [{ key: "q", code: "KeyA" }, "q"],
  ])("names %j as %s", (event, name) => {
    expect(combo({ altKey: false, ctrlKey: false, metaKey: false, shiftKey: false, ...event })).toBe(name);
  });
});

group("KeyStack", () => {
  it("lets the highest priority layer answer first", () => {
    const stack = new KeyStack();
    const app = vi.fn();
    const view = vi.fn();
    stack.push(() => ({ n: view }), PRIORITY.view);
    stack.push(() => ({ n: app, p: app }), PRIORITY.app);
    stack.handle(press("n"));
    stack.handle(press("p"));
    expect(view).toHaveBeenCalledTimes(1);
    expect(app).toHaveBeenCalledTimes(1);
  });

  it("stops at a modal layer", () => {
    const stack = new KeyStack();
    const app = vi.fn();
    stack.push(() => ({ n: app }), PRIORITY.app);
    stack.push(() => ({ Escape: vi.fn() }), PRIORITY.dialog, true);
    expect(stack.handle(press("n"))).toBe(false);
    expect(app).not.toHaveBeenCalled();
  });

  it("forgets a layer once it is removed", () => {
    const stack = new KeyStack();
    const handler = vi.fn();
    const remove = stack.push(() => ({ n: handler }), PRIORITY.view);
    remove();
    remove();
    expect(stack.handle(press("n"))).toBe(false);
  });

  it("reads the map each time so handlers see fresh state", () => {
    const stack = new KeyStack();
    const seen: string[] = [];
    const state = { label: "first" };
    stack.push(() => ({ n: () => seen.push(state.label) }), PRIORITY.view);
    stack.handle(press("n"));
    state.label = "second";
    stack.handle(press("n"));
    expect(seen).toEqual(["first", "second"]);
  });

  it.each([
    ["n", false],
    [" ", false],
    ["Escape", true],
    ["ArrowDown", true],
    ["F9", true],
  ])("while typing, %j reaches the app: %s", (key, reaches) => {
    const stack = new KeyStack();
    const handler = vi.fn();
    stack.push(() => ({ [key]: handler }), PRIORITY.view);
    stack.handle(press(key, {}, document.createElement("input")));
    expect(handler).toHaveBeenCalledTimes(reaches ? 1 : 0);
  });

  it.each([
    ["Meta+f", true, { metaKey: true }],
    ["Ctrl+f", false, { ctrlKey: true }],
    ["f", false, {}],
  ])("on a field that passes Meta+f on, %s reaches the app: %s", (name, reaches, init) => {
    const stack = new KeyStack();
    const handler = vi.fn();
    stack.push(() => ({ [name]: handler }), PRIORITY.app);
    const input = document.createElement("input");
    input.dataset.passes = "Meta+f";
    stack.handle(press("f", init, input));
    expect(handler).toHaveBeenCalledTimes(reaches ? 1 : 0);
  });

  it.each([
    ["text", false],
    ["search", false],
    ["number", false],
    ["radio", true],
    ["checkbox", true],
  ])("on an input of type %s, letters reach the app: %s", (type, reaches) => {
    const stack = new KeyStack();
    const handler = vi.fn();
    stack.push(() => ({ "Alt+F": handler }), PRIORITY.dialog);
    const input = document.createElement("input");
    input.type = type;
    stack.handle(press("ƒ", { code: "KeyF", altKey: true }, input));
    expect(handler).toHaveBeenCalledTimes(reaches ? 1 : 0);
  });

  it.each([
    ["checkbox", " ", false],
    ["radio", " ", false],
    ["checkbox", "n", true],
    ["checkbox", "ArrowDown", true],
    ["radio", "ArrowDown", false],
    ["radio", "ArrowUp", false],
    ["radio", "ArrowLeft", false],
    ["radio", "ArrowRight", false],
    ["log", "ArrowDown", false],
    ["log", "ArrowUp", false],
    ["log", "PageDown", false],
    ["log", "PageUp", false],
    ["log", "Home", false],
    ["log", "End", false],
    ["log", " ", true],
    ["log", "n", true],
  ] as const)("on a %s, %j reaches the app: %s", (kind, key, reaches) => {
    const stack = new KeyStack();
    const handler = vi.fn();
    stack.push(() => ({ [key]: handler }), PRIORITY.app);
    stack.handle(press(key, {}, focused(kind)));
    expect(handler).toHaveBeenCalledTimes(reaches ? 1 : 0);
  });

  it.each([
    ["keydown", " ", false],
    ["keydown", "n", true],
    ["keydown", "Enter", true],
    ["pointerdown", " ", true],
    ["pointerdown", "n", true],
  ] as const)("on a button focused after a %s, %j reaches the app: %s", (cause, key, reaches) => {
    const stack = new KeyStack();
    const stop = stack.watch(window);
    const handler = vi.fn();
    stack.push(() => ({ [key]: handler }), PRIORITY.app);
    const button = document.createElement("button");
    const label = document.createElement("span");
    button.append(label);
    document.body.append(button);
    button.dispatchEvent(new Event(cause, { bubbles: true }));
    button.focus();
    stack.handle(press(key, {}, label));
    button.remove();
    stop();
    expect(handler).toHaveBeenCalledTimes(reaches ? 1 : 0);
  });

  it("gives Space back to the button once the keyboard moves focus to it", () => {
    const stack = new KeyStack();
    const stop = stack.watch(window);
    const handler = vi.fn();
    stack.push(() => ({ " ": handler }), PRIORITY.app);
    const [clicked, tabbed] = [document.createElement("button"), document.createElement("button")];
    document.body.append(clicked, tabbed);
    clicked.dispatchEvent(new Event("pointerdown", { bubbles: true }));
    clicked.focus();
    tabbed.dispatchEvent(new Event("keydown", { bubbles: true }));
    tabbed.focus();
    stack.handle(press(" ", {}, tabbed));
    clicked.remove();
    tabbed.remove();
    stop();
    expect(handler).not.toHaveBeenCalled();
  });

  it("prevents the browser default only when it handles the key", () => {
    const stack = new KeyStack();
    stack.push(() => ({ n: vi.fn() }), PRIORITY.view);
    const handled = press("n");
    const ignored = press("q");
    stack.handle(handled);
    stack.handle(ignored);
    expect([handled.defaultPrevented, ignored.defaultPrevented]).toEqual([true, false]);
  });
});
