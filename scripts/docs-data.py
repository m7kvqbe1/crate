import argparse
import json
import re
from pathlib import Path

from crate import cli
from crate.mix import plan

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "_data"
ARCS = ROOT / "docs" / "img" / "arcs"
BARS = 24
BAR_STEP = 4
ARC_HEIGHT = 32
STATED_DEFAULT = re.compile(r"\s*\(default: [^)]*\)$")


def placeholder(action: argparse.Action) -> str:
    name = action.metavar or action.dest.upper()
    return {"+": f"{name} ...", "?": f"[{name}]"}.get(action.nargs, name)


def spelled(action: argparse.Action) -> str:
    if not action.option_strings:
        return placeholder(action)
    flag = action.option_strings[-1]
    return flag if action.nargs == 0 else f"{flag} {placeholder(action)}"


def default(action: argparse.Action) -> str | None:
    value = action.default
    if value in (None, False, argparse.SUPPRESS) or action.nargs == 0:
        return None
    return f"{value:g}" if isinstance(value, float) else str(value)


def option(action: argparse.Action, sub: argparse.ArgumentParser) -> dict:
    explained = sub._get_formatter()._expand_help(action) if action.help else ""
    stated = default(action)
    return {
        "name": spelled(action),
        "default": stated,
        "choices": [str(choice) for choice in action.choices] if action.choices else [],
        "help": (STATED_DEFAULT.sub("", explained) if stated is not None else explained).rstrip("."),
    }


def usage_part(action: argparse.Action, groups: dict[argparse.Action, argparse._MutuallyExclusiveGroup]) -> str | None:
    group = groups.get(action)
    if group is None:
        return f"[{spelled(action)}]" if action.option_strings else spelled(action)
    members = group._group_actions
    if members[0] is not action:
        return None
    choice = " | ".join(member.metavar or member.dest.upper() if not member.option_strings else spelled(member) for member in members)
    return f"({choice})" if group.required else f"[{choice}]"


def command(sub: argparse.ArgumentParser, summary: str) -> dict:
    actions = [action for action in sub._actions if not isinstance(action, argparse._HelpAction)]
    groups = {action: group for group in sub._mutually_exclusive_groups for action in group._group_actions}
    parts = [usage_part(action, groups) for action in actions]
    return {"help": summary, "usage": [part for part in parts if part], "options": [option(action, sub) for action in actions]}


def commands() -> dict[str, dict]:
    subparsers = next(action for action in cli.parser()._actions if isinstance(action, argparse._SubParsersAction))
    return {name: command(sub, cli.COMMANDS[name].help) for name, sub in subparsers.choices.items()}


def energy(points: tuple[tuple[float, float], ...], place: float) -> float:
    after = next((index for index, (at, _) in enumerate(points) if at >= place), len(points) - 1)
    if after == 0:
        return points[0][1]
    (x0, y0), (x1, y1) = points[after - 1], points[after]
    return y0 + (y1 - y0) * (place - x0) / (x1 - x0)


def arc_svg(name: str, points: tuple[tuple[float, float], ...]) -> str:
    heights = [max(2, round(energy(points, index / (BARS - 1)) * ARC_HEIGHT / 2) * 2) for index in range(BARS)]
    bars = "".join(
        f'<rect x="{index * BAR_STEP}" y="{ARC_HEIGHT - height}" width="{BAR_STEP - 1}" height="{height}" fill="#55ffff"/>'
        for index, height in enumerate(heights)
    )
    width = BARS * BAR_STEP
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {ARC_HEIGHT}" width="{width * 2}" height="{ARC_HEIGHT * 2}" '
        f'shape-rendering="crispEdges"><title>Energy across the {name} arc</title>'
        f'<rect x="0" y="{ARC_HEIGHT - 1}" width="{width}" height="1" fill="#00aaaa"/>{bars}</svg>\n'
    )


def files() -> dict[Path, str]:
    arcs = {ARCS / f"{name}.svg": arc_svg(name, points) for name, points in plan.ARCS.items()}
    return {DATA / "commands.json": json.dumps(commands(), indent=2, ensure_ascii=False) + "\n", **arcs}


def main() -> None:
    for path, text in files().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
