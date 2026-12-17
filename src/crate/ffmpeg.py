import os
import shutil

TOOLS = ("ffmpeg", "ffprobe")
BUNDLED = "CRATE_BUNDLED_FFMPEG"
MESSAGES = {
    True: "Crate Dig can't find the ffmpeg it comes with. Reinstall Crate Dig from the latest release",
    False: "Crate Dig needs ffmpeg. Install it with Homebrew: brew install ffmpeg",
}


def missing() -> list[str]:
    return [tool for tool in TOOLS if shutil.which(tool) is None]


def message() -> str:
    return MESSAGES[os.environ.get(BUNDLED) == "1"]


def explained(error: Exception) -> str:
    return message() if isinstance(error, FileNotFoundError) and error.filename in TOOLS else str(error)
