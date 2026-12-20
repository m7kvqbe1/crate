import math
import os
import re
import shutil
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from itertools import count, pairwise, takewhile
from pathlib import Path

import numpy as np

from crate import downloads, roles, runs, suggest
from crate.analyse import style_classes
from crate.cluster import Track
from crate.config import Config
from crate.mix import analysis, outputs, plan, qa, timeline, transitions
from crate.mix.keys import fold_bpm
from crate.mix.model import Analysis, Choice, Deck, MixOptions, Rendered, RenderOptions, Report, Timeline

Progress = Callable[[str, float], None]
Renderer = Callable[[Timeline, RenderOptions, Path, Path, Progress | None], Rendered]
Checker = Callable[[Rendered, Path, Progress], Report]
Present = Callable[[str], bool]

ROUNDS = 6
SHORT_SHARE = 0.5
MIN_BARS = 64
LATER_ROUND_SHARE = 0.25
CHOOSING_SHARE = 0.6
GAIN_RANGE = (-12.0, 12.0)
MAIN_BARS = 16
STAGES: dict[str, tuple[float, float]] = {
    "choosing": (0.0, 0.05),
    "analysing": (0.05, 0.25),
    "planning": (0.25, 0.30),
    "rendering": (0.30, 0.85),
    "mastering": (0.85, 0.92),
    "checking": (0.92, 0.98),
    "writing": (0.98, 1.0),
}
PROBLEMS: dict[str, str] = {
    "unanalysable": "it couldn't be analysed",
    "unsteady": "its tempo isn't steady enough to beatmatch",
    "too short": f"it's shorter than {MIN_BARS} bars",
    "missing": "its file has gone",
}


class MixError(ValueError):
    pass


@dataclass(frozen=True)
class Shelf:
    library: suggest.Library
    classes: list[str]
    moods: dict[str, np.ndarray] = field(repr=False)


Loader = Callable[[Config], Shelf]


@dataclass(frozen=True)
class Selection:
    choices: tuple[Choice, ...]
    analyses: dict[str, Analysis]


def quiet(stage: str, share: float) -> None:
    return None


def load_shelf(config: Config) -> Shelf:
    library = suggest.load(config)
    return Shelf(library, style_classes(config.models_dir), roles.moods(config.models_dir, library.tracks))


def render_mix(mix: Timeline, options: RenderOptions, folder: Path, models_dir: Path, progress: Progress | None) -> Rendered:
    from crate.mix import render

    return render.render(mix, options, folder, models_dir, progress)


def check_mix(rendered: Rendered, models_dir: Path, progress: Progress) -> Report:
    from crate.mix import grid

    return qa.report(rendered, grid.Tracker(models_dir, report=downloads.reporting(progress, "the beat model", STAGES["checking"][0])))


def clamped(share: float) -> float:
    return min(max(float(share), 0.0), 1.0)


def scaled(progress: Progress, low: float, high: float) -> Progress:
    def forward(stage: str, share: float) -> None:
        progress(stage, low + (high - low) * clamped(share))

    return forward


def rendering(progress: Progress) -> Progress:
    low, high = STAGES["rendering"][0], STAGES["mastering"][1]

    def forward(stage: str, share: float) -> None:
        progress(stage, min(max(float(share), low), high))

    return forward


def analysing_band(attempt: int) -> tuple[float, float]:
    low, high = STAGES["analysing"]
    return low + (high - low) * (1 - LATER_ROUND_SHARE**attempt), low + (high - low) * (1 - LATER_ROUND_SHARE ** (attempt + 1))


def problem(found: Analysis | None) -> str | None:
    if found is None:
        return "unanalysable"
    if not found.grid.steady:
        return "unsteady"
    if found.structure.bars < MIN_BARS:
        return "too short"
    return None


def tally(found: dict[str, Analysis | None]) -> dict[str, int]:
    return dict(Counter(problem(item) or "ready" for item in found.values()).most_common())


def tally_line(tallied: dict[str, int]) -> str:
    return f"{sum(tallied.values())} tracks: " + ", ".join(f"{number} {note}" for note, number in tallied.items())


def counted(notes: Counter[str]) -> str:
    return ", ".join(f"{notes[note]} {note}" for note in PROBLEMS if notes[note])


def billing(choice: Choice) -> str:
    return " – ".join(part for part in (choice.artist, choice.title or Path(choice.path).stem) if part)


def words(text: str) -> list[str]:
    return re.sub(r"[^0-9a-z]+", " ", text.lower()).split()


def closeness(track: Track, query: str) -> int:
    billed = f"{track.artist or ''} {track.title or ''}"
    if words(query) in (words(billed), words(track.title or "")):
        return 0
    return 1 if all(word in billed.lower() for word in query.lower().split()) else 2


def resolve_start(library: suggest.Library, query: str | None) -> str | None:
    if query is None or not query.strip():
        return None
    if query in library.positions:
        return query
    found = sorted(suggest.search(library, query), key=lambda track: closeness(track, query))
    if not found:
        raise MixError(f"No track matches {query!r}")
    return found[0].path


def either(names: list[str]) -> str:
    return " or ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def find_run(config: Config, wanted: str) -> runs.Run:
    saved = runs.load(config.runs_path, config.backups_dir)
    exact = [run for run in saved if run["id"] == wanted]
    found = exact or [run for run in saved if run["name"].strip().lower() == wanted.strip().lower()]
    if not found:
        raise MixError(f"No saved run called {wanted!r}")
    if len(found) > 1:
        raise MixError(f"{len(found)} saved runs are called {wanted.strip()!r}: use {either([run['id'] for run in found])}")
    return found[0]


def run_family(shelf: Shelf, fixed: tuple[str, ...]) -> str | None:
    tracks = {track.path: track for track in shelf.library.tracks}
    first = next((tracks[path] for path in fixed if path in tracks), None)
    return roles.family(first, shelf.classes) if first else None


def family_crate(shelf: Shelf, family: str | None, keep: frozenset[str] = frozenset(), fallback: str | None = None) -> plan.Crate:
    try:
        return plan.crate(shelf.library.tracks, shelf.library.matrix, shelf.classes, shelf.moods, family, keep, fallback)
    except plan.FamilyError as error:
        raise MixError(str(error)) from error


def select(
    config: Config,
    crate: plan.Crate,
    options: MixOptions,
    start: str | None,
    fixed: tuple[str, ...],
    progress: Progress,
    analyse: analysis.Analyser | None,
    present: Present = os.path.exists,
    excluded: frozenset[str] = frozenset(),
    attempt: int = 0,
    kept: tuple[str, ...] = (),
) -> Selection:
    low, high = analysing_band(attempt)
    choices = plan.sequence(crate, options, start, excluded, fixed, kept)
    if not choices:
        raise MixError(f"No {crate.family} tracks left that can be mixed")
    progress("analysing", low)
    found = analysis.ensure(config, [choice.path for choice in choices], scaled(progress, low, high), analyse)
    problems = {path: note for path, item in found.items() for note in [problem(item) if present(path) else "missing"] if note}
    if start in problems:
        opener = next(choice for choice in choices if choice.path == start)
        raise MixError(f"Can't start with {billing(opener)}: {PROBLEMS[problems[start]]}")
    if not problems:
        return Selection(choices, {path: item for path, item in found.items() if item is not None})
    change = "dropping" if fixed else "replacing"
    progress(f"{change} {len(problems)} of {len(choices)} tracks ({counted(Counter(problems.values()))})", high)
    rejected = excluded | frozenset(problems)
    repaired = tuple(takewhile(lambda wanted: wanted not in problems, (choice.path for choice in choices)))
    if attempt + 1 >= ROUNDS:
        return settled(config, crate, options, start, fixed, rejected, repaired, present)
    return select(config, crate, options, start, fixed, progress, analyse, present, rejected, attempt + 1, repaired)


def settled(
    config: Config,
    crate: plan.Crate,
    options: MixOptions,
    start: str | None,
    fixed: tuple[str, ...],
    rejected: frozenset[str],
    kept: tuple[str, ...],
    present: Present,
) -> Selection:
    stored = analysis.known(config, [track.path for track in crate.tracks])
    ready = {path: item for path, item in stored.items() if item is not None and problem(item) is None and present(path)}
    unready = frozenset(track.path for track in crate.tracks if track.path not in ready)
    choices = plan.sequence(crate, options, start, rejected | unready, fixed, kept)
    if not choices:
        raise MixError(f"No {crate.family} tracks left that can be mixed")
    return Selection(choices, {choice.path: ready[choice.path] for choice in choices})


def shortfall(mix: Timeline, options: MixOptions, family: str, last: Choice) -> str | None:
    if mix.seconds >= SHORT_SHARE * options.minutes * 60:
        return None
    return f"{mix.seconds / 60:.0f} of {options.minutes:g} minutes could be planned: nothing in {family} follows {billing(last)}"


def linked(a: Analysis, b: Analysis) -> bool:
    gap = abs(math.log(fold_bpm(b.grid.bpm) / fold_bpm(a.grid.bpm)))
    return a.grid.steady and b.grid.steady and gap <= math.log1p(suggest.PITCH_RANGE)


def main_loudness(found: Analysis) -> float:
    shape = found.structure
    full = np.array([shape.loudness[bar] for bar in range(shape.bars) if shape.bass(bar)], dtype=np.float64)
    return float(10 * np.log10(np.mean(np.power(10.0, full / 10)))) if len(full) >= MAIN_BARS else found.lufs


def decks(selection: Selection, loudness: float) -> tuple[Deck, ...]:
    found = [selection.analyses[choice.path] for choice in selection.choices]
    tempos = timeline.tempos(
        [fold_bpm(item.grid.bpm) for item in found],
        [choice.target_bpm for choice in selection.choices],
        [linked(a, b) for a, b in pairwise(found)],
    )
    shifts = plan.key_shifts([choice.key for choice in selection.choices], tuple(choice.boost for choice in selection.choices[1:]))
    return tuple(
        Deck(choice, item, tempo, shift, float(np.clip(loudness - main_loudness(item), *GAIN_RANGE)))
        for choice, item, tempo, shift in zip(selection.choices, found, tempos, shifts)
    )


def planned(found: tuple[Deck, ...], options: MixOptions) -> Timeline:
    chain, first_bar, last_bar = transitions.plan_all(found, options.stems, options.seed)
    return timeline.build(found, chain, first_bar, last_bar, transitions.closing_lanes(found[-1], last_bar))


def render_options(options: MixOptions) -> RenderOptions:
    return RenderOptions(high_quality=not options.preview, stems=options.stems, target_lufs=options.loudness)


def finish(
    config: Config,
    options: MixOptions,
    mix: Timeline,
    folder: Path,
    name: str,
    created: str,
    render: Renderer,
    check: Checker,
    progress: Progress,
) -> None:
    if options.plan_only:
        progress("writing", STAGES["writing"][0])
        outputs.write(folder, outputs.document(folder.name, name, created, options, mix, None, None))
        return
    rendered = render(mix, render_options(options), folder, config.models_dir, rendering(progress))
    progress("checking transitions", STAGES["checking"][0])
    report = check(rendered, config.models_dir, progress)
    progress("writing", STAGES["writing"][0])
    outputs.write(folder, outputs.document(folder.name, name, created, options, mix, report, rendered.path.name))


def free_name(name: str, saved: list[runs.Run]) -> str:
    taken = {run["name"].strip().lower() for run in saved}
    candidates = (name if number == 1 else f"{name} {number}" for number in count(1))
    return next(candidate for candidate in candidates if candidate.strip().lower() not in taken)


def save_run(config: Config, mix_id: str, name: str, mix: Timeline) -> None:
    paths = [placement.deck.choice.path for placement in mix.placements]
    saved = runs.load(config.runs_path, config.backups_dir)
    runs.save(config.runs_path, config.backups_dir, [*saved, {"id": f"mix-{mix_id}", "name": free_name(name, saved), "tracks": paths}])


def generate(
    config: Config,
    options: MixOptions,
    progress: Progress | None = None,
    *,
    load: Loader = load_shelf,
    analyse: analysis.Analyser | None = None,
    render: Renderer = render_mix,
    check: Checker = check_mix,
    now: Callable[[], datetime] = datetime.now,
    present: Present = os.path.exists,
) -> Path:
    if options.run and options.start:
        raise MixError("Pick a start track or a saved run, not both")
    notify = progress or quiet
    notify("loading the library", STAGES["choosing"][0])
    shelf = load(config)
    run = find_run(config, options.run) if options.run else None
    fixed = tuple(run["tracks"]) if run else ()
    start = None if run else resolve_start(shelf.library, options.start)
    keep = frozenset(fixed) | ({start} if start else frozenset())
    crate = family_crate(shelf, options.family, keep, run_family(shelf, fixed))
    notify("choosing tracks", STAGES["choosing"][1] * CHOOSING_SHARE)
    selection = select(config, crate, options, start, fixed, notify, analyse, present)
    if not selection.choices:
        raise MixError(f"None of the chosen {crate.family} tracks can be beatmatched")
    notify("planning transitions", STAGES["planning"][0])
    mix = planned(decks(selection, options.loudness), options)
    short = None if fixed else shortfall(mix, options, crate.family, selection.choices[-1])
    if short and len(selection.choices) == 1:
        raise MixError(f"Only {short}")
    if short:
        notify(f"only {short}", STAGES["planning"][0])
    name = options.name or (run["name"] if run else f"{crate.family} {options.arc}")
    moment = now()
    folder = outputs.folder_for(config.mixes_dir, name, moment)
    try:
        finish(config, options, mix, folder, name, moment.isoformat(timespec="seconds"), render, check, notify)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    if options.save_run:
        save_run(config, folder.name, name, mix)
    notify("done", STAGES["writing"][1])
    return folder


def likeliest(crate: plan.Crate, limit: int | None = None) -> list[str]:
    return [crate.tracks[index].path for index in np.argsort(-crate.drive, kind="stable")[:limit]]


def prepare(
    config: Config,
    family: str | None = None,
    limit: int | None = None,
    progress: Progress | None = None,
    *,
    load: Loader = load_shelf,
    analyse: analysis.Analyser | None = None,
) -> dict[str, Analysis | None]:
    notify = progress or quiet
    notify("loading the library", 0.0)
    shelf = load(config)
    crate = family_crate(shelf, family)
    paths = likeliest(crate, limit)
    notify(f"preparing {len(paths)} of {len(crate.tracks)} {crate.family} tracks", 0.0)
    return analysis.ensure(config, paths, notify, analyse)
