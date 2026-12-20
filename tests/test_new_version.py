import base64
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from site_scripts import ROOT, script

new_version = script("new-version")

ENGINE = {"../build/engine/": "engine/"}
KEY_ID = bytes(range(1, 9))


def encoded(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


def public_key(key_id: bytes) -> str:
    return encoded(f"untrusted comment: minisign public key\n{base64.b64encode(b'Ed' + key_id + bytes(32)).decode()}\n")


KEY = public_key(KEY_ID)
OTHER_KEY = public_key(bytes(8))
SIGNED_BY_KEY = base64.b64encode(b"ED" + KEY_ID + bytes(64)).decode()


def signature(comment: str, line: str = SIGNED_BY_KEY) -> str:
    return encoded(f"untrusted comment: signature from tauri secret key\n{line}\ntrusted comment: {comment}\nb5UyfmJDYiPz\n")


SIGNED = signature("timestamp:1797791688\tfile:Crate.app.tar.gz\tversion:1.19.0")


@pytest.mark.parametrize(
    ("file", "key"),
    [
        (None, ""),
        ("", ""),
        ("\n", ""),
        (f"{KEY}\n", KEY),
        (f"  {KEY[:20]}\n{KEY[20:]}  \n", KEY),
    ],
)
def test_reads_the_public_key_without_its_whitespace(tmp_path: Path, file: str | None, key: str) -> None:
    path = tmp_path / "new-version.pub"
    if file is not None:
        path.write_text(file)

    assert new_version.public_key(path) == key


@pytest.mark.parametrize(
    ("key", "environ", "on"),
    [
        ("", {}, False),
        ("", {"TAURI_SIGNING_PRIVATE_KEY": "secret"}, False),
        (KEY, {}, False),
        (KEY, {"TAURI_SIGNING_PRIVATE_KEY": ""}, False),
        (KEY, {"TAURI_SIGNING_PRIVATE_KEY": " \n"}, False),
        (KEY, {"TAURI_SIGNING_PRIVATE_KEY_PASSWORD": "password"}, False),
        (KEY, {"TAURI_SIGNING_PRIVATE_KEY": "secret"}, True),
    ],
)
def test_switches_on_only_with_both_keys(key: str, environ: dict[str, str], on: bool) -> None:
    assert new_version.switched_on(key, environ) is on


@pytest.mark.parametrize(
    ("key", "environ", "stranded"),
    [
        ("", {}, False),
        ("", {"CRATE_RELEASE": "true"}, False),
        (KEY, {}, False),
        (KEY, {"CRATE_RELEASE": "false"}, False),
        (KEY, {"CRATE_RELEASE": "true", "TAURI_SIGNING_PRIVATE_KEY": "secret"}, False),
        (KEY, {"CRATE_RELEASE": "true"}, True),
        (KEY, {"CRATE_RELEASE": "true", "TAURI_SIGNING_PRIVATE_KEY": ""}, True),
        (KEY, {"CRATE_RELEASE": "true", "TAURI_SIGNING_PRIVATE_KEY": " \n"}, True),
    ],
)
def test_a_release_with_a_public_key_needs_the_signing_key(key: str, environ: dict[str, str], stranded: bool) -> None:
    assert new_version.stranded(key, environ) is stranded


@pytest.mark.parametrize(("key", "signing"), [("", False), ("", True), (KEY, False)])
def test_without_both_keys_the_build_is_as_before(key: str, signing: bool) -> None:
    assert new_version.config("1.19.0", key, signing) == {"version": "1.19.0", "bundle": {"resources": ENGINE}}


def test_with_both_keys_the_build_signs_an_archive_and_trusts_the_key() -> None:
    assert new_version.config("1.19.0", KEY, True) == {
        "version": "1.19.0",
        "bundle": {"resources": ENGINE, "createUpdaterArtifacts": True},
        "plugins": {
            "updater": {
                "pubkey": KEY,
                "endpoints": ["https://github.com/m7kvqbe1/crate/releases/latest/download/latest.json"],
                "requireSignedVersion": True,
            }
        },
    }


def test_the_feed_points_every_mac_platform_at_this_version() -> None:
    published = datetime(2026, 12, 20, 19, 30, 5, tzinfo=timezone(timedelta(hours=1)))

    assert new_version.feed("1.19.0", SIGNED, KEY, published) == {
        "version": "1.19.0",
        "pub_date": "2026-12-20T18:30:05Z",
        "platforms": {
            name: {"signature": SIGNED, "url": "https://github.com/m7kvqbe1/crate/releases/download/v1.19.0/Crate.app.tar.gz"}
            for name in ("darwin-aarch64-app", "darwin-aarch64")
        },
    }


@pytest.mark.parametrize(
    ("sig", "key", "message"),
    [
        (signature("timestamp:1797791688\tfile:Crate.app.tar.gz\tversion:1.18.0"), KEY, "signed for version 1.18.0, not 1.19.0"),
        (signature("timestamp:1797791688\tfile:Crate.app.tar.gz"), KEY, "signed for version unknown, not 1.19.0"),
        (SIGNED, OTHER_KEY, "signed with key 0807060504030201, but new-version.pub is key 0000000000000000"),
        ("not base64!", KEY, "Crate.app.tar.gz.sig is not in minisign's format"),
        (base64.b64encode(b"\xff\xfe").decode(), KEY, "Crate.app.tar.gz.sig is not in minisign's format"),
        (base64.b64encode(b"untrusted comment: nothing else\n").decode(), KEY, "Crate.app.tar.gz.sig is not in minisign's format"),
        (signature("version:1.19.0", "not base64!"), KEY, "Crate.app.tar.gz.sig is not in minisign's format"),
        (SIGNED, "not base64!", "new-version.pub is not in minisign's format"),
    ],
)
def test_the_feed_refuses_a_signature_the_app_would_refuse(sig: str, key: str, message: str) -> None:
    with pytest.raises(new_version.Unsigned, match=message):
        new_version.feed("1.19.0", sig, key, datetime.now(new_version.UTC))


def run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, key: str, environ: dict[str, str], *argv: str) -> None:
    pub = tmp_path / "new-version.pub"
    pub.write_text(key)
    monkeypatch.setattr(new_version, "PUBLIC_KEY", pub)
    new_version.main(list(argv), environ)


@pytest.mark.parametrize(
    ("key", "environ", "signed"),
    [("", {}, False), ("", {"TAURI_SIGNING_PRIVATE_KEY": "secret"}, False), (KEY, {"TAURI_SIGNING_PRIVATE_KEY": "secret"}, True)],
)
def test_prints_the_build_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], key: str, environ: dict[str, str], signed: bool
) -> None:
    run(monkeypatch, tmp_path, key, environ, "config", "1.19.0")

    printed = json.loads(capsys.readouterr().out)
    assert printed["version"] == "1.19.0"
    assert ("createUpdaterArtifacts" in printed["bundle"]) is signed


def test_writes_the_feed_from_the_signature_tauri_wrote(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "Crate.app.tar.gz.sig").write_text(SIGNED)
    output = tmp_path / "latest.json"

    run(monkeypatch, tmp_path, KEY, {"TAURI_SIGNING_PRIVATE_KEY": "secret"}, "feed", "1.19.0", str(tmp_path), str(output))

    written = json.loads(output.read_text())
    assert written["version"] == "1.19.0"
    assert {platform["signature"] for platform in written["platforms"].values()} == {SIGNED}


def test_writes_no_feed_when_switched_off(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    output = tmp_path / "latest.json"

    run(monkeypatch, tmp_path, "", {"TAURI_SIGNING_PRIVATE_KEY": "secret"}, "feed", "1.19.0", str(tmp_path), str(output))

    assert not output.exists()
    assert "No new-version files" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("file", "message"),
    [
        (None, "No such file"),
        (signature("timestamp:1797791688\tversion:1.18.0"), "signed for version 1.18.0, not 1.19.0"),
        (signature("timestamp:1797791688\tversion:1.19.0", base64.b64encode(b"ED" + bytes(72)).decode()), "is key 0807060504030201"),
    ],
)
def test_a_signed_build_without_a_matching_signature_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, file: str | None, message: str
) -> None:
    if file is not None:
        (tmp_path / "Crate.app.tar.gz.sig").write_text(file)
    output = tmp_path / "latest.json"

    with pytest.raises((SystemExit, FileNotFoundError), match=message):
        run(monkeypatch, tmp_path, KEY, {"TAURI_SIGNING_PRIVATE_KEY": "secret"}, "feed", "1.19.0", str(tmp_path), str(output))

    assert not output.exists()


def test_the_committed_public_key_is_empty_or_a_minisign_key() -> None:
    key = new_version.public_key(ROOT / "desktop" / "new-version.pub")
    lines = base64.b64decode(key).decode().splitlines() if key else []

    assert key == "" or (lines[0].startswith("untrusted comment: ") and base64.b64decode(lines[1])[:2] == b"Ed")


@pytest.mark.parametrize("command", [("config", "1.19.0"), ("feed", "1.19.0", ".", "latest.json")])
def test_a_release_without_the_signing_key_fails_before_building(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], command: tuple[str, ...]
) -> None:
    with pytest.raises(SystemExit, match="new-version.pub is set but TAURI_SIGNING_PRIVATE_KEY is empty"):
        run(monkeypatch, tmp_path, KEY, {"CRATE_RELEASE": "true", "TAURI_SIGNING_PRIVATE_KEY": ""}, *command)

    assert capsys.readouterr().out == ""
