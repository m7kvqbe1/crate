# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
import argparse
import base64
import binascii
import json
import os
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_KEY = ROOT / "desktop" / "new-version.pub"
RELEASES = "https://github.com/m7kvqbe1/crate/releases"
FEED = f"{RELEASES}/latest/download/latest.json"
ARCHIVE = "Crate.app.tar.gz"
SIGNATURE = f"{ARCHIVE}.sig"
PLATFORMS = ("darwin-aarch64-app", "darwin-aarch64")
ENGINE = {"../build/engine/": "engine/"}
SIGNING_KEY = "TAURI_SIGNING_PRIVATE_KEY"
RELEASE = "CRATE_RELEASE"
TRUSTED = "trusted comment: "


class Unsigned(Exception):
    pass


def public_key(path: Path) -> str:
    return "".join(path.read_text().split()) if path.is_file() else ""


def switched_on(key: str, environ: Mapping[str, str]) -> bool:
    return bool(key) and bool(environ.get(SIGNING_KEY, "").strip())


def stranded(key: str, environ: Mapping[str, str]) -> bool:
    return bool(key) and environ.get(RELEASE, "") == "true" and not switched_on(key, environ)


def config(version: str, key: str, signing: bool) -> dict[str, object]:
    if not (key and signing):
        return {"version": version, "bundle": {"resources": ENGINE}}
    return {
        "version": version,
        "bundle": {"resources": ENGINE, "createUpdaterArtifacts": True},
        "plugins": {"updater": {"pubkey": key, "endpoints": [FEED], "requireSignedVersion": True}},
    }


def minisign(encoded: str, name: str) -> list[str]:
    try:
        lines = base64.b64decode(encoded, validate=True).decode().splitlines()
        return [line for line in lines if line and not line.startswith("untrusted comment: ")]
    except (binascii.Error, UnicodeDecodeError) as error:
        raise Unsigned(f"{name} is not in minisign's format") from error


def key_id(lines: list[str], name: str) -> str:
    try:
        return base64.b64decode(lines[0], validate=True)[2:10][::-1].hex().upper()
    except (binascii.Error, IndexError) as error:
        raise Unsigned(f"{name} is not in minisign's format") from error


def signed_version(lines: list[str]) -> str:
    comments = [line.removeprefix(TRUSTED) for line in lines if line.startswith(TRUSTED)]
    fields = [field.removeprefix("version:") for comment in comments for field in comment.split("\t") if field.startswith("version:")]
    return fields[0] if fields else ""


def feed(version: str, signature: str, key: str, published: datetime) -> dict[str, object]:
    lines = minisign(signature, SIGNATURE)
    signed_by = key_id(lines, SIGNATURE)
    trusted = key_id(minisign(key, PUBLIC_KEY.name), PUBLIC_KEY.name)
    if signed_by != trusted:
        raise Unsigned(f"{SIGNATURE} was signed with key {signed_by}, but {PUBLIC_KEY.name} is key {trusted}")
    signed = signed_version(lines)
    if signed != version:
        raise Unsigned(f"{SIGNATURE} was signed for version {signed or 'unknown'}, not {version}")
    platform = {"signature": signature, "url": f"{RELEASES}/download/v{version}/{ARCHIVE}"}
    return {
        "version": version,
        "pub_date": published.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platforms": {name: platform for name in PLATFORMS},
    }


def print_config(args: argparse.Namespace, key: str, signing: bool) -> None:
    print(json.dumps(config(args.version, key, signing)))


def write_feed(args: argparse.Namespace, key: str, signing: bool) -> None:
    if not signing:
        print(f"No new-version files: {SIGNING_KEY} or {PUBLIC_KEY.name} is empty", file=sys.stderr)
        return
    signature = (args.bundle / SIGNATURE).read_text().strip()
    args.output.write_text(json.dumps(feed(args.version, signature, key, datetime.now(UTC)), indent=2) + "\n")


def main(argv: list[str] | None = None, environ: Mapping[str, str] = os.environ) -> None:
    parser = argparse.ArgumentParser(description="Sign new versions of the Mac app when a signing key is set")
    commands = parser.add_subparsers(required=True)
    printing = commands.add_parser("config", help="print the --config for tauri build")
    printing.add_argument("version")
    printing.set_defaults(run=print_config)
    writing = commands.add_parser("feed", help="write latest.json for the signed archive, if there is one")
    writing.add_argument("version")
    writing.add_argument("bundle", type=Path, help="the folder tauri build wrote Crate.app.tar.gz to")
    writing.add_argument("output", type=Path)
    writing.set_defaults(run=write_feed)
    args = parser.parse_args(argv)
    key = public_key(PUBLIC_KEY)
    if stranded(key, environ):
        sys.exit(f"{PUBLIC_KEY.name} is set but {SIGNING_KEY} is empty: a release without it could never take a new version")
    try:
        args.run(args, key, switched_on(key, environ))
    except Unsigned as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
