export const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

export function $(id) {
  return document.getElementById(id);
}

export function esc(text) {
  return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

export function seeded(start) {
  const state = { seed: start };
  return function next() {
    state.seed = (state.seed * 16807) % 2147483647;
    return (state.seed - 1) / 2147483646;
  };
}

export function hash(text) {
  return [...text].reduce((total, char) => (total * 31 + char.charCodeAt(0)) % 2147483646, 7) + 1;
}

export function ease(t) {
  return t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
}

export function clamp(t) {
  return Math.max(0, Math.min(1, t));
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}

export function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, still ? 0 : ms));
}

export function range(count) {
  return Array.from({ length: count }, (_, i) => i);
}

export function thousands(value) {
  return value.toLocaleString("en-GB");
}

export function leader(label, width) {
  return `${label} `.padEnd(width, ".") + " ";
}

export function bar(done, total, width) {
  const filled = Math.round((done / total) * width);
  return `<span class="ok">${"▓".repeat(filled)}</span>${"░".repeat(width - filled)}`;
}

export function whenSeen(element, start) {
  const seen = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        seen.disconnect();
        start();
      }
    },
    { rootMargin: "-35% 0px -35% 0px" },
  );
  seen.observe(element);
}
