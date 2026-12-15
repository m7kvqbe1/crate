import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

BLACK = (0, 0, 0)
BLUE = (0, 0, 170)
BROWN = (170, 85, 0)
DARK_GREY = (85, 85, 85)
LIGHT_GREY = (170, 170, 170)
LIGHT_CYAN = (85, 255, 255)
LIGHT_GREEN = (85, 255, 85)
LIGHT_MAGENTA = (255, 85, 255)
LIGHT_RED = (255, 85, 85)
YELLOW = (255, 255, 85)

CANVAS = 1024
BODY = (100, 100, 924, 924)
RADIUS = 185
GRID = 32
FINE = 64
FINE_CELL = 13
SUPERSAMPLE = 4
SHADOW_DROP = 12
SHADOW_BLUR = 14
SHADOW_OPACITY = 0.4

Cell = tuple[int, int]
Colour = tuple[int, int, int]
Layer = tuple[list[Cell], Colour]


def outline(left: int, top: int, right: int, bottom: int) -> list[Cell]:
    across = [(x, y) for x in range(left, right + 1) for y in (top, bottom)]
    down = [(x, y) for y in range(top, bottom + 1) for x in (left, right)]
    return across + down


def block(left: int, top: int, right: int, bottom: int) -> list[Cell]:
    return [(x, y) for x in range(left, right + 1) for y in range(top, bottom + 1)]


def disc(centre_x: float, centre_y: float, radius: float) -> list[Cell]:
    return [(x, y) for x in range(GRID) for y in range(GRID) if (x + 0.5 - centre_x) ** 2 + (y + 0.5 - centre_y) ** 2 <= radius**2]


def ring(centre_x: float, centre_y: float, outer: float, inner: float) -> list[Cell]:
    hole = set(disc(centre_x, centre_y, inner))
    return [cell for cell in disc(centre_x, centre_y, outer) if cell not in hole]


def record(column: int, row: int, size: float, label: Colour) -> list[Layer]:
    centre_x, centre_y = column + 0.5, row + 0.5
    return [
        (disc(centre_x, centre_y, size), BLACK),
        (ring(centre_x, centre_y, size - 1.0, size - 1.9), DARK_GREY),
        ([(column - 3, row - 2), (column - 2, row - 3)], LIGHT_GREY),
        (disc(centre_x, centre_y, 2.3), label),
        ([(column, row)], BLACK),
    ]


def post(left: int) -> list[Layer]:
    return [
        (block(left, 14, left + 1, 25), BROWN),
        (block(left, 14, left, 25), YELLOW),
        (block(left + 1, 15, left + 1, 25), BLACK),
    ]


def crate() -> list[Layer]:
    return [
        (block(8, 15, 23, 25), BROWN),
        (block(8, 15, 23, 15), YELLOW),
        (block(8, 17, 23, 17), BLACK),
        (block(8, 20, 23, 20), BLACK),
        (block(8, 23, 23, 23), BLACK),
        (block(14, 18, 17, 18), BLACK),
        *post(6),
        *post(24),
    ]


def art() -> Image.Image:
    layers = [
        *record(10, 12, 4.4, LIGHT_MAGENTA),
        *record(21, 12, 4.4, LIGHT_GREEN),
        *record(15, 10, 4.6, LIGHT_RED),
        *crate(),
    ]
    image = Image.new("RGB", (GRID, GRID), BLUE)
    for cells, colour in layers:
        for cell in cells:
            image.putpixel(cell, colour)
    return image


def framed(image: Image.Image) -> Image.Image:
    fine = image.resize((FINE, FINE), Image.Resampling.NEAREST)
    for cell in outline(6, 6, 57, 57) + outline(8, 8, 55, 55):
        fine.putpixel(cell, LIGHT_CYAN)
    return fine


def body_mask() -> Image.Image:
    large = Image.new("L", (CANVAS * SUPERSAMPLE, CANVAS * SUPERSAMPLE), 0)
    corners = tuple(edge * SUPERSAMPLE for edge in BODY)
    ImageDraw.Draw(large).rounded_rectangle(corners, RADIUS * SUPERSAMPLE, fill=255)
    return large.resize((CANVAS, CANVAS), Image.Resampling.LANCZOS)


def shadow(mask: Image.Image) -> Image.Image:
    dropped = ImageChops.offset(mask, 0, SHADOW_DROP).filter(ImageFilter.GaussianBlur(SHADOW_BLUR))
    layer = Image.new("RGBA", (CANVAS, CANVAS), BLACK + (0,))
    layer.putalpha(dropped.point(lambda level: round(level * SHADOW_OPACITY)))
    return layer


def icon() -> Image.Image:
    mask = body_mask()
    size = FINE * FINE_CELL
    painted = Image.new("RGBA", (CANVAS, CANVAS), BLUE + (255,))
    painted.paste(framed(art()).resize((size, size), Image.Resampling.NEAREST), ((CANVAS - size) // 2,) * 2)
    painted.putalpha(mask)
    return Image.alpha_composite(shadow(mask), painted)


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "app-icon.png"
    icon().save(target)
    print(f"Saved {target}")


if __name__ == "__main__":
    main()
