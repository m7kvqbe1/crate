export const ROW = 16;

const MARGIN = 20;

export type Rows = { from: number; to: number };

function clamp(value: number, low: number, high: number): number {
  return Math.min(high, Math.max(low, value));
}

export function rowsInView(count: number, top: number, height: number): Rows {
  const start = clamp(top, 0, Math.max(0, count * ROW - height));
  return {
    from: clamp(Math.floor(start / ROW) - MARGIN, 0, count),
    to: clamp(Math.ceil((start + height) / ROW) + MARGIN, 0, count),
  };
}

export function scrolledTo(index: number, top: number, height: number): number {
  const rowTop = index * ROW;
  if (rowTop < top) {
    return rowTop;
  }
  return Math.max(top, rowTop + ROW - height);
}

export function centred(index: number, height: number): number {
  return Math.max(0, (index - Math.floor(height / ROW / 2)) * ROW);
}
