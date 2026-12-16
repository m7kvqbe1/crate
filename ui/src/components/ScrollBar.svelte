<script lang="ts">
  type Props = { target: HTMLElement | null; rows?: number; content?: HTMLElement | null };

  const ROW = 16;
  const { target, rows = 0, content = null }: Props = $props();
  const view = $state({ top: 0, height: 0, thumb: 0, room: 0, visible: false });
  const drag = $state({ active: false, offset: 0 });

  function measure(scroller: HTMLElement): void {
    const range = scroller.scrollHeight - scroller.clientHeight;
    const room = Math.max(0, scroller.clientHeight - ROW * 3);
    const cells = range > 0 ? Math.round(((scroller.scrollTop / range) * room) / ROW) : 0;
    Object.assign(view, {
      top: scroller.offsetTop,
      height: scroller.clientHeight,
      thumb: Math.min(cells * ROW, room),
      room,
      visible: range > 0,
    });
  }

  $effect(() => {
    const scroller = target;
    if (!scroller) {
      return;
    }
    void rows;
    const update = () => measure(scroller);
    const observer = new ResizeObserver(update);
    observer.observe(scroller);
    if (content) {
      observer.observe(content);
    }
    scroller.addEventListener("scroll", update, { passive: true });
    update();
    return () => {
      observer.disconnect();
      scroller.removeEventListener("scroll", update);
    };
  });

  function scrollBy(direction: number): void {
    target?.scrollBy({ top: direction * ROW * 3 });
  }

  function page(event: MouseEvent): void {
    if (!target || event.target !== event.currentTarget) {
      return;
    }
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    const direction = event.clientY - box.top < view.thumb ? -1 : 1;
    target.scrollBy({ top: direction * (target.clientHeight - ROW) });
  }

  function grab(event: PointerEvent): void {
    const thumb = event.currentTarget as HTMLElement;
    thumb.setPointerCapture(event.pointerId);
    drag.active = true;
    drag.offset = event.clientY - thumb.getBoundingClientRect().top;
  }

  function slide(event: PointerEvent): void {
    if (!drag.active || !target || !view.room) {
      return;
    }
    const track = (event.currentTarget as HTMLElement).parentElement?.getBoundingClientRect();
    const position = event.clientY - (track?.top ?? 0) - drag.offset;
    const share = Math.min(1, Math.max(0, position / view.room));
    target.scrollTop = share * (target.scrollHeight - target.clientHeight);
  }

  function release(): void {
    drag.active = false;
  }

  function keepFocus(event: MouseEvent): void {
    event.preventDefault();
  }
</script>

<div
  class="sbar"
  aria-hidden="true"
  style:top="{view.top}px"
  style:height="{view.height}px"
  style:visibility={view.visible ? "visible" : "hidden"}
>
  <button type="button" class="arrow" tabindex="-1" onmousedown={keepFocus} onclick={() => scrollBy(-1)}>
    ▲
  </button>
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
  <span class="track" onclick={page}>
    <span
      class="thumb"
      style:top="{view.thumb}px"
      onpointerdown={grab}
      onpointermove={slide}
      onpointerup={release}
      onpointercancel={release}
    >
      █
    </span>
  </span>
  <button type="button" class="arrow" tabindex="-1" onmousedown={keepFocus} onclick={() => scrollBy(1)}>
    ▼
  </button>
</div>

<style>
  .sbar {
    position: absolute;
    right: -5.5px;
    width: 8px;
    display: flex;
    flex-direction: column;
    z-index: 3;
  }

  .arrow {
    height: 16px;
    width: 8px;
    background: var(--cyan);
    color: var(--blue);
    overflow: hidden;
  }

  .track {
    flex: 1;
    position: relative;
    overflow: hidden;
    background: var(--blue)
      url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='8' height='4' shape-rendering='crispEdges'%3E%3Crect width='2' height='1' fill='%2300aaaa'/%3E%3Crect x='4' y='2' width='2' height='1' fill='%2300aaaa'/%3E%3Crect x='2' y='1' width='2' height='1' fill='%2300aaaa'/%3E%3Crect x='6' y='3' width='2' height='1' fill='%2300aaaa'/%3E%3C/svg%3E");
    cursor: pointer;
  }

  .thumb {
    position: absolute;
    left: 0;
    width: 8px;
    height: 16px;
    overflow: hidden;
    background: var(--blue);
    color: var(--lcyan);
    touch-action: none;
  }
</style>
