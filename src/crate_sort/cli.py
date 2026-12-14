import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass

from crate_sort import analyse, cluster, db, discogs, propose, rekordbox, review, scan, suggest
from crate_sort.config import Config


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
    "cluster": Command("Propose vibe, mix and set-role playlists", run_cluster),
    "review": Command("Review and edit playlists in the browser", run_review, review_arguments),
    "export": Command("Write the playlists to rekordbox.xml", run_export),
    "next": Command("Suggest tracks to mix into after a given track", run_next, next_arguments),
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
    COMMANDS[args.command].run(Config(), args)
