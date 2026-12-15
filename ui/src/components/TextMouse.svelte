<script lang="ts">
  const position = $state({ x: -16, y: -16 });

  $effect(() => {
    const follow = (event: MouseEvent) => {
      position.x = Math.floor(event.clientX / 8) * 8;
      position.y = Math.floor(event.clientY / 16) * 16;
    };
    window.addEventListener("mousemove", follow, { passive: true });
    return () => window.removeEventListener("mousemove", follow);
  });
</script>

<div class="mouse" aria-hidden="true" style:transform="translate({position.x}px, {position.y}px)"></div>

<style>
  .mouse {
    position: fixed;
    left: 0;
    top: 0;
    width: 8px;
    height: 16px;
    background: var(--white);
    mix-blend-mode: difference;
    pointer-events: none;
    z-index: 100;
  }
</style>
