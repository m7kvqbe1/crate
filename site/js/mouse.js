const CELL = { w: 8, h: 16 };

export function mouse() {
  if (!matchMedia("(pointer: fine)").matches) {
    return;
  }
  const block = document.createElement("div");
  block.className = "mouse";
  block.setAttribute("aria-hidden", "true");
  document.body.append(block);
  document.body.classList.add("text-mouse");

  function hide() {
    block.style.transform = "";
  }

  addEventListener(
    "mousemove",
    (event) => {
      const home = document.querySelector("dialog[open]") ?? document.body;
      if (block.parentElement !== home) {
        home.append(block);
      }
      const x = Math.floor(event.clientX / CELL.w) * CELL.w;
      const y = Math.floor(event.clientY / CELL.h) * CELL.h;
      block.style.transform = `translate(${x}px, ${y}px)`;
    },
    { passive: true },
  );
  document.documentElement.addEventListener("mouseleave", hide);
  addEventListener("blur", hide);
}
