# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright>=1.49", "pillow>=11"]
# ///
import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from PIL import Image
from playwright.sync_api import Browser, Page, Route, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "img"
BOOT = ROOT / "desktop" / "boot" / "index.html"
REAL_HOME = Path.home() / ".crate"
READY = "Review page: "
WINDOW = {"width": 1120, "height": 700}
SCALE = 2
COLOURS = 16
SETTLE_MS = 350
SOMEONE = "/Users/you"
FOLDERS = ("Digital", "Promos", "Edits")
TOKEN_END = "x4Kq"
UNANALYSED = (("Intro.flac", "shorter than 10 seconds"), ("Side B.m4a", "decoder crashed"), ("Dub.mp3", "took longer than 600 seconds"))
APP_WINDOW = "window.__TAURI__ = { core: { invoke: async (command) => (command === 'zoom' ? 1 : null) } }"
LIST = ".list-scroll"
TRACKS = ".tracks-grid"
STICK = {
    "id": "6E5F-1A2B",
    "path": "/Volumes/MYSTICK",
    "name": "MYSTICK",
    "filesystem": "FAT32",
    "size": 512_000_000_000,
    "free": 236_400_000_000,
    "usable": True,
    "reason": None,
    "warnings": [],
    "needed": {"aiff": 9_800_000_000, "mp3": 3_100_000_000},
}
PLAN = {
    "stick": STICK["id"],
    "format": "aiff",
    "tracks": 5726,
    "playlists": 131,
    "copy": 96,
    "transcode": 148,
    "keep": 5482,
    "remove": 3,
    "cleared": 0,
    "backup": 0,
    "bytes_needed": 9_800_000_000,
    "free": STICK["free"],
    "warnings": [],
    "problems": [],
    "dropping": 0,
}
SETTING_UP = {"phase": "starting", "line": "Setting up Crate: 412 MB downloaded so far"}
FAILED = {
    "phase": "failed",
    "problem": "Crate stopped before it was ready (exit code 2).",
    "advice": "The full output is in the log. Press Try again.",
    "log": [
        "Setting up Crate. The first time downloads about 1 GB.",
        "Setting up Crate: 388 MB downloaded so far",
        "Setting up Crate: 412 MB downloaded so far",
        "error: Failed to fetch: `https://files.pythonhosted.org/packages/`",
        "  Caused by: error sending request: operation timed out",
    ],
}

BOOT_BOX = (140, 166, 840, 368)

type Change = Callable[[dict], dict]
type Act = Callable[[Page], None]
type Clip = tuple[int, int, int, int]


@dataclass(frozen=True)
class Scene:
    stage: str
    act: Act
    clip: Clip | None = None
    changes: tuple[tuple[str, Change], ...] = ()
    in_app: bool = False


def keys(page: Page, *pressed: str) -> None:
    for key in pressed:
        page.keyboard.press(key)
        page.wait_for_timeout(SETTLE_MS)


def ago(seconds: int) -> str:
    return (datetime.now(UTC) - timedelta(seconds=seconds)).isoformat()


def step(name: str, state: str = "waiting", **details: object) -> dict:
    blank = {"share": None, "message": None, "summary": None, "started": None, "finished": None}
    return {"name": name, "label": name.capitalize(), "state": state, **blank, **details}


def running(found: str, analysing: tuple[float, str], seconds: int) -> Change:
    def status(_: dict) -> dict:
        steps = [
            step("scan", "done", summary=found, started=ago(seconds + 6), finished=ago(seconds)),
            step("analyse", "running", share=analysing[0], message=analysing[1], started=ago(seconds)),
            step("cluster"),
            step("export"),
        ]
        return {"state": "running", "steps": steps, "log": [found, analysing[1]], "error": None}

    return status


UPDATING = running("Found 6,087 tracks", (0.33, "analysing 8/24, ~4 min left"), 184)
FIRST_BUILD = running("Found 6,063 tracks", (0.12, "analysing 728/6063, ~94 min left"), 754)


def made_up(index: int) -> str:
    return f"{SOMEONE}/Music/{FOLDERS[index] if index < len(FOLDERS) else f'Music {index + 1}'}"


def anonymous(setup: dict) -> dict:
    roots = [{**root, "path": made_up(index)} for index, root in enumerate(setup["roots"])]
    hidden = setup["discogs"]["masked"]
    discogs = {**setup["discogs"], "masked": hidden[: -len(TOKEN_END)] + TOKEN_END if hidden else hidden}
    return {**setup, "roots": roots, "discogs": discogs}


def made_up_folders(home: Path) -> Change:
    saved = home / "settings.json"
    roots = json.loads(saved.read_text()).get("roots") or [] if saved.exists() else []
    names = {Path(root).name: Path(made_up(index)).name for index, root in enumerate(roots)}

    def library(response: dict) -> dict:
        tracks = {path: {**track, "folder": names.get(track["folder"], track["folder"])} for path, track in response["tracks"].items()}
        return {**response, "tracks": tracks}

    return library


def with_a_missing_folder(setup: dict) -> dict:
    known = anonymous(setup)
    return {**known, "roots": [*known["roots"], {"path": "/Volumes/Records/Vinyl rips", "exists": False, "tracks": 412}]}


def nothing_set_up(setup: dict) -> dict:
    return {**setup, "roots": [], "discogs": {"configured": False, "masked": None}}


def ready_to_build(setup: dict) -> dict:
    files = [{**file, "present": True, "bytes": file["bytes"] or 514_101} for file in setup["models"]["files"]]
    roots = [{"path": f"{SOMEONE}/Music", "exists": True, "tracks": 0}]
    return {**nothing_set_up(setup), "roots": roots, "models": {**setup["models"], "ready": True, "analysis_ready": True, "files": files}}


def at_home(library: dict) -> dict:
    shown = UNANALYSED[: len(library.get("analysis_failures", []))]
    failures = [{"path": f"{made_up(0)}/{name}", "error": error} for name, error in shown]
    return {**library, "rekordbox": f"{SOMEONE}/.crate/rekordbox.xml", "analysis_failures": failures}


def no_stick(usb: dict) -> dict:
    return {**usb, "volumes": [], "last": None}


def checked_stick(usb: dict) -> dict:
    job = {**usb["job"], "state": "done", "check": True, "target": STICK["path"], "format": "aiff", "stick": STICK["id"]}
    return {**usb, "volumes": [STICK], "last": None, "job": {**job, "plan": PLAN, "started": ago(40), "finished": ago(6)}}


def opened(page: Page, down: int) -> None:
    page.locator(LIST).focus()
    keys(page, *["ArrowDown"] * down)
    page.locator(TRACKS).focus()


def tracks_pane(page: Page) -> None:
    opened(page, 10)


def tempo_band(page: Page) -> None:
    keys(page, "Alt+t")
    opened(page, 18)


def searching(page: Page) -> None:
    keys(page, "Alt+a", "/")
    page.keyboard.type("dub")
    keys(page, "Enter", "ArrowDown", "ArrowDown")


def playing(page: Page) -> None:
    tracks_pane(page)
    keys(page, "ArrowDown", "ArrowDown", "ArrowDown", "Enter")
    page.wait_for_timeout(4000)


def marked(page: Page) -> None:
    tracks_pane(page)
    keys(page, "ArrowDown", "x", "x", "x")


def moving(page: Page) -> None:
    marked(page)
    keys(page, "F6")
    page.keyboard.type("deep")
    keys(page, "ArrowDown", "ArrowDown")


def suggested(page: Page) -> None:
    page.wait_for_selector("[aria-label='Suggestions'][aria-busy='false'] [role='option']", timeout=120_000)


def next_up(page: Page) -> None:
    tracks_pane(page)
    keys(page, "ArrowDown", "ArrowDown", "F3")
    suggested(page)
    keys(page, "ArrowDown", "ArrowRight")
    suggested(page)
    keys(page, "ArrowDown", "ArrowDown", "ArrowRight")
    suggested(page)


def adding_to_run(page: Page) -> None:
    keys(page, "Alt+u", "ArrowDown", "ArrowDown", "F3")
    suggested(page)
    keys(page, "ArrowDown", "ArrowRight")
    suggested(page)


def quitting(page: Page) -> None:
    marked(page)
    keys(page, "F6")
    page.keyboard.type("disco")
    keys(page, "ArrowDown", "Enter", "F10")


def tab(letter: str, *then: str) -> Act:
    return lambda page: keys(page, f"Alt+{letter}", *then)


def boot(state: dict) -> Act:
    return lambda page: page.evaluate("state => window.boot.show(state)", state)


PLACES = (("/api/status", at_home), ("/api/usb", no_stick))
MASKED = (("/api/setup", anonymous), *PLACES)
MISSING = (("/api/setup", with_a_missing_folder), *PLACES)
CHECKED = (("/api/setup", anonymous), ("/api/status", at_home), ("/api/usb", checked_stick))
FIRST = (("/api/setup", nothing_set_up), *PLACES)
BUILDING = (("/api/setup", ready_to_build), ("/api/pipeline", FIRST_BUILD), *PLACES)
SCENES: dict[str, Scene] = {
    "screen-overview": Scene("library", playing, changes=MASKED),
    "crates-tab": Scene("library", tracks_pane, changes=MASKED),
    "tracks-tab": Scene("library", searching, changes=MASKED),
    "track-list-analysis": Scene("library", tracks_pane, clip=(388, 184, 732, 336), changes=MASKED),
    "function-key-bar": Scene("library", marked, clip=(0, 560, 1120, 140), changes=MASKED),
    "move-dialog": Scene("library", moving, changes=MASKED),
    "what-goes-next": Scene("library", next_up, changes=MASKED),
    "what-goes-next-run": Scene("library", adding_to_run, changes=MASKED),
    "quit-unsaved": Scene("library", quitting, changes=MASKED, in_app=True),
    "setup-dialog": Scene("library", tab("c", "F2"), changes=MASKED),
    "tempo-tab": Scene("library", tempo_band, changes=MASKED),
    "runs-tab": Scene("library", tab("u", "Tab"), changes=MASKED),
    "mixes-tab": Scene("library", tab("m", "ArrowDown", "ArrowDown"), changes=MASKED),
    "make-a-mix-dialog": Scene("library", tab("m", "F5"), changes=MASKED),
    "library-music-folders": Scene("library", tab("l"), clip=(0, 20, 384, 256), changes=MISSING),
    "library-discogs-token": Scene("library", tab("l"), clip=(0, 262, 384, 126), changes=MASKED),
    "library-update-running": Scene("library", tab("l"), changes=(*MASKED, ("/api/pipeline", UPDATING))),
    "usb-tab-checked": Scene("library", tab("s"), changes=CHECKED),
    "welcome-first-launch": Scene("welcome", tab("x"), changes=FIRST),
    "welcome-building": Scene("welcome", tab("x"), changes=BUILDING),
    "boot-setting-up": Scene("boot", boot(SETTING_UP), clip=BOOT_BOX),
    "boot-failed": Scene("boot", boot(FAILED), clip=BOOT_BOX),
}


@contextmanager
def review(home: Path, port: int) -> Iterator[str]:
    server = subprocess.Popen(
        ["uv", "run", "--frozen", "crate", "review", "--port", str(port)],
        cwd=ROOT,
        env={**os.environ, "CRATE_HOME": str(home)},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        line = next((line for line in server.stdout if READY in line), None)
        if line is None:
            sys.exit("The review page didn't start")
        yield line.split(READY, 1)[1].split()[0]
    finally:
        server.terminate()
        server.wait()


def changed(change: Change) -> Callable[[Route], None]:
    def answer(route: Route) -> None:
        if route.request.method != "GET":
            route.continue_()
            return
        response = route.fetch()
        route.fulfill(response=response, json=change(response.json()))

    return answer


def save(page: Page, name: str, clip: Clip | None) -> None:
    path = SHOTS / f"{name}.png"
    area = dict(zip(("x", "y", "width", "height"), clip)) if clip else None
    page.screenshot(path=path, clip=area)
    with Image.open(path) as captured:
        captured.convert("RGB").quantize(colors=COLOURS, dither=Image.Dither.NONE).save(path, optimize=True)
    print(f"Wrote {path.relative_to(ROOT)}")


def capture(browser: Browser, name: str, url: str, folders: Change) -> None:
    scene = SCENES[name]
    context = browser.new_context(viewport=WINDOW, device_scale_factor=SCALE)
    page = context.new_page()
    if scene.in_app:
        page.add_init_script(APP_WINDOW)
    for path, change in (("/api/library", folders), *scene.changes):
        page.route(f"**{path}", changed(change))
    page.goto(url, wait_until="networkidle")
    page.wait_for_timeout(SETTLE_MS * 4)
    scene.act(page)
    page.wait_for_timeout(SETTLE_MS * 2)
    save(page, name, scene.clip)
    context.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture the app's screens for the docs, from a copy of a library")
    parser.add_argument("home", type=Path, help="A copy of a library folder, made with: cp -cR ~/.crate /tmp/crate-shots")
    parser.add_argument("names", nargs="*", help="The captures to take (default: all of them)")
    parser.add_argument("--port", type=int, default=18765, help="First of the two ports the review pages use (default: 18765)")
    parser.add_argument("--channel", help="Use an installed browser, such as chrome, in place of Playwright's own")
    args = parser.parse_args()
    if args.home.resolve() == REAL_HOME.resolve():
        sys.exit("That's your real library. Give a copy: the captures open dialogs and change things")
    unknown = [name for name in args.names if name not in SCENES]
    if unknown:
        sys.exit(f"No capture is called {', '.join(unknown)}. There are: {', '.join(SCENES)}")
    wanted = args.names or list(SCENES)
    SHOTS.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory() as empty,
        review(args.home, args.port) as library,
        review(Path(empty), args.port + 1) as welcome,
        sync_playwright() as playwright,
    ):
        stages = {"library": library, "welcome": welcome, "boot": BOOT.as_uri()}
        folders = made_up_folders(args.home)
        browser = playwright.chromium.launch(channel=args.channel)
        for name in wanted:
            capture(browser, name, stages[SCENES[name].stage], folders)
        browser.close()


if __name__ == "__main__":
    main()
