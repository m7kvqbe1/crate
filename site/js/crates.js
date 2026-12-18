import { $, clamp, ease, esc, lerp, range, seeded, still, thousands, whenSeen } from "./util.js";

const CELL = 14;
const DOT = 11;
const BOX = { w: 360, h: 210 };
const LISTEN = 2.6;
const SORT = 3200;
const ROW = 40;
const POINT = matchMedia("(hover: hover)").matches ? "hover" : "tap";
const DRAW = { from: 0.5, span: 0.3 };

function layout(crates) {
  const columns = innerWidth < 700 ? 1 : 3;
  const width = columns === 3 ? 1200 : 400;
  const height = Math.ceil(crates.length / columns) * (BOX.h + 40) + 20;
  const boxes = crates.map((crate, i) => ({
    ...crate,
    x: 20 + (i % columns) * (BOX.w + 30),
    y: 30 + Math.floor(i / columns) * (BOX.h + 40),
  }));
  return { width, height, boxes };
}

function slots(boxes) {
  return boxes.flatMap((box, b) => {
    const columns = Math.floor((BOX.w - 28) / CELL);
    return box.tracks.map(([artist, title, bpm, key], k) => ({
      box: b,
      k,
      sx: box.x + 14 + (k % columns) * CELL,
      sy: box.y + 22 + Math.floor(k / columns) * CELL,
      track: { artist, title, bpm: bpm.toFixed(1), key, crate: box.name },
    }));
  });
}

function show(track) {
  const hover = $("hover");
  hover.querySelector(".name").textContent = track ? `${track.artist} — ${track.title}` : "";
  hover.querySelector(".meta").textContent = track ? `${track.bpm} BPM · ${track.key} · ${track.crate}` : "";
}

function row(track) {
  const tail = ` ${track.bpm} ${track.key.padStart(3)}`;
  const head = `${track.artist} — ${track.title}`;
  const room = ROW - tail.length;
  return (head.length > room ? head.slice(0, room - 1) + "…" : head).padEnd(room) + tail;
}

function frame(box, b) {
  return `<g class="crate" data-b="${b}" opacity="0">
    <rect x="${box.x}" y="${box.y}" width="${BOX.w}" height="${BOX.h}" fill="none" stroke="${box.colour}" stroke-width="2" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>
    <rect x="${box.x + 12}" y="${box.y - 10}" width="${(box.name.length + 2) * 8 + 8}" height="20" fill="#0000aa"/>
    <text x="${box.x + 20}" y="${box.y + 5}" fill="${box.colour}">${esc(box.name)}</text>
    <text class="picks" x="${box.x + 14}" y="${box.y + BOX.h - 62}" fill="#aaaaaa" xml:space="preserve"></text>
    <text x="${box.x + BOX.w - 14}" y="${box.y + BOX.h - 10}" fill="#aaaaaa" text-anchor="end">${box.bpm} BPM · ${box.count} tracks</text>
  </g>`;
}

export function crates(data, library) {
  const field = $("field");
  const { width, height, boxes } = layout(data);
  field.setAttribute("viewBox", `0 0 ${width} ${height}`);
  const base = slots(boxes);
  field.innerHTML =
    boxes.map(frame).join("") +
    base
      .map(
        (_, i) =>
          `<rect class="dot" data-i="${i}" width="${DOT}" height="${DOT}" fill="#555555" stroke-width="2"/>`,
      )
      .join("");
  const rects = [...field.querySelectorAll(".dot")];
  const groups = [...field.querySelectorAll(".crate")];
  const stagger = (1 - DRAW.from - DRAW.span) / Math.max(1, groups.length - 1);
  const picks = boxes.map((_, b) =>
    base
      .filter((dot) => dot.box === b)
      .slice(0, 3)
      .map((dot) => row(dot.track)),
  );
  const state = { phase: "idle", start: 0, sortAt: 0, seed: 7, raf: 0, started: false, dots: base };

  function scatter() {
    const rand = seeded(state.seed);
    state.seed += 1;
    state.dots = base.map((dot) => ({
      ...dot,
      x0: 8 + rand() * (width - 24),
      y0: 8 + rand() * (height - 24),
      phase: rand() * Math.PI * 2,
      speed: 0.4 + rand() * 0.8,
      delay: rand() * 0.35,
      mx: boxes[dot.box].x + BOX.w / 2 + (rand() - 0.5) * 120,
      my: boxes[dot.box].y + BOX.h / 2 + (rand() - 0.5) * 80,
      order: rand(),
    }));
  }

  function sorted(now) {
    const progress = { idle: 0, sorting: Math.min(1, (now - state.sortAt) / SORT), sorted: 1 };
    return progress[state.phase];
  }

  function colour(dot, drift, t, landing) {
    if (landing) {
      return "#ffffff";
    }
    if (t > 0.3) {
      return boxes[dot.box].colour;
    }
    if (state.phase !== "idle") {
      return "#aaaaaa";
    }
    const heardAt = dot.order * (LISTEN - 0.4);
    if (drift < heardAt) {
      return "#555555";
    }
    return drift < heardAt + 0.15 ? "#ffffff" : "#aaaaaa";
  }

  function place(now) {
    const drift = (now - state.start) / 1000;
    const sort = sorted(now);
    rects.forEach((rect, i) => {
      const dot = state.dots[i];
      const wx = dot.x0 + Math.sin(drift * dot.speed + dot.phase) * 14;
      const wy = dot.y0 + Math.cos(drift * dot.speed * 0.8 + dot.phase) * 10;
      const t = clamp((sort - dot.delay) / 0.65);
      const gather = ease(Math.min(1, t * 1.6));
      const settle = ease(Math.max(0, (t - 0.45) / 0.55));
      rect.setAttribute("x", lerp(lerp(wx, dot.mx, gather), dot.sx, settle).toFixed(1));
      rect.setAttribute("y", lerp(lerp(wy, dot.my, gather), dot.sy, settle).toFixed(1));
      rect.setAttribute("fill", colour(dot, drift, t, settle > 0.9 && settle < 1));
    });
    groups.forEach((group, b) => {
      const show = clamp((sort - DRAW.from - b * stagger) / DRAW.span);
      group.setAttribute("opacity", show > 0 ? 1 : 0);
      group.firstElementChild.setAttribute("stroke-dashoffset", (1 - show).toFixed(3));
      group.firstElementChild.setAttribute("stroke-dasharray", show < 1 ? "1" : "none");
      group.querySelectorAll("text").forEach((text) => text.setAttribute("opacity", show > 0.8 ? 1 : 0));
      const typed = clamp((sort - 0.8) / 0.2).toFixed(2);
      const target = group.querySelector(".picks");
      if (target.dataset.typed !== typed) {
        target.dataset.typed = typed;
        target.innerHTML = picks[b]
          .map(
            (text, i) =>
              `<tspan x="${boxes[b].x + 14}" dy="${i ? 18 : 0}">${esc(text.slice(0, Math.round(text.length * typed)))}</tspan>`,
          )
          .join("");
      }
    });
    const heard = Math.min(library.tracks, Math.round((drift / (LISTEN - 0.2)) * library.tracks));
    const counts = {
      idle: `Listening… ${thousands(heard)} of ${thousands(library.tracks)} tracks`,
      sorting: "Sorting into crates…",
      sorted: `${boxes.length} of ${library.crates} crates · ${POINT} a track`,
    };
    const count = $("count");
    if (count.textContent !== counts[state.phase]) {
      count.textContent = counts[state.phase];
    }
  }

  function loop(now) {
    if (state.phase === "idle" && now - state.start > LISTEN * 1000) {
      state.phase = "sorting";
      state.sortAt = now;
    }
    if (state.phase === "sorting" && sorted(now) >= 1) {
      state.phase = "sorted";
    }
    place(now);
    if (state.phase !== "sorted") {
      state.raf = requestAnimationFrame(loop);
    }
  }

  function run() {
    state.started = true;
    cancelAnimationFrame(state.raf);
    scatter();
    if (still) {
      state.phase = "sorted";
      place(performance.now());
      return;
    }
    state.phase = "idle";
    state.start = performance.now();
    state.raf = requestAnimationFrame(loop);
  }

  function clear() {
    show(null);
    rects.forEach((rect) => rect.setAttribute("stroke", "none"));
  }

  field.addEventListener("pointermove", (event) => {
    const hit = event.target.closest(".dot");
    show(hit && state.phase === "sorted" ? state.dots[Number(hit.dataset.i)].track : null);
    rects.forEach((rect) => rect.setAttribute("stroke", rect === hit ? "#ffffff" : "none"));
  });
  field.addEventListener("pointerleave", clear);
  whenSeen(field, () => state.started || run());

  return function resort() {
    $("crates").scrollIntoView();
    clear();
    run();
  };
}
