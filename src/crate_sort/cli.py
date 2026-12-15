import argparse
import math
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from crate_sort import analyse, cluster, db, discogs, propose, rekordbox, review, roles, scan, suggest
from crate_sort.config import Config
from crate_sort.mix import generate, outputs, plan
from crate_sort.mix.model import MixOptions


@dataclass(frozen=True)
class Command:
    help: str
    run: Callable[[Config, argparse.Namespace], None]
    arguments: Callable[[argparse.ArgumentParser], None] = lambda _: None


def status(config: Config, _: argparse.Namespace) -> None:
    connection = db.connect(config.database_path)
    queries = {
        "tracks": "SELECT count(*) FROM tracks",
        "releases": "SELECT count(*) FROM releases",
        "releases with styles": "SELECT count(*) FROM releases WHERE styles IS NOT NULL AND styles != '[]'",
        "analysed": "SELECT count(*) FROM analysis WHERE error IS NULL",
        "analysis errors": "SELECT count(*) FROM analysis WHERE error IS NOT NULL",
    }
    for label, query in queries.items():
        print(f"{label:>22}: {connection.execute(query).fetchone()[0]}")


def run_scan(config: Config, _: argparse.Namespace) -> None:
    print(scan.scan(config))


def run_discogs(config: Config, args: argparse.Namespace) -> None:
    print(discogs.lookup(config, retry_missing=args.retry_missing))


def discogs_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("--retry-missing", action="store_true", help="Retry releases that had no match last time")


def run_analyse(config: Config, args: argparse.Namespace) -> None:
    print(analyse.analyse(config, workers=args.workers, limit=args.limit, retry_errors=args.retry_errors))


def analyse_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("--workers", type=int, help="Parallel processes (default: CPU count minus two)")
    command.add_argument("--limit", type=int, help="Only analyse this many tracks")
    command.add_argument("--retry-errors", action="store_true", help="Retry tracks that failed last time")


def run_cluster(config: Config, _: argparse.Namespace) -> None:
    print(propose.propose(config))


def run_export(config: Config, _: argparse.Namespace) -> None:
    print(rekordbox.export(config))


def run_review(config: Config, args: argparse.Namespace) -> None:
    review.serve(config, args.port)


def review_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("--port", type=int, default=8765)


def describe(track: cluster.Track) -> str:
    return f"{track.artist or '?'} — {track.title or track.path}  ({track.bpm:.1f} BPM, {track.key or '?'})"


def run_next(config: Config, args: argparse.Namespace) -> None:
    library = suggest.load(config)
    matches = suggest.search(library, " ".join(args.query))
    if not matches:
        print("No track matches that search")
        return
    current = matches[0]
    print(f"After {describe(current)}" + (f"  [{len(matches) - 1} other matches, search more precisely to pick one]" if len(matches) > 1 else ""))
    tracks = {track.path: track for track in library.tracks}
    for item in suggest.suggestions(library, current.path, args.count):
        print(f"  {item['score']:.2f}  {describe(tracks[item['path']])}  ·  {item['key']}, {item['tempo']}, energy {item['energy']}")


def next_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("query", nargs="+", help="words from the artist, title or file name")
    command.add_argument("--count", type=int, default=12)


def print_progress(stage: str, share: float) -> None:
    print(f"{share:>5.0%}  {stage}", flush=True)


def mix_options(args: argparse.Namespace) -> MixOptions:
    return MixOptions(
        family=args.family,
        minutes=args.minutes,
        arc=args.arc,
        start=" ".join(args.start) if args.start else None,
        run=args.run,
        seed=args.seed,
        name=args.name,
        plan_only=args.plan_only,
        preview=args.preview,
        stems=not args.no_stems,
        loudness=args.loudness,
        save_run=args.save_run,
    )


def mix_summary(document: outputs.Document, folder: Path) -> str:
    minutes = round(document["seconds"] / 60)
    heading = f"{document['name']}: {minutes} min, {len(document['tracks'])} tracks"
    return "\n".join((heading, "", outputs.tracklist(document).rstrip("\n"), "", outputs.quality(document), f"Saved in {folder}"))


def run_mix(config: Config, args: argparse.Namespace) -> None:
    try:
        folder = generate.generate(config, mix_options(args), print_progress)
    except generate.MixError as error:
        sys.exit(f"Couldn't make the mix: {error}")
    document = outputs.load(config.mixes_dir, folder.name)
    print("\n" + (mix_summary(document, folder) if document else f"Saved in {folder}"))


def positive(text: str) -> float:
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("must be a number more than 0")
    return value


def non_negative(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("must be 0 or more")
    return value


def mix_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("--family", choices=list(roles.FAMILIES), help="Dance family to mix (default: the start track's, or House)")
    command.add_argument("--minutes", type=positive, default=60.0, help="Length of the mix (default: 60)")
    command.add_argument("--arc", choices=list(plan.ARCS), default="journey", help="Energy shape across the mix")
    opening = command.add_mutually_exclusive_group()
    opening.add_argument("--start", nargs="+", metavar="QUERY", help="Open with the track that best matches these words, or a full path")
    opening.add_argument("--run", metavar="NAME", help="Mix a saved run in its own order, by id or name")
    command.add_argument("--seed", type=non_negative, default=0, help="Another seed gives another mix from the same settings")
    command.add_argument("--name", help="Name of the mix (default: family and arc, or the run's name)")
    command.add_argument("--plan-only", action="store_true", help="Plan the tracklist and transitions without rendering audio")
    command.add_argument("--preview", action="store_true", help="Faster, lower-quality time-stretch")
    command.add_argument("--no-stems", action="store_true", help="Don't take vocals out where two vocals would clash")
    command.add_argument("--loudness", type=float, default=-14.0, help="Target loudness in LUFS (default: -14)")
    command.add_argument("--save-run", action="store_true", help="Also save the tracklist as a run")


def mix_state(item: outputs.Summary) -> str:
    return item["verdict"] or ("unchecked" if item["file"] else "plan only")


def mix_line(item: outputs.Summary) -> str:
    minutes = round(float(item["seconds"] or 0) / 60)
    created = (item["created"] or "").replace("T", " ")[:16]
    return f"{created}  {item['name']}  ·  {minutes} min, {item['tracks']} tracks, {mix_state(item)}  [{item['id']}]"


def run_mixes(config: Config, _: argparse.Namespace) -> None:
    found = outputs.list_mixes(config.mixes_dir)
    print("\n".join(mix_line(item) for item in found) if found else "No mixes yet: make one with crate mix")


def prepare_line(tallied: dict[str, int]) -> str:
    return f"{sum(tallied.values())} tracks: " + ", ".join(f"{number} {note}" for note, number in tallied.items())


def run_prepare(config: Config, args: argparse.Namespace) -> None:
    print(prepare_line(generate.tally(generate.prepare(config, args.family, args.limit, print_progress))))


def prepare_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("--family", choices=list(roles.FAMILIES), help="Dance family to prepare (default: House)")
    command.add_argument("--limit", type=int, help="Only analyse this many tracks, the most driving first")


def run_all(config: Config, _: argparse.Namespace) -> None:
    steps = {
        "scan": lambda: scan.scan(config),
        "discogs": lambda: discogs.lookup(config),
        "analyse": lambda: analyse.analyse(config),
        "cluster": lambda: propose.propose(config),
        "export": lambda: rekordbox.export(config),
    }
    for name, step in steps.items():
        print(f"== {name}", flush=True)
        print(step(), flush=True)


COMMANDS: dict[str, Command] = {
    "all": Command("Scan, look up, analyse, cluster and export in one go", run_all),
    "scan": Command("Find tracks and link Soulseek downloads to their wantlist release", run_scan),
    "discogs": Command("Look up Discogs genres and styles for each release", run_discogs, discogs_arguments),
    "analyse": Command("Analyse BPM, key, energy, style predictions and embeddings", run_analyse, analyse_arguments),
    "cluster": Command("Propose crates, mix and set-role playlists", run_cluster),
    "review": Command("Review and edit playlists in the browser", run_review, review_arguments),
    "export": Command("Write the playlists to rekordbox.xml", run_export),
    "next": Command("Suggest tracks to mix into after a given track", run_next, next_arguments),
    "mix": Command("Make a DJ mix from one dance family or a saved run", run_mix, mix_arguments),
    "mixes": Command("List the mixes made so far", run_mixes),
    "prepare": Command("Analyse a crate's beat grids and structure ahead of mixing", run_prepare, prepare_arguments),
    "status": Command("Show what has been scanned, looked up and analysed", status),
}


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="crate")
    sub = root.add_subparsers(dest="command", required=True)
    for name, command in COMMANDS.items():
        command.arguments(sub.add_parser(name, help=command.help))
    return root


def main(argv: list[str] | None = None) -> None:
    args = parser().parse_args(sys.argv[1:] if argv is None else argv)
    COMMANDS[args.command].run(Config.load(), args)
