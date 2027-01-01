export type Tip = { title: string; text: string };

export const TIP_MS = 25_000;

export const TIPS: Tip[] = [
  {
    title: "What a crate is",
    text: "Crate listens to every track and groups the ones that sound alike. Each crate is named after what stands out in it, such as Soulful, Jazzy.",
  },
  {
    title: "You stay in charge",
    text: "Rename a crate, move tracks between crates or merge two. Later builds keep your changes.",
  },
  {
    title: "Runs and mixes",
    text: "On a track, [F3] shows what goes next. Chain tracks into a run, then [F5] on the Runs tab makes it into a mix.",
  },
  {
    title: "Getting it to the decks",
    text: "Every build writes a rekordbox library: the Library tab says where. The USB tab writes your crates straight to a stick.",
  },
];

export function wrapped(index: number, length: number): number {
  return ((index % length) + length) % length;
}
