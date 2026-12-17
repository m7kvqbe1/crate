import json
import os
import shutil
import subprocess
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from crate import tagging
from crate.files import moment, staged, synced
from crate.retag import CONFIDENCES, Confidence, PlanFile


class Refused(Exception):
    pass


@dataclass(frozen=True)
class Result:
    path: str
    outcome: str
    detail: str = ""


def clone(source: Path, target: Path) -> None:
    target.unlink(missing_ok=True)
    if subprocess.run(["cp", "-c", "-p", str(source), str(target)], capture_output=True).returncode != 0:
        shutil.copy2(source, target)


def unchanged(path: Path, expected: dict[str, int | None]) -> os.stat_result:
    found = path.stat()
    if (found.st_size, found.st_mtime_ns) != (expected["size"], expected["mtime_ns"]):
        raise Refused("changed since the plan was made")
    return found


def retagged(path: Path, expected: dict[str, int | None], change: Callable[[tagging.Opened], dict[str, object]], record: TextIO) -> None:
    before = unchanged(path, expected)
    with staged(path, path.suffix) as temp:
        clone(path, temp)
        found = tagging.opened(temp)
        if found is None:
            raise Refused("can't read its tags")
        line = change(found)
        os.utime(temp, ns=(before.st_atime_ns, before.st_mtime_ns))
        after = temp.stat()
        record.write(json.dumps({**line, "path": str(path), "size": after.st_size, "mtime_ns": after.st_mtime_ns}) + "\n")
        record.flush()
        synced(record.fileno())


def planned_change(file: PlanFile) -> Callable[[tagging.Opened], dict[str, object]]:
    def change(found: tagging.Opened) -> dict[str, object]:
        if found.codec.name != file["format"]:
            raise Refused(f"now reads as {found.codec.name}, not {file['format']}")
        original = tagging.raw(found, tagging.keys(found, file["changes"]))
        wanted = {key: [file["proposed"][field]] for field in file["changes"] for key in found.codec.keys[field]}
        tagging.put(found, wanted)
        return {"original": original}

    return change


def restoring(line: dict[str, object]) -> Callable[[tagging.Opened], dict[str, object]]:
    def change(found: tagging.Opened) -> dict[str, object]:
        tagging.put(found, line["original"])
        return {"original": line["original"]}

    return change


def attempt(path: str, step: Callable[[], None]) -> Result:
    try:
        step()
    except Refused as reason:
        return Result(path, "refused", str(reason))
    except Exception as error:
        return Result(path, "failed", f"{type(error).__name__}: {error}")
    return Result(path, "written")


def eligible(file: PlanFile, minimum: Confidence) -> bool:
    return bool(file["changes"]) and CONFIDENCES.index(file["confidence"]) <= CONFIDENCES.index(minimum)


def write(plan_path: Path, minimum: Confidence) -> tuple[list[Result], Path]:
    files: list[PlanFile] = json.loads(plan_path.read_text(encoding="utf-8"))["files"]
    record_path = plan_path.with_name(f"undo-{moment()}.jsonl")
    chosen = [file for file in files if eligible(file, minimum)]
    with record_path.open("a", encoding="utf-8") as record:
        results = [
            attempt(file["path"], lambda file=file: retagged(Path(file["path"]), file, planned_change(file), record)) for file in chosen
        ]
    return results, record_path


def undo(record_path: Path) -> list[Result]:
    lines = [json.loads(text) for text in record_path.read_text(encoding="utf-8").splitlines() if text.strip()]
    done = record_path.with_name(f"{record_path.stem}-undone-{moment()}.jsonl")
    with done.open("a", encoding="utf-8") as record:
        return [attempt(line["path"], lambda line=line: retagged(Path(line["path"]), line, restoring(line), record)) for line in reversed(lines)]


def summarise(results: list[Result], verb: str) -> str:
    counts = Counter(result.outcome for result in results)
    problems = [f"  {result.outcome}: {result.path}: {result.detail}" for result in results if result.outcome != "written"]
    return "\n".join([f"{verb} {counts['written']:,} files; {counts['refused']:,} refused, {counts['failed']:,} failed", *problems])
