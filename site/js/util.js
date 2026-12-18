export const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

export function $(id) {
  return document.getElementById(id);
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
