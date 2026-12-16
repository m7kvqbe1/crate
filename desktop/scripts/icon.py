import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

BLACK = (0, 0, 0)
BLUE = (0, 0, 170)
BROWN = (170, 85, 0)
DARK_GREY = (85, 85, 85)
LIGHT_GREY = (170, 170, 170)
WHITE = (255, 255, 255)
YELLOW = (255, 255, 85)

CANVAS = 1024
BODY = (100, 100, 924, 924)
RADIUS = 185
GRID = 24
CELL = 30
SUPERSAMPLE = 4
SHADOW_DROP = 12
SHADOW_BLUR = 14
SHADOW_OPACITY = 0.4

Cell = tuple[int, int]
Colour = tuple[int, int, int]
Layer = tuple[list[Cell], Colour]


def block(left: int, top: int, right: int, bottom: int) -> list[Cell]:
    return [(x, y) for x in range(left, right + 1) for y in range(top, bottom + 1)]


def disc(centre_x: float, centre_y: float, radius: float) -> list[Cell]:
    return [(x, y) for x in range(GRID) for y in range(GRID) if (x + 0.5 - centre_x) ** 2 + (y + 0.5 - centre_y) ** 2 <= radius**2]


def ring(centre_x: float, centre_y: float, outer: float, inner: float) -> list[Cell]:
    hole = set(disc(centre_x, centre_y, inner))
    return [cell for cell in disc(centre_x, centre_y, outer) if cell not in hole]


def record() -> list[Layer]:
    centre_x, centre_y = 12.0, 9.0
    return [
        (disc(centre_x, centre_y, 8.3), BLACK),
        (ring(centre_x, centre_y, 6.3, 5.5), DARK_GREY),
        ([(6, 4), (5, 5), (7, 3)], LIGHT_GREY),
        (disc(centre_x, centre_y, 3.2), WHITE),
        (block(11, 8, 12, 9), BLACK),
    ]


def crate() -> list[Layer]:
    return [
        (block(2, 14, 21, 22), BROWN),
        (block(2, 14, 21, 14), YELLOW),
        (block(2, 14, 2, 22), YELLOW),
        (block(9, 16, 14, 16), BLACK),
        (block(3, 18, 21, 18), BLACK),
        (block(21, 15, 21, 22), BLACK),
        (block(3, 22, 21, 22), BLACK),
    ]


def art() -> Image.Image:
    image = Image.new("RGB", (GRID, GRID), BLUE)
    for cells, colour in [*record(), *crate()]:
        for cell in cells:
            image.putpixel(cell, colour)
    return image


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
    size = GRID * CELL
    painted = Image.new("RGBA", (CANVAS, CANVAS), BLUE + (255,))
    painted.paste(art().resize((size, size), Image.Resampling.NEAREST), ((CANVAS - size) // 2,) * 2)
    painted.putalpha(mask)
    return Image.alpha_composite(shadow(mask), painted)


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "app-icon.png"
    icon().save(target)
    print(f"Saved {target}")


if __name__ == "__main__":
    main()
