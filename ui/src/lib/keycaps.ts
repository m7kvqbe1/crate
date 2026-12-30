export type KeyPart = { text: string; key: boolean };

const CAP_PADDING = 2;
const MARKED = /\[((?:(?:Alt|Ctrl|Shift)\+|⌘)?(?:F1[0-2]|F[1-9]|Esc|Enter|Space|Tab|[^\s[\]]))\]/g;

export function keyParts(text: string): KeyPart[] {
  const pieces = text.split(MARKED);
  return pieces
    .map((piece, index) => ({ text: piece, key: index % 2 === 1 }))
    .filter((part) => part.text !== "");
}

export function keyWidth(text: string): number {
  return keyParts(text).reduce((sum, part) => sum + part.text.length + (part.key ? CAP_PADDING : 0), 0);
}
