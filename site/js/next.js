import { $, esc, range, still, whenSeen } from "./util.js";

const C = 200;
const SLICE = Math.PI / 6;
const RINGS = [
  { letter: "B", inner: 132, outer: 192 },
  { letter: "A", inner: 74, outer: 132 },
];
const FILLS = { seed: "#ffff55", hover: "#ffffff", near: "#00aa00", far: "#0000aa" };
const INKS = { seed: "#000000", hover: "#000000", near: "#ffffff", far: "#5555ff" };
const ENERGY = { lifts: "↗ lifts", holds: "→ holds", drops: "↘ drops" };
const EVERY = 7000;

function point(radius, angle) {
  return `${(C + radius * Math.sin(angle)).toFixed(2)} ${(C - radius * Math.cos(angle)).toFixed(2)}`;
}

function segment(inner, outer, from, to) {
  return `M${point(outer, from)} A${outer} ${outer} 0 0 1 ${point(outer, to)} L${point(inner, to)} A${inner} ${inner} 0 0 0 ${point(inner, from)}Z`;
}

function wheel() {
  const rings = RINGS.map(({ letter, inner, outer }) =>
    range(12)
      .map((i) => {
        const key = `${i === 0 ? 12 : i}${letter}`;
        const from = i * SLICE - SLICE / 2;
        const middle = (inner + outer) / 2;
        return `<g class="key" data-key="${key}">
          <path d="${segment(inner, outer, from + 0.012, from + SLICE - 0.012)}" fill="#0000aa" stroke="#55ffff" stroke-width="1.5"/>
          <text x="${(C + middle * Math.sin(i * SLICE)).toFixed(1)}" y="${(C - middle * Math.cos(i * SLICE) + 5).toFixed(1)}" text-anchor="middle">${key}</text>
        </g>`;
      })
      .join(""),
  ).join("");
  return `${rings}<text id="wkey" x="${C}" y="${C - 4}" text-anchor="middle" fill="#ffff55" style="font-size:32px"></text>
    <text id="wbpm" x="${C}" y="${C + 22}" text-anchor="middle" fill="#aaaaaa"></text>`;
}

function compatible(key) {
  const number = parseInt(key, 10);
  const letter = key.slice(-1);
  function wrap(value) {
    return ((value + 11) % 12) + 1;
  }
  return new Set([
    `${wrap(number - 1)}${letter}`,
    `${wrap(number + 1)}${letter}`,
    `${number}${letter === "A" ? "B" : "A"}`,
  ]);
}

function role(key, seed, hover, near) {
  if (key === seed) {
    return "seed";
  }
  if (key === hover) {
    return "hover";
  }
  return near.has(key) ? "near" : "far";
}

function suggestion([score, artist, title, bpm, key, move, tempo, energy]) {
  return `<div class="r" data-key="${esc(key)}">
    <span class="sc">${score.toFixed(2)}</span><span>${esc(artist)} — ${esc(title)}</span><span>${bpm.toFixed(1)}</span>
    <span class="k">${esc(key)}</span><span class="t">${esc(move)}, ${esc(tempo)}</span><span class="e">${ENERGY[energy] ?? esc(energy)}</span>
  </div>`;
}

export function next(seeds) {
  const svg = $("wheel");
  svg.innerHTML = wheel();
  const keys = [...svg.querySelectorAll(".key")];
  const tabs = $("seeds");
  tabs.innerHTML = seeds
    .map(
      (seed, i) =>
        `<button type="button" role="tab" id="seed${i}" aria-controls="nextrows" aria-selected="false" tabindex="-1">${esc(seed.title)}</button>`,
    )
    .join("");
  const buttons = [...tabs.children];
  const rows = $("nextrows");
  const state = { i: 0, timer: 0, shown: [], cycling: !still };

  function paint(seed, hover) {
    const near = compatible(seed);
    keys.forEach((group) => {
      const found = role(group.dataset.key, seed, hover, near);
      group.querySelector("path").setAttribute("fill", FILLS[found]);
      group.querySelector("text").setAttribute("fill", INKS[found]);
    });
  }

  function show(i) {
    const seed = seeds[i];
    state.i = i;
    buttons.forEach((button, j) => {
      button.setAttribute("aria-selected", String(j === i));
      button.tabIndex = j === i ? 0 : -1;
    });
    rows.setAttribute("aria-labelledby", `seed${i}`);
    $("after").textContent =
      `After ${seed.artist} — ${seed.title}  ·  ${seed.bpm.toFixed(1)} BPM  ${seed.key}`;
    $("wkey").textContent = seed.key;
    $("wbpm").textContent = `${seed.bpm.toFixed(1)} BPM`;
    paint(seed.key);
    state.shown.forEach(clearTimeout);
    rows.innerHTML = seed.next.map(suggestion).join("");
    state.shown = [...rows.children].map((row, j) =>
      setTimeout(() => row.classList.add("on"), still ? 0 : 120 + j * 110),
    );
    [...rows.children].forEach((row) => {
      row.addEventListener("pointerenter", () => paint(seed.key, row.dataset.key));
      row.addEventListener("pointerleave", () => paint(seed.key));
    });
  }

  function hold() {
    state.cycling = false;
    clearInterval(state.timer);
  }

  function pick(i) {
    hold();
    show(i);
    buttons[i].focus();
  }

  tabs.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (button) {
      pick(buttons.indexOf(button));
    }
  });
  tabs.addEventListener("keydown", (event) => {
    const moves = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };
    const ends = { Home: 0, End: seeds.length - 1 };
    if (event.key in moves) {
      event.preventDefault();
      pick((state.i + moves[event.key] + seeds.length) % seeds.length);
    }
    if (event.key in ends) {
      event.preventDefault();
      pick(ends[event.key]);
    }
  });

  show(0);
  whenSeen($("next").querySelector(".nextgrid"), () => {
    const visible = new IntersectionObserver((entries) => {
      clearInterval(state.timer);
      if (state.cycling && entries.some((entry) => entry.isIntersecting)) {
        state.timer = setInterval(() => show((state.i + 1) % seeds.length), EVERY);
      }
    });
    visible.observe($("next"));
    if (state.cycling) {
      show(0);
    }
  });
  $("next").querySelector(".nextgrid").addEventListener("focusin", hold);
  $("next").querySelector(".nextgrid").addEventListener("pointerenter", hold);
}
