import sys
from html import escape
from pathlib import Path

VERDANA_11PX = {
    "il": 3.0,
    " fj": 3.8,
    ".": 4.0,
    "t": 4.3,
    "r": 4.7,
    "csz": 5.7,
    "aekvxy": 6.5,
    "bdghnopqu0123456789": 6.9,
    "w": 9.0,
    "m": 10.7,
    "%": 11.8,
}
WIDTHS = {char: width for chars, width in VERDANA_11PX.items() for char in chars}
COLOURS = ((90, "#4c1"), (80, "#97ca00"), (70, "#a4a61d"), (60, "#dfb317"), (50, "#fe7d37"), (0, "#e05d44"))
PADDING = 5

SVG = """\
<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="20" role="img" aria-label="{title}">
  <title>{title}</title>
  <linearGradient id="shine" x2="0" y2="100%">
    <stop offset="0" stop-color="#bbb" stop-opacity=".1"/>
    <stop offset="1" stop-opacity=".1"/>
  </linearGradient>
  <clipPath id="round">
    <rect width="{width}" height="20" rx="3"/>
  </clipPath>
  <g clip-path="url(#round)">
    <rect width="{label_box}" height="20" fill="#555"/>
    <rect x="{label_box}" width="{value_box}" height="20" fill="{colour}"/>
    <rect width="{width}" height="20" fill="url(#shine)"/>
  </g>
  <g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">
    {captions}
  </g>
</svg>
"""


def text_width(text: str) -> int:
    return round(sum(WIDTHS.get(char, 7.0) for char in text))


def caption(text: str, left: int) -> list[str]:
    length = text_width(text)
    centre = left + PADDING + length / 2
    return [
        f'<text x="{centre:g}" y="15" fill="#010101" fill-opacity=".3" textLength="{length}">{escape(text)}</text>',
        f'<text x="{centre:g}" y="14" textLength="{length}">{escape(text)}</text>',
    ]


def rounded(percent: float) -> int:
    return 100 if percent >= 100 else min(round(percent), 99)


def colour(percent: int) -> str:
    return next(shade for least, shade in COLOURS if percent >= least)


def badge(label: str, percent: float) -> str:
    shown = rounded(percent)
    value = f"{shown}%"
    label_box = text_width(label) + 2 * PADDING
    value_box = text_width(value) + 2 * PADDING
    return SVG.format(
        width=label_box + value_box,
        title=escape(f"{label}: {value}"),
        label_box=label_box,
        value_box=value_box,
        colour=colour(shown),
        captions="\n    ".join(caption(label, 0) + caption(value, label_box)),
    )


def main(label: str, total: str, output: str) -> None:
    source = Path(total)
    if not source.is_file():
        print(f"::warning::No coverage total at {total}, so the {label} badge is skipped")
        return
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(badge(label, float(source.read_text())), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
