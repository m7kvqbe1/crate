from pathlib import Path

from brand import BLUE, LIGHT_BLUE, LIGHT_CYAN, LIGHT_GREY, WHITE, lettering, rects, svg

WORD = "CRATE DIG"
PIXEL = 8
THEMES = {
    "light": {"top": LIGHT_BLUE, "bottom": BLUE, "shadow": LIGHT_GREY},
    "dark": {"top": WHITE, "bottom": LIGHT_CYAN, "shadow": BLUE},
}


def logo(theme: str) -> str:
    cells = lettering(WORD, **THEMES[theme])
    width = max(x for x, _ in cells) + 1
    height = max(y for _, y in cells) + 1
    return svg(width * PIXEL, height * PIXEL, rects(cells, width, height, PIXEL))


def main() -> None:
    docs = Path(__file__).resolve().parents[2] / "docs"
    for theme in THEMES:
        target = docs / f"logo-{theme}.svg"
        target.write_text(logo(theme))
        print(f"Saved {target}")


if __name__ == "__main__":
    main()
