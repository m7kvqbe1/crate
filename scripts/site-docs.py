# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown-it-py>=3,<5"]
# ///
import argparse
import html
import json
import posixpath
import re
import shutil
import struct
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.token import Token

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = ROOT / "site"
REPO = "https://github.com/m7kvqbe1/crate"
HOME = "https://m7kvqbe1.github.io/crate/"
INDEX = "index"
UNLISTED = {"development", "install", "rekordbox", "usb"}
ALERTS = {"NOTE": "Note", "TIP": "Tip", "IMPORTANT": "Important", "WARNING": "Careful", "CAUTION": "Careful"}
ALERT = re.compile(r"^\[!(" + "|".join(ALERTS) + r")\]\s*")
PLACEHOLDER = re.compile(r"^<!-- crate:([a-z]+) -->$")
EXTERNAL = ("http://", "https://", "mailto:")
SEE_ALSO = "See also"
JUMPS_FROM = 3
USAGE_WIDTH = 76
RELEASE_KINDS = {"Features": "New", "Bug Fixes": "Fixed", "Performance Improvements": "Faster"}
SCALE = 2


class Problem(Exception):
    pass


@dataclass
class Page:
    id: str
    section: str
    title: str
    summary: str
    body: str
    command: str | None = None
    headings: list[tuple[str, str]] = field(default_factory=list)
    anchors: set[str] = field(default_factory=set)
    links: list[tuple[str, str]] = field(default_factory=list)
    content: str = ""

    @property
    def depth(self) -> int:
        return self.id.count("/")

    @property
    def docs_root(self) -> str:
        return "../" * self.depth

    @property
    def site_root(self) -> str:
        return "../" * (self.depth + 1)


@dataclass
class Site:
    nav: list[dict]
    pages: dict[str, Page]
    commands: dict[str, dict]
    keys: dict
    releases: list[dict]
    version: str | None
    problems: list[str] = field(default_factory=list)

    @property
    def order(self) -> list[Page]:
        return [self.pages[page_id] for section in self.nav for page_id in section["pages"] if page_id in self.pages]


def escape(text: str) -> str:
    return html.escape(text, quote=True)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def front_matter(text: str, source: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        raise Problem(f"{source}: starts without a front matter block")
    head, _, body = text[4:].partition("\n---\n")
    pairs = (line.split(":", 1) for line in head.splitlines() if line.strip())
    fields = {name.strip(): value.strip().strip('"') for name, value in pairs}
    missing = [name for name in ("title", "summary") if not fields.get(name)]
    if missing:
        raise Problem(f"{source}: front matter needs {' and '.join(missing)}")
    return fields, body


def load_page(page_id: str, section: str) -> Page:
    path = DOCS / f"{page_id}.md"
    fields, body = front_matter(path.read_text(), f"docs/{page_id}.md")
    return Page(page_id, section, fields["title"], fields["summary"], body, fields.get("command"))


def load_pages(nav: list[dict], allow_missing: bool) -> tuple[dict[str, Page], list[str]]:
    wanted = [(INDEX, "")] + [(page_id, section["title"]) for section in nav for page_id in section["pages"]]
    problems = []
    pages = {}
    for page_id, section in wanted:
        if not (DOCS / f"{page_id}.md").exists():
            if not allow_missing:
                problems.append(f"docs/nav.json lists {page_id}, but docs/{page_id}.md isn't there")
            continue
        try:
            pages[page_id] = load_page(page_id, section)
        except Problem as problem:
            problems.append(str(problem))
    listed = {page_id for page_id, _ in wanted}
    written = {path.relative_to(DOCS).with_suffix("").as_posix() for path in DOCS.rglob("*.md")}
    strays = sorted(page_id for page_id in written - listed - UNLISTED if not page_id.split("/")[-1].startswith("_"))
    return pages, problems + [f"docs/{page_id}.md isn't in docs/nav.json" for page_id in strays]


def markdown() -> MarkdownIt:
    parser = MarkdownIt("commonmark", {"html": True}).enable("table")
    parser.add_render_rule("fence", lambda self, tokens, index, options, env: terminal(tokens[index]))
    parser.add_render_rule("table_open", lambda self, tokens, index, options, env: '<div class="scroll"><table>\n')
    parser.add_render_rule("table_close", lambda self, tokens, index, options, env: "</table></div>\n")
    return parser


def terminal(token: Token) -> str:
    lines = token.content.rstrip("\n").split("\n")
    commands = [line[2:] for line in lines if line.startswith("$ ")] if token.info.strip() == "console" else []
    shown = "\n".join(
        f'<span class="p">$</span> <span class="cmd">{escape(line[2:])}</span>' if commands and line.startswith("$ ") else escape(line)
        for line in lines
    )
    if not commands:
        return f'<div class="term"><pre>{shown}</pre></div>\n'
    copied = escape("\n".join(commands))
    return f'<div class="term copyable"><pre>{shown}</pre><button class="copy" type="button" data-copy="{copied}">Copy</button></div>\n'


def plain(inline: Token) -> str:
    return "".join(child.content for child in inline.children or [] if child.type in ("text", "code_inline"))


def html_block(content: str) -> Token:
    token = Token("html_block", "", 0)
    token.content = content
    return token


def name_headings(tokens: list[Token], page: Page, site: Site) -> None:
    for index, token in enumerate(tokens):
        if token.type != "heading_open":
            continue
        text = plain(tokens[index + 1])
        if token.tag == "h1":
            site.problems.append(f"docs/{page.id}.md: '# {text}' repeats the title, which comes from the front matter")
        anchor = slug(text)
        if anchor in page.anchors:
            site.problems.append(f"docs/{page.id}.md: two headings are called '{text}'")
        page.anchors.add(anchor)
        token.attrSet("id", anchor)
        if token.tag == "h2":
            page.headings.append((anchor, text))


def mark_alerts(tokens: list[Token], parser: MarkdownIt) -> None:
    closers = []
    for index, token in enumerate(tokens):
        if token.type == "blockquote_open":
            inline = tokens[index + 2] if index + 2 < len(tokens) and tokens[index + 2].type == "inline" else None
            found = ALERT.match(inline.content) if inline else None
            closers.append(bool(found))
            if found:
                token.tag = "div"
                token.attrSet("class", "note")
                token.attrSet("data-title", ALERTS[found.group(1)])
                inline.content = inline.content[found.end() :]
                inline.children = parser.parseInline(inline.content)[0].children
        if token.type == "blockquote_close" and closers.pop():
            token.tag = "div"


def mark_see_also(tokens: list[Token]) -> None:
    for index, token in enumerate(tokens):
        after = tokens[index + 3] if index + 3 < len(tokens) else None
        if token.type == "heading_open" and plain(tokens[index + 1]) == SEE_ALSO and after and after.type == "bullet_list_open":
            after.attrSet("class", "jumps")


def image_size(path: Path) -> tuple[int, int] | None:
    with path.open("rb") as file:
        head = file.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def figure(image: Token, page: Page, site: Site) -> str:
    source = image.attrGet("src") or ""
    path = DOCS / posixpath.normpath(posixpath.join(posixpath.dirname(page.id), source))
    if not path.is_file():
        site.problems.append(f"docs/{page.id}.md: the picture {source} isn't there")
        return ""
    size = image_size(path)
    box = f' width="{size[0] // SCALE}" height="{size[1] // SCALE}"' if size else ""
    caption = image.attrGet("title")
    described = f"<figcaption>{markdown().renderInline(caption)}</figcaption>" if caption else ""
    return f'<figure><img src="{escape(source)}" alt="{escape(image.content)}"{box} loading="lazy">{described}</figure>\n'


def lift_figures(tokens: list[Token], page: Page, site: Site) -> list[Token]:
    lifted = []
    skip = 0
    for index, token in enumerate(tokens):
        if skip:
            skip -= 1
            continue
        inline = tokens[index + 1] if token.type == "paragraph_open" else None
        children = inline.children or [] if inline else []
        if len(children) == 1 and children[0].type == "image":
            lifted.append(html_block(figure(children[0], page, site)))
            skip = 2
            continue
        lifted.append(token)
    return lifted


def resolve(link: str, page: Page, site: Site) -> str:
    if link.startswith(EXTERNAL):
        return link
    path, _, anchor = link.partition("#")
    if not path:
        page.links.append((page.id, anchor))
        return link
    if not path.endswith(".md"):
        site.problems.append(f"docs/{page.id}.md: the link {link} isn't a docs page; give files outside docs/ a full URL")
        return link
    target = posixpath.normpath(posixpath.join(posixpath.dirname(page.id), path))[: -len(".md")]
    if target not in site.pages and not any(target in section["pages"] for section in site.nav):
        site.problems.append(f"docs/{page.id}.md: the link {link} goes to a page that isn't in docs/nav.json")
    page.links.append((target, anchor))
    return f"{path[: -len('.md')]}.html{'#' + anchor if anchor else ''}"


def point_links(tokens: list[Token], page: Page, site: Site) -> None:
    for token in tokens:
        for child in token.children or []:
            if child.type == "link_open":
                child.attrSet("href", resolve(child.attrGet("href") or "", page, site))


def wrapped(parts: list[str], lead: str) -> str:
    lines = [lead]
    for part in parts:
        if len(lines[-1]) + 1 + len(part) > USAGE_WIDTH and lines[-1].strip() != lead:
            lines.append(" " * len(lead))
        lines[-1] = f"{lines[-1]} {part}"
    return "\n".join(lines)


def usage(page: Page, site: Site) -> str:
    command = site.commands[page.command]
    lead = f"crate {page.command}"
    shown = escape(wrapped(command["usage"], lead))
    return f'<div class="term"><pre><span class="hi">{escape(lead)}</span>{shown[len(lead) :]}</pre></div>\n'


def option_row(option: dict) -> str:
    choices = f" One of {', '.join(f'<code>{escape(choice)}</code>' for choice in option['choices'])}." if option["choices"] else ""
    default = escape(option["default"]) if option["default"] is not None else ""
    return f'<tr><td class="opt">{escape(option["name"])}</td><td>{default}</td><td>{escape(option["help"])}.{choices}</td></tr>'


def options(page: Page, site: Site) -> str:
    rows = site.commands[page.command]["options"]
    if not rows:
        return "<p>This command takes no options.</p>\n"
    head = "<thead><tr><th>Option</th><th>Default</th><th>What it does</th></tr></thead>"
    return f'<div class="scroll"><table>{head}<tbody>{"".join(map(option_row, rows))}</tbody></table></div>\n'


def key_caps(keys: str) -> str:
    return " ".join(f"<kbd>{escape(key)}</kbd>" for key in keys.split())


def key_table(rows: list[dict[str, str]]) -> str:
    body = "".join(f'<tr><td class="kbds">{key_caps(row["keys"])}</td><td>{escape(row["does"])}</td></tr>' for row in rows)
    return f'<div class="scroll"><table><tbody>{body}</tbody></table></div>\n'


def keys(page: Page, site: Site) -> str:
    sections = [*site.keys["sections"], {"title": "Zoom", "keys": site.keys["zoom"]["desktop"]}]
    for section in sections:
        page.anchors.add(slug(section["title"]))
        page.headings.append((slug(section["title"]), section["title"]))
    return "".join(f'<h2 id="{slug(section["title"])}">{escape(section["title"])}</h2>\n{key_table(section["keys"])}' for section in sections)


def release_line(line: str) -> str:
    kind = re.match(r"^### (.+)$", line)
    if kind:
        return f"### {RELEASE_KINDS.get(kind.group(1), kind.group(1))}"
    return re.sub(r"^(\* )(\w)", lambda start: start.group(1) + start.group(2).upper(), line)


def release_notes(body: str) -> str:
    kept = [release_line(line) for line in body.splitlines() if not re.match(r"^#{1,2} ", line)]
    tidy = re.sub(r"\s*\(\[[0-9a-f]{7,}\]\([^)]*\)\)", "", "\n".join(kept))
    tidy = re.sub(r"\s*\(\[#\d+\]\([^)]*\)\)", "", tidy)
    return markdown().render(tidy)


def release(found: dict, page: Page) -> str:
    version = found["tag_name"].lstrip("v")
    published = datetime.fromisoformat(found["published_at"].replace("Z", "+00:00"))
    page.anchors.add(slug(version))
    heading = f'<h2 id="{slug(version)}">{escape(version)} <span class="when">{published.day} {published:%B %Y}</span></h2>\n'
    return heading + release_notes(found.get("body") or "")


def releases(page: Page, site: Site) -> str:
    if not site.releases:
        return f'<p>Every release and what changed in it is listed on <a href="{REPO}/releases">GitHub</a>.</p>\n'
    return "".join(release(found, page) for found in site.releases if not found.get("draft") and not found.get("prerelease"))


def contents_section(section: dict, site: Site) -> str:
    rows = "".join(
        f'<li><a href="{page_id}.html">{escape(site.pages[page_id].title)}</a><span>{markdown().renderInline(site.pages[page_id].summary)}</span></li>'
        for page_id in section["pages"]
        if page_id in site.pages
    )
    return f'<h2 id="{slug(section["title"])}">{escape(section["title"])}</h2>\n<ul class="index">{rows}</ul>\n'


def contents(page: Page, site: Site) -> str:
    return "".join(contents_section(section, site) for section in site.nav)


GENERATED = {"usage": usage, "options": options, "keys": keys, "releases": releases, "contents": contents}
NEEDS_COMMAND = {"usage", "options"}


def fill_placeholders(tokens: list[Token], page: Page, site: Site) -> None:
    for token in tokens:
        found = PLACEHOLDER.match(token.content.strip()) if token.type == "html_block" else None
        if not found:
            continue
        name = found.group(1)
        if name not in GENERATED:
            site.problems.append(f"docs/{page.id}.md: nothing fills in <!-- crate:{name} -->")
            continue
        if name in NEEDS_COMMAND and page.command not in site.commands:
            site.problems.append(f"docs/{page.id}.md: 'command: {page.command}' in the front matter isn't a crate command")
            continue
        token.content = GENERATED[name](page, site)


def render_body(page: Page, site: Site) -> str:
    parser = markdown()
    tokens = parser.parse(page.body)
    name_headings(tokens, page, site)
    mark_alerts(tokens, parser)
    mark_see_also(tokens)
    point_links(tokens, page, site)
    fill_placeholders(tokens, page, site)
    return parser.renderer.render(lift_figures(tokens, page, site), parser.options, {})


def jumps(page: Page) -> str:
    listed = [(anchor, text) for anchor, text in page.headings if text != SEE_ALSO]
    if len(listed) < JUMPS_FROM or page.id == INDEX:
        return ""
    links = "".join(f'<a class="jump" href="#{anchor}">{escape(text)}</a>' for anchor, text in listed)
    return f'<nav class="jumps" aria-label="On this page">{links}</nav>\n'


def toc(page: Page, site: Site) -> str:
    def row(page_id: str) -> str:
        current = ' class="on" aria-current="page"' if page_id == page.id else ""
        return f'<li><a href="{page.docs_root}{page_id}.html"{current}>{escape(site.pages[page_id].title)}</a></li>'

    def block(section: dict) -> str:
        rows = "".join(row(page_id) for page_id in section["pages"] if page_id in site.pages)
        opened = " open" if page.id in section["pages"] else ""
        return f"<details{opened}><summary>{escape(section['title'])}</summary><ul>{rows}</ul></details>"

    return "".join(block(section) for section in site.nav)


def pager(page: Page, site: Site) -> tuple[str, str]:
    order = site.order
    place = order.index(page) if page in order else -1
    before = order[place - 1] if place > 0 else site.pages.get(INDEX) if place == 0 else None
    after = order[place + 1] if place + 1 < len(order) else None
    previous = f'<a rel="prev" href="{page.docs_root}{before.id}.html">← {escape(before.title)}</a>' if before else "<span></span>"
    following = f'<a rel="next" href="{page.docs_root}{after.id}.html">{escape(after.title)} →</a>' if after else "<span></span>"
    return previous, following


def page_html(page: Page, site: Site, layout: str) -> str:
    previous, following = pager(page, site)
    crumbs = f"{page.section} › {page.title}" if page.section else "Crate docs"
    values = {
        "title": escape(page.title if page.id != INDEX else "Crate docs"),
        "tab": escape(f"{page.title} · Crate docs" if page.id != INDEX else "Crate docs"),
        "description": escape(re.sub(r"[`*]", "", page.summary)),
        "canonical": f"{HOME}docs/{page.id}.html",
        "root": page.site_root,
        "docs": page.docs_root,
        "window": escape(f"Crate docs: {page.section}" if page.section else "Crate docs"),
        "crumbs": escape(crumbs),
        "version": escape(f"Crate {site.version}") if site.version else "",
        "lead": markdown().renderInline(page.summary),
        "jumps": jumps(page),
        "content": page.content,
        "toc": toc(page, site),
        "previous": previous,
        "next": following,
        "edit": f"{REPO}/edit/main/docs/{page.id}.md",
    }
    filled = layout
    for name, value in values.items():
        filled = filled.replace("{{" + name + "}}", value)
    return filled


def check_anchors(site: Site) -> None:
    for page in site.pages.values():
        for target, anchor in page.links:
            if anchor and target in site.pages and anchor not in site.pages[target].anchors:
                site.problems.append(f"docs/{page.id}.md: the link to {target}#{anchor} finds no heading called that")


def check_commands(site: Site) -> None:
    documented = {page.command for page in site.pages.values() if page.command}
    for name in site.commands:
        if name not in documented:
            site.problems.append(f"crate {name} has no page: add one with 'command: {name}' in its front matter")
    for page in site.pages.values():
        for name in NEEDS_COMMAND if page.command else ():
            if f"<!-- crate:{name} -->" not in page.body:
                site.problems.append(f"docs/{page.id}.md: add <!-- crate:{name} --> so the page shows the command's {name}")


def read_json(path: Path | None, fallback: object) -> object:
    return json.loads(path.read_text()) if path and path.exists() else fallback


def load_site(version: str | None, release_file: Path | None, allow_missing: bool) -> Site:
    nav = json.loads((DOCS / "nav.json").read_text())
    pages, problems = load_pages(nav, allow_missing)
    commands = read_json(DOCS / "_data" / "commands.json", {})
    keys_data = read_json(ROOT / "ui" / "src" / "lib" / "help.json", {"sections": [], "zoom": {"desktop": []}})
    return Site(nav, pages, commands, keys_data, read_json(release_file, []), version, problems)


def render_site(site: Site, complete: bool) -> None:
    for page in site.pages.values():
        page.content = render_body(page, site)
    check_anchors(site)
    if complete:
        check_commands(site)


def write_site(site: Site, out: Path) -> None:
    layout = (DOCS / "_layout.html").read_text()
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SITE, out, symlinks=False)
    if (DOCS / "img").is_dir():
        shutil.copytree(DOCS / "img", out / "docs" / "img")
    for page in site.pages.values():
        target = out / "docs" / f"{page.id}.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page_html(page, site, layout))


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the website, with the docs rendered from docs/")
    parser.add_argument("--out", type=Path, default=ROOT / "_site", help="Folder to build into (default: _site)")
    parser.add_argument("--check", action="store_true", help="Check the docs without writing anything")
    parser.add_argument("--allow-missing", action="store_true", help="Don't fail on pages docs/nav.json lists that aren't written yet")
    parser.add_argument("--version", help="The Crate version the docs describe, shown on every page")
    parser.add_argument("--releases", type=Path, help="GitHub's list of releases as JSON, for the What's new page")
    args = parser.parse_args()
    site = load_site(args.version, args.releases, args.allow_missing)
    render_site(site, complete=not args.allow_missing)
    if site.problems:
        sys.exit("\n".join(["The docs have problems:", *(f"  {problem}" for problem in site.problems)]))
    if args.check:
        print(f"{len(site.pages)} pages, no problems")
        return
    write_site(site, args.out)
    print(f"Built {len(site.pages)} pages into {args.out}")


if __name__ == "__main__":
    main()
