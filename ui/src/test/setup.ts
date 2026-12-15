import "@testing-library/jest-dom/vitest";
import { afterAll, afterEach, beforeAll } from "vitest";
import { server } from "./server";

const playing = new WeakSet<HTMLMediaElement>();

Object.defineProperties(HTMLMediaElement.prototype, {
  paused: {
    configurable: true,
    get(this: HTMLMediaElement) {
      return !playing.has(this);
    },
  },
  play: {
    configurable: true,
    value(this: HTMLMediaElement) {
      playing.add(this);
      this.dispatchEvent(new Event("play"));
      return Promise.resolve();
    },
  },
  pause: {
    configurable: true,
    value(this: HTMLMediaElement) {
      if (playing.delete(this)) {
        this.dispatchEvent(new Event("pause"));
      }
    },
  },
  load: {
    configurable: true,
    value() {},
  },
});

Object.defineProperty(Element.prototype, "scrollIntoView", { configurable: true, value() {} });

class InertResizeObserver {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}

Object.defineProperty(globalThis, "ResizeObserver", { configurable: true, value: InertResizeObserver });

beforeAll(() => server.listen({ onUnhandledFrame: "error" }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());
