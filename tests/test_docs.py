import pytest
from site_scripts import script

KEYS = {
    "sections": [{"title": "Moving around", "keys": [{"keys": "↑ ↓", "does": "Move the highlight"}]}],
    "zoom": {"desktop": [{"keys": "⌘0", "does": "Back to 100%"}], "browser": []},
}
MIX = {
    "help": "Make a DJ mix",
    "usage": ["[--family FAMILY]", "[--minutes MINUTES]", "[--arc ARC]", "[--start QUERY ... | --run NAME]", "[--seed SEED]", "[--name NAME]"],
    "options": [
        {"name": "--arc ARC", "default": "journey", "choices": ["journey", "rise"], "help": "Energy shape across the mix"},
        {"name": "--plan-only", "default": None, "choices": [], "help": "Plan without rendering"},
    ],
}
RELEASE = {
    "tag_name": "v1.11.0",
    "published_at": "2026-12-19T09:30:00Z",
    "body": "# [1.11.0](https://example.test/compare) (2026-12-19)\n\n### Features\n\n* write sticks with baken ([#69](https://example.test/69)) ([3f664b6](https://example.test/c))\n",
}


builder = script("site-docs")


def page(body: str, page_id: str = "guide/one", command: str | None = None):
    return builder.Page(page_id, "Guide", "One", "A page.", body, command)


def site(pages: list, commands: dict | None = None, releases: list | None = None):
    nav = [{"title": "Guide", "pages": [found.id for found in pages]}]
    return builder.Site(nav, {found.id: found for found in pages}, commands or {}, KEYS, releases or [], None)


def rendered(body: str, command: str | None = None, commands: dict | None = None, releases: list | None = None) -> tuple[str, list[str]]:
    one = page(body, command=command)
    made = site([one, page("## Second part\n", "guide/two")], commands, releases)
    builder.render_site(made, complete=False)
    return one.content, made.problems


def test_the_docs_build_without_problems():
    made = builder.load_site(None, None, allow_missing=False)
    builder.render_site(made, complete=True)

    assert made.problems == []


def test_every_page_fills_the_whole_layout():
    made = builder.load_site(None, None, allow_missing=False)
    builder.render_site(made, complete=True)
    layout = (builder.DOCS / "_layout.html").read_text()

    unfilled = [found.id for found in made.pages.values() if "{{" in builder.page_html(found, made, layout).replace(found.content, "")]

    assert unfilled == []


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("Press <kbd>F5</kbd>.", "<kbd>F5</kbd>"),
        ("## Make one", '<h2 id="make-one">Make one</h2>'),
        ("> [!NOTE]\n> One at a time.", '<div class="note" data-title="Note">\n<p>One at a time.</p>'),
        ("> [!WARNING]\n> It's gone.", 'data-title="Careful"'),
        ("> Just a quote.", "<blockquote>"),
        ("```console\n$ crate status\n  tracks: 3\n```", 'data-copy="crate status"'),
        ("```console\n$ crate status\n```", '<span class="p">$</span> <span class="cmd">crate status</span>'),
        ("```text\na <b>\n```", '<div class="term"><pre>a &lt;b&gt;</pre></div>'),
        ("| A |\n| --- |\n| b |", '<div class="scroll"><table>'),
        ("[Two](two.md#second-part)", 'href="two.html#second-part"'),
        ("[Out](https://example.test/a.md)", 'href="https://example.test/a.md"'),
        ("## See also\n\n- [Two](two.md)", '<ul class="jumps">'),
        ("<!-- shot: a | b -->", "<!-- shot: a | b -->"),
    ],
)
def test_markdown_renders_as_the_docs_show_it(body: str, expected: str):
    content, problems = rendered(body)

    assert expected in content
    assert problems == []


@pytest.mark.parametrize(
    ("body", "problem"),
    [
        ("[Gone](gone.md)", "goes to a page that isn't in docs/nav.json"),
        ("[Two](two.md#nowhere)", "finds no heading called that"),
        ("[Here](#nowhere)", "finds no heading called that"),
        ("[Licence](../../LICENSE)", "isn't a docs page"),
        ("# One", "repeats the title"),
        ("## Same\n\n## Same", "two headings are called 'Same'"),
        ("![Missing](../img/missing.png)", "the picture ../img/missing.png isn't there"),
        ("<!-- crate:nothing -->", "nothing fills in <!-- crate:nothing -->"),
        ("<!-- crate:usage -->", "isn't a crate command"),
    ],
)
def test_a_broken_page_is_reported(body: str, problem: str):
    _, problems = rendered(body)

    assert len(problems) == 1
    assert problem in problems[0]


def test_usage_wraps_under_the_command():
    content, _ = rendered("<!-- crate:usage -->", command="mix", commands={"mix": MIX})

    lines = content.split("<pre>")[1].split("</pre>")[0].split("\n")

    assert lines[0].startswith('<span class="hi">crate mix</span> [--family FAMILY]')
    assert lines[1].startswith("          [")
    assert all(len(line) <= builder.USAGE_WIDTH + len('<span class="hi"></span>') for line in lines)


def test_options_show_defaults_and_choices():
    content, _ = rendered("<!-- crate:options -->", command="mix", commands={"mix": MIX})

    assert '<td class="opt">--arc ARC</td><td>journey</td>' in content
    assert "Energy shape across the mix. One of <code>journey</code>, <code>rise</code>." in content
    assert '<td class="opt">--plan-only</td><td></td><td>Plan without rendering.</td>' in content


def test_a_command_without_options_says_so():
    content, _ = rendered("<!-- crate:options -->", command="scan", commands={"scan": {"help": "", "usage": [], "options": []}})

    assert "This command takes no options." in content


def test_keys_come_from_the_help_dialogs_list():
    one = page("<!-- crate:keys -->")
    made = site([one])
    builder.render_site(made, complete=False)

    assert '<h2 id="moving-around">Moving around</h2>' in one.content
    assert '<td class="kbds"><kbd>↑</kbd> <kbd>↓</kbd></td><td>Move the highlight</td>' in one.content
    assert '<h2 id="zoom">Zoom</h2>' in one.content
    assert ("zoom", "Zoom") in one.headings


def test_releases_lose_their_commit_links():
    content, _ = rendered("<!-- crate:releases -->", releases=[RELEASE, {**RELEASE, "tag_name": "v1.12.0-beta.1", "prerelease": True}])

    assert '<h2 id="1-11-0">1.11.0 <span class="when">19 December 2026</span></h2>' in content
    assert "<h3>New</h3>" in content
    assert "<li>Write sticks with baken</li>" in content
    assert "beta" not in content
    assert "example.test" not in content


def test_release_notes_show_markup_in_a_commit_subject_as_text():
    notes = {**RELEASE, "body": "### Bug Fixes\n\n* show the track <title> in the tab <!-- and this -->\n"}

    content, _ = rendered("<!-- crate:releases -->", releases=[notes])

    assert "<li>Show the track &lt;title&gt; in the tab &lt;!-- and this --&gt;</li>" in content


def test_without_a_release_list_the_page_points_at_github():
    content, _ = rendered("<!-- crate:releases -->")

    assert f'<a href="{builder.REPO}/releases">GitHub</a>' in content


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("No front matter", "starts without a front matter block"),
        ("---\ntitle: One\n---\nBody", "front matter needs summary"),
        ("---\nsummary: One\n---\nBody", "front matter needs title"),
    ],
)
def test_front_matter_must_name_the_page(text: str, problem: str):
    with pytest.raises(builder.Problem, match=problem):
        builder.front_matter(text, "docs/one.md")


def test_front_matter_gives_the_fields_and_the_body():
    fields, body = builder.front_matter('---\ntitle: "crate mix"\nsummary: Make a mix: now.\ncommand: mix\n---\n\nBody\n', "docs/one.md")

    assert fields == {"title": "crate mix", "summary": "Make a mix: now.", "command": "mix"}
    assert body == "\nBody\n"


def test_every_command_needs_a_page_with_its_usage_and_options():
    made = site([page("<!-- crate:usage -->", command="mix")], commands={"mix": MIX, "scan": MIX})
    builder.render_site(made, complete=True)

    assert made.problems == [
        "crate scan has no page: add one with 'command: scan' in its front matter",
        "docs/guide/one.md: add <!-- crate:options --> so the page shows the command's options",
    ]


def test_pages_link_to_their_neighbours_and_mark_themselves_in_the_contents():
    pages = [page("", "guide/one"), page("", "guide/two"), page("", "guide/three")]
    made = site(pages)

    previous, following = builder.pager(pages[1], made)
    contents = builder.toc(pages[1], made)

    assert previous == '<a rel="prev" href="../guide/one.html">← One</a>'
    assert following == '<a rel="next" href="../guide/three.html">One →</a>'
    assert '<details open><summary>Guide</summary>' in contents
    assert '<a href="../guide/two.html" class="on" aria-current="page">' in contents


def test_a_long_page_lists_its_sections():
    found = page("## First\n\n## Second\n\n## Third\n\n## See also\n")
    builder.render_site(site([found]), complete=False)

    assert builder.jumps(found).count('class="jump"') == 3
