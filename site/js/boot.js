import { $, bar, leader, range, still, thousands, wait } from "./util.js";

const STEPS = 10;

function lines(library, narrow) {
  const width = narrow ? 16 : 31;
  const tracks = thousands(library.tracks) + (narrow ? "" : " tracks");
  return [
    { text: `~ % <span class="hi">crate update</span>`, pause: 500 },
    { text: leader(narrow ? "Scanning" : "Scanning ~/Music", width) + `<span class="hi">${tracks}</span>` },
    { text: leader("Listening", width), progress: true },
    {
      text:
        leader(narrow ? "Beats, vocals" : "Beats, bars and vocals", width) + `<span class="ok">done</span>`,
    },
    { text: leader("Sorting", width) + `<span class="hi">${library.crates} crates</span>` },
  ];
}

function listening(text, step, narrow) {
  return text + bar(step, STEPS, STEPS) + (narrow ? "" : ` ${step * 10}%`);
}

export async function boot(library) {
  const narrow = innerWidth < 600;
  const log = $("log");
  const logo = $("logo");
  [...logo.querySelectorAll(".letter")].at(-1).addEventListener("animationend", () => logo.classList.add("landed"));
  const steps = lines(library, narrow);
  const finished = steps.map((line) => (line.progress ? listening(line.text, STEPS, narrow) : line.text));
  wait(1100).then(() => $("pitch").classList.add("on"));
  if (!still) {
    await wait(600);
    for (const [index, line] of steps.entries()) {
      const before = finished.slice(0, index);
      if (line.progress) {
        for (const step of range(STEPS + 1)) {
          log.innerHTML = [...before, listening(line.text, step, narrow)].join("\n");
          await wait(110);
        }
      } else {
        log.innerHTML = [...before, line.text].join("\n") + '<span class="cursor"></span>';
        await wait(line.pause ?? 260);
      }
    }
  }
  log.innerHTML = finished.join("\n") + '\n<span class="cursor"></span>';
}
