export type Losing = { unsaved: boolean; stick: string | null; mixing: boolean; updating: boolean };

type Loss = { reason: string; warning: string };

function losses(losing: Losing): Loss[] {
  const all: [boolean, Loss][] = [
    [
      losing.unsaved,
      { reason: "unsaved changes", warning: "You have unsaved changes. Save them before you go?" },
    ],
    [
      losing.stick !== null,
      {
        reason: "a stick being written",
        warning: `${losing.stick} is still being written. If you quit now, it may hold a half-written track, so write it again before you play from it.`,
      },
    ],
    [
      losing.mixing,
      {
        reason: "a mix being made",
        warning: "A mix is still being made. If you quit now, you'll need to make it again.",
      },
    ],
    [
      losing.updating,
      {
        reason: "a library update",
        warning:
          "Your library is still being updated. If you quit now, the next update picks up where this one stopped.",
      },
    ],
  ];
  return all.filter(([applies]) => applies).map(([, loss]) => loss);
}

function listed(items: string[]): string {
  return [items.slice(0, -1).join(", "), ...items.slice(-1)].filter(Boolean).join(" and ");
}

export function quitReason(losing: Losing): string | null {
  return listed(losses(losing).map((loss) => loss.reason)) || null;
}

export function quitMessage(losing: Losing): string {
  return (
    losses(losing)
      .map((loss) => loss.warning)
      .join(" ") || "Quit Crate?"
  );
}
