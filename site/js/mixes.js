import { $, clamp, ease, esc, hash, range, seeded, still, whenSeen } from "./util.js";

const BEAT = 24;
const STEP = 6;
const BARS = 420;
const MID = 600;
const SPEED = 44;
const CYCLE = { load: 0.5, sync: 2.2, blend: 2.6, cut: 0.9, hand: 0.6 };
const VERDICTS = { good: "#55ff55", fair: "#ffff55" };
const DECKS = { da: { letter: "A", colour: "#55ffff" }, db: { letter: "B", colour: "#ffff55" } };
const LAYOUTS = {
  wide: {
    x: 0,
    w: 1200,
    h: 360,
    da: 20,
    db: 205,
    sync: 188,
    meta: 0,
    chars: Infinity,
    pad: { half: 90, above: 16, h: 22 },
  },
  small: {
    x: 330,
    w: 540,
    h: 372,
    da: 20,
    db: 222,
    sync: 188,
    meta: 30,
    chars: 40,
    pad: { half: 170, above: 22, h: 30 },
  },
};

function tempo(track) {
  return track.tempo ?? track.bpm;
}

function wave(track) {
  const rand = seeded(hash(track.artist + track.title));
  return range(BARS).map((i) => {
    const kick = i % 4 === 0 ? 0.45 : 0;
    const section = 0.35 + 0.4 * Math.sin(i / 60 + rand() * 0.2) ** 2;
    return Math.min(1, section * (0.55 + rand() * 0.45) + kick * section);
  });
}

function ticks() {
  return range(BARS / 4)
    .map((b) => {
      const downbeat = b % 4 === 0;
      return `<rect x="${b * BEAT}" y="${downbeat ? 112 : 116}" width="2" height="${downbeat ? 10 : 6}" fill="${downbeat ? "#ffffff" : "#aaaaaa"}"/>`;
    })
    .join("");
}

function describe(transition) {
  const label = transition.label[0].toUpperCase() + transition.label.slice(1);
  const bars = transition.bars ? `, ${transition.bars} bars` : "";
  const reason = transition.reason ? `<br><span class="why">${esc(transition.reason)}</span>` : "";
  return `${label}${bars} · <span class="${transition.verdict}">${transition.verdict}</span>${reason}`;
}

function minutes(seconds) {
  const step = seconds > 2400 ? 10 : 5;
  return range(Math.floor(seconds / 60 / step) + 1).map((i) => i * step);
}

function timeline(mix, x) {
  const peak = Math.max(...mix.tracks.map((track) => track.energy));
  function level(track) {
    return (66 - (track.energy / peak) * 42).toFixed(1);
  }
  const steps = mix.tracks
    .map(
      (track) =>
        `${x(track.enters).toFixed(1)},${level(track)} ${x(track.leaves).toFixed(1)},${level(track)}`,
    )
    .join(" ");
  const tracks = mix.tracks
    .map(
      (track, i) =>
        `<rect x="${x(track.enters).toFixed(1)}" y="78" width="${(x(track.leaves) - x(track.enters)).toFixed(1)}" height="16" fill="${i % 2 ? "#5555ff" : "#00aaaa"}"/>`,
    )
    .join("");
  const transitions = mix.transitions
    .map(
      (transition) =>
        `<rect x="${x(transition.origin).toFixed(1)}" y="78" width="${Math.max(2, x(transition.end) - x(transition.origin)).toFixed(1)}" height="16" fill="#ffffff" opacity=".55"/>` +
        `<text x="${x(transition.swap).toFixed(1)}" y="72" text-anchor="middle" fill="${VERDICTS[transition.verdict] ?? "#aaaaaa"}">▼</text>`,
    )
    .join("");
  const labels = minutes(mix.seconds)
    .map(
      (minute) =>
        `<text x="${x(minute * 60)}" y="114" text-anchor="middle" fill="#aaaaaa">${String(minute).padStart(2, "0")}:00</text>`,
    )
    .join("");
  return `${tracks}${transitions}${labels}
    <polyline points="${steps}" fill="none" stroke="#aa00aa" stroke-width="3"/>
    <polyline id="arc" points="${steps}" fill="none" stroke="#ff55ff" stroke-width="3" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>
    <text x="20" y="16" fill="#ff55ff">energy</text>
    <rect id="head" x="20" y="24" width="2" height="74" fill="#ffffff"/>`;
}

function syncText(transition, a, b, sync, mixing, error) {
  if (sync < 0.02) {
    return `${tempo(b).toFixed(1)} → ${tempo(a).toFixed(1)} BPM`;
  }
  if (sync < 1) {
    return `syncing ${Math.round(((Math.abs(error) / BEAT) * (60000 / tempo(a))) / 4)} ms`;
  }
  if (mixing >= 1) {
    return "locked";
  }
  if (!transition.bars) {
    return `${transition.label} on the bar`;
  }
  return `${transition.label} · bar ${Math.min(transition.bars, 1 + Math.floor(mixing * transition.bars))} of ${transition.bars}`;
}

export function mixes(mix) {
  const view = LAYOUTS[innerWidth < 700 ? "small" : "wide"];
  const decks = $("decks");
  decks.setAttribute("viewBox", `${view.x} 0 ${view.w} ${view.h}`);
  decks.innerHTML =
    Object.entries(DECKS)
      .map(
        ([id, deck]) => `<g id="${id}" transform="translate(0 ${view[id]})">
          <text class="label" x="${view.x}" y="0" fill="${deck.colour}"></text>
          <text class="meta" x="${view.x + view.w}" y="${view.meta}" fill="#aaaaaa" text-anchor="end"></text>
          <g class="scroll"><g class="bars"></g><g class="grid">${ticks()}</g></g>
        </g>`,
      )
      .join("") +
    `<rect x="${MID - 1}" y="30" width="2" height="${view.h - 40}" fill="#ffffff"/>
     <rect x="${MID - view.pad.half}" y="${view.sync - view.pad.above}" width="${view.pad.half * 2}" height="${view.pad.h}" fill="#0000aa"/>
     <text id="sync" x="${MID}" y="${view.sync}" text-anchor="middle" fill="#aaaaaa"></text>`;
  function x(seconds) {
    return 20 + (seconds / mix.seconds) * 1160;
  }
  $("timeline").innerHTML = timeline(mix, x);
  $("mixinfo").textContent =
    `${mix.name} · ${Math.round(mix.seconds / 60)} min · ${mix.tracks.length} tracks · ${mix.report.lufs.toFixed(1)} LUFS · peak ${mix.report.peak_dbtp.toFixed(1)} dBTP`;

  const shown = mix.transitions.flatMap((transition, i) => (transition.verdict === "good" ? [i] : []));
  const parts = {
    da: $("da"),
    db: $("db"),
    sync: $("sync"),
    head: $("head"),
    arc: $("arc"),
    move: $("move"),
  };
  const state = { i: shown[0], at: 0, raf: 0, pausedAt: 0 };

  function load(id, track) {
    const deck = parts[id];
    const name = `${DECKS[id].letter}  ${track.artist} — ${track.title}`;
    deck.querySelector(".label").textContent =
      name.length > view.chars ? name.slice(0, view.chars - 1) + "…" : name;
    deck.querySelector(".meta").textContent = `${tempo(track).toFixed(1)} BPM  ${track.key}`;
    deck.querySelector(".bars").innerHTML = wave(track)
      .map((value, i) => {
        const height = Math.max(2, Math.round(value * 44));
        return `<rect x="${i * STEP}" y="${60 - height}" width="${STEP - 2}" height="${height * 2}" fill="${DECKS[id].colour}"/>`;
      })
      .join("");
  }

  function begin(i, now) {
    state.i = i;
    state.at = now;
    load("da", mix.tracks[i]);
    load("db", mix.tracks[i + 1]);
    parts.move.innerHTML = `${i + 1} → ${i + 2}  ${describe(mix.transitions[i])}`;
  }

  function draw(now) {
    const transition = mix.transitions[state.i];
    const a = mix.tracks[state.i];
    const b = mix.tracks[state.i + 1];
    const blend = transition.bars ? CYCLE.blend : CYCLE.cut;
    const t = (now - state.at) / 1000;
    const sync = ease(clamp((t - CYCLE.load) / CYCLE.sync));
    const mixing = clamp((t - CYCLE.load - CYCLE.sync) / blend);
    const offset = MID - ((t * SPEED) % (BEAT * 16)) - BEAT * 40;
    const error = (1 - sync) * (BEAT * 0.45 + (tempo(b) - tempo(a)) * 9);
    parts.da.querySelector(".scroll").setAttribute("transform", `translate(${offset.toFixed(1)} 16)`);
    parts.db
      .querySelector(".scroll")
      .setAttribute("transform", `translate(${(offset + error).toFixed(1)} 16)`);
    parts.sync.textContent = syncText(transition, a, b, sync, mixing, error);
    parts.sync.setAttribute("fill", sync >= 1 ? "#55ff55" : "#aaaaaa");
    parts.da.setAttribute("opacity", (1 - mixing * 0.65).toFixed(2));
    parts.db.setAttribute("opacity", (0.35 + Math.max(sync * 0.3, mixing * 0.65)).toFixed(2));
    const lead = CYCLE.load + CYCLE.sync;
    const at =
      t < lead
        ? a.enters + (transition.origin - a.enters) * clamp(t / lead)
        : transition.origin + (transition.end - transition.origin) * mixing;
    parts.head.setAttribute("x", x(at).toFixed(1));
    parts.arc.setAttribute("stroke-dashoffset", Math.max(0, 1 - (x(at) - 20) / 1160).toFixed(3));
    return t > lead + blend + CYCLE.hand;
  }

  function frame(now) {
    if (draw(now)) {
      begin(shown[(shown.indexOf(state.i) + 1) % shown.length], now);
    }
    state.raf = requestAnimationFrame(frame);
  }

  begin(shown[0], 0);
  if (still) {
    draw(((CYCLE.load + CYCLE.sync + CYCLE.blend) * 1000) / 2 + 1500);
    parts.arc.setAttribute("stroke-dashoffset", 0);
    return;
  }
  const visible = new IntersectionObserver((entries) => {
    const now = performance.now();
    if (entries.some((entry) => entry.isIntersecting)) {
      state.at += state.pausedAt ? now - state.pausedAt : now;
      state.pausedAt = 0;
      state.raf = requestAnimationFrame(frame);
      return;
    }
    if (state.raf) {
      cancelAnimationFrame(state.raf);
      state.raf = 0;
      state.pausedAt = now;
    }
  });
  whenSeen(decks, () => visible.observe(decks));
}
