MAJOR = {"B": 1, "F#": 2, "C#": 3, "Ab": 4, "Eb": 5, "Bb": 6, "F": 7, "C": 8, "G": 9, "D": 10, "A": 11, "E": 12}
MINOR = {"Ab": 1, "Eb": 2, "Bb": 3, "F": 4, "C": 5, "G": 6, "D": 7, "A": 8, "E": 9, "B": 10, "F#": 11, "C#": 12}
ENHARMONIC = {"Gb": "F#", "Db": "C#", "G#": "Ab", "D#": "Eb", "A#": "Bb", "Cb": "B", "E#": "F", "Fb": "E", "B#": "C"}
WHEELS = {"major": (MAJOR, "B"), "minor": (MINOR, "A")}


def camelot(key: str | None, scale: str | None) -> str | None:
    if key is None or scale not in WHEELS:
        return None
    wheel, letter = WHEELS[scale]
    number = wheel.get(ENHARMONIC.get(key, key))
    return f"{number}{letter}" if number else None


def sort_key(code: str | None) -> tuple[int, str]:
    return (int(code[:-1]), code[-1]) if code else (99, "")
