import { $, bar, leader, range, still, thousands, wait, whenSeen } from "./util.js";

const LED = { on: "#55ff55", off: "#005500" };
const FILL = 104;

const STICK = `<rect x="70" y="0" width="80" height="70" fill="#aaaaaa"/>
  <rect x="86" y="20" width="16" height="16" fill="#0000aa"/><rect x="118" y="20" width="16" height="16" fill="#0000aa"/>
  <rect x="30" y="70" width="160" height="340" fill="#555555"/><rect x="38" y="78" width="144" height="324" fill="#aaaaaa"/>
  <rect x="58" y="150" width="104" height="44" fill="#0000aa"/><text x="110" y="178" text-anchor="middle" fill="#ffffff">CRATE</text>
  <rect x="58" y="230" width="${FILL}" height="10" fill="#555555"/><rect id="fill" x="58" y="230" width="0" height="10" fill="${LED.on}"/>
  <rect id="led" x="100" y="350" width="20" height="12" fill="${LED.off}"/>`;

function steps(library) {
  return [
    { label: "Checking the stick", value: '<span class="ok">FAT32, ok</span>' },
    { label: "Copying audio", copies: library.stick_tracks },
    { label: "Writing export.pdb", value: `<span class="hi">${library.stick_playlists} playlists</span>` },
    { label: "Beat grids and waveforms", value: '<span class="hi">ANLZ</span>' },
    { label: "Checking what was written", value: '<span class="ok">ok</span>' },
  ];
}

export function usb(library) {
  $("stick").innerHTML = STICK;
  const write = $("write");
  const led = $("led");
  const fill = $("fill");
  const narrow = innerWidth < 600;
  const width = narrow ? 16 : 30;
  const blocks = narrow ? 8 : 20;
  const plan = steps(library);
  const total = thousands(library.stick_tracks);
  const copiedAll = `${bar(1, 1, blocks)} <span class="hi">${total}${narrow ? "" : " tracks"}</span>`;
  const finished = plan.map(
    ({ label, value, copies }) => leader(label, width) + (copies ? copiedAll : value),
  );
  const command = '~ % <span class="hi">crate usb write</span>';
  const ready = '<span class="y">Ready for CDJs and XDJs.</span> Eject it and play.';

  function progress(done) {
    fill.setAttribute("width", ((FILL * done) / plan.length).toFixed(1));
  }

  function complete() {
    led.setAttribute("fill", LED.on);
    progress(plan.length);
    write.innerHTML = [command, ...finished, "", ready].join("\n") + '\n<span class="cursor"></span>';
  }

  async function run() {
    if (still) {
      complete();
      return;
    }
    const blink = setInterval(
      () => led.setAttribute("fill", led.getAttribute("fill") === LED.on ? LED.off : LED.on),
      140,
    );
    write.innerHTML = command;
    await wait(600);
    for (const [index, step] of plan.entries()) {
      const before = [command, ...finished.slice(0, index)];
      if (step.copies) {
        for (const done of range(blocks + 1)) {
          const copied = thousands(Math.round((done / blocks) * step.copies));
          write.innerHTML = [
            ...before,
            leader(step.label, width) + `${bar(done, blocks, blocks)} ${copied}`,
          ].join("\n");
          progress(index + done / blocks);
          await wait(1400 / blocks);
        }
      } else {
        write.innerHTML = [...before, finished[index]].join("\n");
        progress(index + 1);
        await wait(420);
      }
    }
    clearInterval(blink);
    complete();
  }

  $("written").textContent =
    `Crate writes ${total} tracks and ${library.stick_playlists} playlists onto the stick, ready for CDJs and XDJs.`;
  whenSeen($("usb").querySelector(".usbgrid"), run);
}
