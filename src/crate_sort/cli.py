import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass

from crate_sort import db, scan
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


COMMANDS: dict[str, Command] = {
    "scan": Command("Find tracks and link Soulseek downloads to their wantlist release", run_scan),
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
