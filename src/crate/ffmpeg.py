import shutil

TOOLS = ("ffmpeg", "ffprobe")
MISSING = "Crate needs ffmpeg. Install it with Homebrew: brew install ffmpeg"


def missing() -> list[str]:
    return [tool for tool in TOOLS if shutil.which(tool) is None]
