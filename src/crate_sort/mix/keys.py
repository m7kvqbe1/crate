from crate_sort.suggest import key_move

MIN_BPM = 70.0
MAX_BPM = 180.0
CLASH = 0.3
UNKNOWN = 0.5
SEMITONE_STEPS = 7


def fold_bpm(bpm: float) -> float:
    if bpm <= 0:
        return bpm
    if bpm < MIN_BPM:
        return fold_bpm(bpm * 2)
    if bpm >= MAX_BPM:
        return fold_bpm(bpm / 2)
    return bpm


def shift_key(key: str | None, semitones: int) -> str | None:
    if key is None or semitones == 0:
        return key
    return f"{(int(key[:-1]) - 1 + SEMITONE_STEPS * semitones) % 12 + 1}{key[-1]}"


def key_score(current: str | None, candidate: str | None) -> float:
    if current is None or candidate is None:
        return UNKNOWN
    move = key_move(current, candidate)
    return move[1] if move else CLASH
