import html
import json
from collections import Counter
from itertools import groupby
from pathlib import Path

from crate.files import written
from crate.retag import CONFIDENCES, PlanFile

ORDER = {"none": 0, "low": 1, "medium": 2, "high": 3}
STYLE = """
body{font:14px/1.4 -apple-system,system-ui,sans-serif;margin:24px;color:#1b1b1f}
h1{font-size:20px}pre{background:#f4f4f6;padding:12px;border-radius:6px}
.bar{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #ddd;display:flex;gap:16px;align-items:center}
table{border-collapse:collapse;width:100%}td,th{padding:6px 8px;border-bottom:1px solid #eee;vertical-align:top;text-align:left}
.c{font-weight:600;border-radius:4px;padding:1px 6px;color:#fff}.high{background:#2e7d32}.medium{background:#c77700}
.low{background:#c62828}.none{background:#555}.path{color:#666;font-size:12px}.reasons{font-size:12px;color:#444}
.f{font-size:12px}.f b{display:inline-block;min-width:110px}.old{color:#a33;text-decoration:line-through}.new{color:#1b5e20}
"""
SCRIPT = """
const boxes=[...document.querySelectorAll('.bar input[type=checkbox]')],search=document.querySelector('#q');
function apply(){const on=new Set(boxes.filter(b=>b.checked).map(b=>b.value)),q=search.value.toLowerCase(),
changed=on.has('changed');for(const row of document.querySelectorAll('tbody tr')){row.hidden=!on.has(row.dataset.c)
||(changed&&row.dataset.n==='0')||(q&&!row.textContent.toLowerCase().includes(q))}}
boxes.forEach(b=>b.addEventListener('change',apply));search.addEventListener('input',apply);
"""


def summary(document: dict[str, object]) -> str:
    files: list[PlanFile] = document["files"]
    confidences = Counter(file["confidence"] for file in files)
    by_release = [list(group) for _, group in groupby(files, key=lambda file: file["release_key"])]
    full = sum(all(file["confidence"] == "high" for file in group) for group in by_release)
    unmatched = Counter(file["reasons"][0] for file in files if file["confidence"] == "none")
    fields = Counter(field for file in files for field in file["changes"])
    changing = sum(bool(file["changes"]) for file in files)
    lines = [
        f"Files: {len(files):,} ({', '.join(f'{confidences[level]:,} {level}' for level in CONFIDENCES)})",
        f"Files whose tags would change: {changing:,}",
        f"Releases: {len(by_release):,} matched against Discogs, {full:,} with every file high",
        *([f"Discogs couldn't give {len(document['missing_releases']):,} releases"] if document["missing_releases"] else []),
        *([f"Stopped early: Discogs {document['stopped']}"] if document["stopped"] else []),
        "Unmatched files:",
        *(f"  {count:>6,}  {reason}" for reason, count in unmatched.most_common()),
        "Fields that would change:",
        *(f"  {count:>6,}  {field}" for field, count in fields.most_common()),
    ]
    return "\n".join(lines)


def change(field: str, file: PlanFile) -> str:
    old = file["current"].get(field)
    shown = f'<span class="old">{html.escape(old)}</span> → ' if old else ""
    return f'<div class="f"><b>{field}</b>{shown}<span class="new">{html.escape(file["proposed"][field])}</span></div>'


def row(file: PlanFile) -> str:
    path = Path(file["path"])
    link = f'<a href="https://www.discogs.com/release/{file["release_id"]}">{html.escape(file["release"])}</a>'
    matched = html.escape(f"{file['position']} · {file['discogs_title']}") if file["position"] is not None else "—"
    return (
        f'<tr data-c="{file["confidence"]}" data-n="{len(file["changes"])}">'
        f'<td><span class="c {file["confidence"]}">{file["confidence"]}</span></td>'
        f'<td>{html.escape(path.name)}<div class="path">{html.escape(str(path.parent))}</div></td>'
        f'<td>{link}<div>{matched}</div><div class="reasons">{html.escape("; ".join(file["reasons"]))}</div></td>'
        f"<td>{''.join(change(field, file) for field in file['changes']) or 'no change'}</td></tr>"
    )


def page(document: dict[str, object]) -> str:
    files: list[PlanFile] = sorted(document["files"], key=lambda file: (ORDER[file["confidence"]], file["path"]))
    boxes = "".join(f'<label><input type="checkbox" value="{level}" checked> {level}</label>' for level in reversed(CONFIDENCES))
    return (
        f"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Crate Dig retag plan</title><style>{STYLE}</style>"
        f"</head><body><h1>Retag plan, {html.escape(str(document['created']))}</h1><pre>{html.escape(summary(document))}</pre>"
        f'<div class="bar">{boxes}<label><input type="checkbox" value="changed"> only files that would change</label>'
        f'<input id="q" type="search" placeholder="Filter by file, release or reason"></div>'
        f"<table><thead><tr><th></th><th>File</th><th>Discogs</th><th>Changes</th></tr></thead><tbody>"
        f"{''.join(row(file) for file in files)}</tbody></table><script>{SCRIPT}</script></body></html>"
    )


def report(plan_path: Path) -> str:
    document = json.loads(plan_path.read_text(encoding="utf-8"))
    text = summary(document)
    written(plan_path.with_name("summary.txt"), text + "\n")
    written(plan_path.with_name("report.html"), page(document))
    return text
