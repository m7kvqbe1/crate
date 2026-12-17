import shutil

TOOLS = ("ffmpeg", "ffprobe")
MISSING = "Crate Dig needs ffmpeg. Install it with Homebrew: brew install ffmpeg"


def missing() -> list[str]:
    return [tool for tool in TOOLS if shutil.which(tool) is None]


def explained(error: Exception) -> str:
    return MISSING if isinstance(error, FileNotFoundError) and error.filename in TOOLS else str(error)
