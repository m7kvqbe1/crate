export type Hotkey = { before: string; key: string; after: string };

function unescaped(text: string): string {
  return text.replaceAll("&&", "&");
}

export function hotkey(label: string): Hotkey {
  const marker = [...label.matchAll(/&&|&(?=.)/g)].find(([match]) => match === "&")?.index;
  if (marker === undefined) {
    return { before: unescaped(label), key: "", after: "" };
  }
  return {
    before: unescaped(label.slice(0, marker)),
    key: label.charAt(marker + 1),
    after: unescaped(label.slice(marker + 2)),
  };
}

export function literal(text: string): string {
  return text.replaceAll("&", "&&");
}
