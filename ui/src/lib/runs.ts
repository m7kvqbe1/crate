export function shifted(tracks: string[], paths: readonly string[], offset: -1 | 1): string[] {
  const moving = new Set(paths);
  const order = offset < 0 ? tracks : tracks.toReversed();
  const moved = order.reduce<string[]>((done, path) => {
    const last = done.at(-1);
    return moving.has(path) && last !== undefined && !moving.has(last)
      ? [...done.slice(0, -1), path, last]
      : [...done, path];
  }, []);
  return offset < 0 ? moved : moved.toReversed();
}

function numbered(name: string, number: number): string {
  return number === 1 ? name : `${name} ${number}`;
}

export function freeName(name: string, taken: string[]): string {
  const used = new Set(taken.map((each) => each.trim().toLowerCase()));
  const numbers = Array.from({ length: used.size + 1 }, (_, index) => index + 1);
  const free = numbers.find((number) => !used.has(numbered(name, number).trim().toLowerCase()));
  return numbered(name, free ?? 1);
}
