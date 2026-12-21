import subprocess

import pytest
from site_scripts import script

releasable = script("releasable")


@pytest.mark.parametrize(
    "message",
    [
        "feat: show a new version in the app",
        "fix: check a stick has room before a write starts",
        "perf: read grids once",
        "feat(usb): write the stick in batches",
        "refactor!: drop the old writer",
        "Fix: capitalised types still count",
        'Revert "feat: zoom in 25% steps"\n\nThis reverts commit abc123.',
        "revert: feat: zoom in 25% steps",
        "refactor: move settings\n\nBREAKING CHANGE: settings.json moves to ~/.crate/config",
        "chore: tidy\n\nBREAKING-CHANGE: the CLI drops --old",
    ],
)
def test_counts_commits_that_cut_a_release(message):
    assert releasable.releases(message)


@pytest.mark.parametrize(
    "message",
    [
        "docs: say how to switch on signed new versions",
        "ci: attach the new-version files to releases",
        "test: wait for the server's last line",
        "chore(deps): bump vite",
        "build: sign the app archive",
        "refactor: name the temporary files after Crate",
        "Merge pull request #12 from m7kvqbe1/fix/x",
        "docs: say a fix: or feat: commit cuts a release",
        "featured: not a type",
    ],
)
def test_ignores_commits_that_do_not(message):
    assert not releasable.releases(message)


def commit(repo, message):
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "--allow-empty", "-m", message], check=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for key, value in (("user.name", "Test"), ("user.email", "test@example.com"), ("commit.gpgsign", "false"), ("tag.gpgsign", "false")):
        subprocess.run(["git", "-C", str(tmp_path), "config", key, value], check=True)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_releases_when_nothing_was_ever_tagged(repo):
    commit(repo, "docs: start")
    assert releasable.pending()


def test_waits_while_only_docs_came_after_the_last_release(repo):
    commit(repo, "feat: first")
    subprocess.run(["git", "tag", "v1.0.0"], check=True)
    commit(repo, "docs: explain")
    commit(repo, "ci: tweak")
    assert not releasable.pending()


def test_releases_once_a_fix_follows_the_last_release(repo):
    commit(repo, "feat: first")
    subprocess.run(["git", "tag", "v1.0.0"], check=True)
    commit(repo, "docs: explain")
    commit(repo, "fix: mend")
    assert releasable.pending()


def test_ignores_tags_that_are_not_releases(repo):
    commit(repo, "feat: first")
    subprocess.run(["git", "tag", "v1.0.0"], check=True)
    commit(repo, "fix: mend")
    subprocess.run(["git", "tag", "spike"], check=True)
    assert releasable.pending()
