from itertools import groupby

BLACK = (0, 0, 0)
BLUE = (0, 0, 170)
LIGHT_BLUE = (85, 85, 255)
LIGHT_CYAN = (85, 255, 255)
LIGHT_GREY = (170, 170, 170)
WHITE = (255, 255, 255)

GLYPHS = {
    "C": [".#######", "########", "##......", "##......", "##......", "##......", "##......", "########", ".#######"],
    "R": ["#######.", "########", "##....##", "##....##", "########", "#######.", "##...##.", "##....##", "##....##"],
    "A": [".######.", "########", "##....##", "##....##", "########", "########", "##....##", "##....##", "##....##"],
    "T": ["########", "########", "...##...", "...##...", "...##...", "...##...", "...##...", "...##...", "...##..."],
    "E": ["########", "########", "##......", "##......", "######..", "######..", "##......", "########", "########"],
    "D": ["#######.", "########", "##....##", "##....##", "##....##", "##....##", "##....##", "########", "#######."],
    "I": ["########", "########", "...##...", "...##...", "...##...", "...##...", "...##...", "########", "########"],
    "G": [".#######", "########", "##......", "##......", "##..####", "##..####", "##....##", "########", ".#######"],
    " ": ["........"] * 9,
}
LETTER_GAP = 2
LIT_ROWS = 4

Cell = tuple[int, int]
Colour = tuple[int, int, int]
Cells = dict[Cell, Colour]


def lettering(word: str, top: Colour, bottom: Colour, shadow: Colour) -> Cells:
    advance = len(GLYPHS[word[0]][0]) + LETTER_GAP
    marks = [
        (index * advance + x, y)
        for index, letter in enumerate(word)
        for y, row in enumerate(GLYPHS[letter])
        for x, mark in enumerate(row)
        if mark == "#"
    ]
    return {(x + 1, y + 1): shadow for x, y in marks} | {(x, y): top if y < LIT_ROWS else bottom for x, y in marks}


def hex_colour(colour: Colour) -> str:
    return "#{:02x}{:02x}{:02x}".format(*colour)


def runs(cells: Cells, width: int, y: int) -> list[tuple[int, int, Colour]]:
    groups = [(colour, list(columns)) for colour, columns in groupby(range(width), key=lambda x: cells.get((x, y)))]
    return [(columns[0], len(columns), colour) for colour, columns in groups if colour is not None]


def rects(cells: Cells, width: int, height: int, pixel: int = 1) -> list[str]:
    return [
        f'<rect x="{x * pixel}" y="{y * pixel}" width="{length * pixel}" height="{pixel}" fill="{hex_colour(colour)}"/>'
        for y in range(height)
        for x, length, colour in runs(cells, width, y)
    ]


def svg(width: int, height: int, shapes: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        'shape-rendering="crispEdges" role="img" aria-label="Crate Dig">\n<title>Crate Dig</title>\n' + "\n".join(shapes) + "\n</svg>\n"
    )
