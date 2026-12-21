import re
import subprocess

HEADER = re.compile(r"^(?:(feat|fix|perf|revert)(?:\([^)]*\))?!?|[a-z]+(?:\([^)]*\))?!):", re.IGNORECASE)
BREAKING = re.compile(r"^BREAKING[ -]CHANGE:", re.MULTILINE)


def releases(message: str) -> bool:
    header = message.strip().split("\n", 1)[0]
    return bool(HEADER.match(header) or header.startswith('Revert "') or BREAKING.search(message))


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True)


def pending() -> bool:
    tag = git("describe", "--tags", "--abbrev=0", "--match", "v*")
    if tag.returncode != 0:
        return True
    log = git("log", "--format=%B%x00", f"{tag.stdout.strip()}..HEAD")
    log.check_returncode()
    return any(releases(message) for message in log.stdout.split("\0") if message.strip())


if __name__ == "__main__":
    print("true" if pending() else "false")
