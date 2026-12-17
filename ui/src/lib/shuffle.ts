export type Random = () => number;

function byKey<T>(keyed: readonly (readonly [number, T])[]): T[] {
  return [...keyed].sort(([a], [b]) => a - b).map(([, item]) => item);
}

export function shuffled<T>(items: readonly T[], random: Random): T[] {
  return byKey(items.map((item) => [random(), item] as const));
}

export function slotted<T>(kept: readonly T[], added: readonly T[], random: Random): T[] {
  const slots = kept.length + 1;
  return byKey([
    ...kept.map((item, index) => [index + 1, item] as const),
    ...added.map((item) => [random() * slots, item] as const),
  ]);
}

function without(paths: readonly string[], path: string): string[] {
  return paths.filter((other) => other !== path);
}

export function around(path: string, queue: readonly string[], random: Random): string[] {
  return [path, ...shuffled(without(queue, path), random)];
}

export function rearrange(
  order: readonly string[],
  current: string,
  queue: readonly string[],
  random: Random,
): string[] {
  const listed = new Set(queue);
  const kept = order.filter((path) => listed.has(path));
  const played = kept.slice(0, kept.indexOf(current) + 1);
  const ordered = new Set(order);
  const added = queue.filter((path) => !ordered.has(path));
  return [...played, ...slotted(kept.slice(played.length), added, random)];
}

export function pick(
  order: readonly string[],
  current: string,
  path: string,
  queue: readonly string[],
  random: Random,
): string[] {
  const kept = rearrange(order, current, queue, random);
  const played = kept.slice(0, kept.indexOf(current) + 1);
  return [...without(played, path), path, ...without(kept.slice(played.length), path)];
}
