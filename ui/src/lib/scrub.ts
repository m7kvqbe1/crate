import type { Attachment } from "svelte/attachments";

export function shareAt(element: Element, clientX: number): number {
  const box = element.getBoundingClientRect();
  return box.width ? Math.min(1, Math.max(0, (clientX - box.left) / box.width)) : 0;
}

export function scrub(onshare: (share: number) => void): Attachment<HTMLElement> {
  return (element) => {
    function press(event: PointerEvent): void {
      if (event.button === 0) {
        element.setPointerCapture(event.pointerId);
        onshare(shareAt(element, event.clientX));
      }
    }

    function drag(event: PointerEvent): void {
      if (event.buttons === 1) {
        onshare(shareAt(element, event.clientX));
      }
    }

    element.addEventListener("pointerdown", press);
    element.addEventListener("pointermove", drag);
    return () => {
      element.removeEventListener("pointerdown", press);
      element.removeEventListener("pointermove", drag);
    };
  };
}
