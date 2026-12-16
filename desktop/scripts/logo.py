import sys
from itertools import groupby
from pathlib import Path

from icon import BLACK, BLUE, GRID, LIGHT_GREY, WHITE, art

LIGHT_CYAN = (85, 255, 255)
PIXEL = 8
MARGIN = 3
GAP = 3
LETTER_GAP = 2
ART_ROWS = range(1, GRID - 1)

GLYPHS = {
    "C": [".#######", "########", "##......", "##......", "##......", "##......", "##......", "########", ".#######"],
    "R": ["#######.", "########", "##....##", "##....##", "########", "#######.", "##...##.", "##....##", "##....##"],
    "A": [".######.", "########", "##....##", "##....##", "########", "########", "##....##", "##....##", "##....##"],
    "T": ["########", "########", "...##...", "...##...", "...##...", "...##...", "...##...", "...##...", "...##..."],
    "E": ["########", "########", "##......", "##......", "######..", "######..", "##......", "########", "########"],
}

Cell = tuple[int, int]
Colour = tuple[int, int, int]


def lettering(word: str, left: int, top: int) -> list[tuple[Cell, Colour]]:
    width = len(GLYPHS[word[0]][0])
    filled = [
        (left + index * (width + LETTER_GAP) + x, top + y, y)
        for index, letter in enumerate(word)
        for y, row in enumerate(GLYPHS[letter])
        for x, mark in enumerate(row)
        if mark == "#"
    ]
    shadow = [((x + 1, y + 1), BLACK) for x, y, _ in filled]
    face = [((x, y), WHITE if row < 4 else LIGHT_CYAN) for x, y, row in filled]
    return shadow + face


def border(width: int, height: int) -> list[tuple[Cell, Colour]]:
    edges = {(x, y) for x in range(1, width - 1) for y in (1, height - 2)} | {(x, y) for y in range(1, height - 1) for x in (1, width - 2)}
    return [(cell, LIGHT_GREY) for cell in sorted(edges)]


def picture() -> tuple[int, int, dict[Cell, Colour]]:
    word = "CRATE"
    letter_width = len(GLYPHS["C"][0])
    text_width = len(word) * letter_width + (len(word) - 1) * LETTER_GAP + 1
    width = MARGIN + GRID + GAP + text_width + MARGIN + 1
    height = MARGIN + len(ART_ROWS) + MARGIN
    cells: dict[Cell, Colour] = {(x, y): BLUE for x in range(width) for y in range(height)}
    drawing = art()
    cells.update({(MARGIN + x, MARGIN + index): drawing.getpixel((x, y)) for x in range(GRID) for index, y in enumerate(ART_ROWS)})
    cells.update(dict(border(width, height)))
    top = (height - len(GLYPHS["C"])) // 2
    cells.update(dict(lettering(word, MARGIN + GRID + GAP, top)))
    return width, height, cells


def hex_colour(colour: Colour) -> str:
    return "#{:02x}{:02x}{:02x}".format(*colour)


def svg() -> str:
    width, height, cells = picture()
    runs = [(y, list(group)) for y in range(height) for _, group in groupby(range(width), key=lambda x, row=y: cells[(x, row)])]
    rects = [
        f'<rect x="{columns[0] * PIXEL}" y="{y * PIXEL}" width="{len(columns) * PIXEL}" height="{PIXEL}" fill="{hex_colour(cells[(columns[0], y)])}"/>'
        for y, columns in runs
        if cells[(columns[0], y)] != BLUE
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width * PIXEL}" height="{height * PIXEL}" '
        f'viewBox="0 0 {width * PIXEL} {height * PIXEL}" shape-rendering="crispEdges" role="img" aria-label="Crate">\n'
        f"<title>Crate</title>\n"
        f'<rect width="{width * PIXEL}" height="{height * PIXEL}" fill="{hex_colour(BLUE)}"/>\n' + "\n".join(rects) + "\n</svg>\n"
    )


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "docs" / "logo.svg"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(svg())
    print(f"Saved {target}")


if __name__ == "__main__":
    main()
