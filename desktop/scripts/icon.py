from pathlib import Path

from brand import BLACK, BLUE, LIGHT_CYAN, WHITE, Cells, hex_colour, lettering, rects, svg
from PIL import Image, ImageChops, ImageDraw, ImageFilter

CANVAS = 1024
BODY = (100, 100, 924, 924)
RADIUS = 185
GRID = 16
LEFT = 4
TOP = 3
SUPERSAMPLE = 4
SHADOW_DROP = 12
SHADOW_BLUR = 14
SHADOW_OPACITY = 0.4


def monogram() -> Cells:
    cells = lettering("C", top=WHITE, bottom=LIGHT_CYAN, shadow=BLACK)
    return {(LEFT + x, TOP + y): colour for (x, y), colour in cells.items()}


def art() -> Image.Image:
    image = Image.new("RGB", (GRID, GRID), BLUE)
    for cell, colour in monogram().items():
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
    painted = art().resize((CANVAS, CANVAS), Image.Resampling.NEAREST).convert("RGBA")
    painted.putalpha(mask)
    return Image.alpha_composite(shadow(mask), painted)


def favicon() -> str:
    plate = f'<path d="M1 0h{GRID - 2}v1h1v{GRID - 2}h-1v1H1v-1H0V1h1z" fill="{hex_colour(BLUE)}"/>'
    return svg(GRID, GRID, [plate, *rects(monogram(), GRID, GRID)])


def main() -> None:
    desktop = Path(__file__).resolve().parents[1]
    app_icon = desktop / "app-icon.png"
    page_icon = desktop.parent / "ui" / "public" / "favicon.svg"
    icon().save(app_icon)
    page_icon.write_text(favicon())
    print(f"Saved {app_icon} and {page_icon}")


if __name__ == "__main__":
    main()
