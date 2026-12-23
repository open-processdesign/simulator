"""Tests of ship.py: `pytest .claude/skills/ship-to-site` from the root of the repository."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ship  # noqa: E402

REPO = {"full_name": "open-processdesign/simulator"}
GREEN = [{"name": "test", "status": "completed", "conclusion": "success"}]


def pull(**changes):
    return {
        "state": "open", "title": "T1: something", "draft": False, "mergeable": True,
        "head": {"repo": REPO}, "base": {"repo": REPO, "ref": "main"}, **changes,
    }  # fmt: skip


def test_a_green_and_current_pull_request_is_ready():
    assert ship.verdict(pull(), GREEN, [], []) == (ship.READY, [])


@pytest.mark.parametrize(
    "changes, word",
    [
        ({"draft": True}, "draft"),
        ({"title": "[WIP] T1"}, "WIP"),
        ({"mergeable": False}, "conflicts"),
        ({"state": "closed"}, "not open"),
        ({"head": {"repo": {"full_name": "someone/simulator"}}}, "fork"),
        ({"head": {"repo": None}}, "fork"),
        ({"base": {"repo": REPO, "ref": "other"}}, "targets"),
    ],
)
def test_a_pull_request_that_must_not_merge(changes, word):
    code, reasons = ship.verdict(pull(**changes), GREEN, [], [])
    assert code == ship.FAILED and any(word in reason for reason in reasons)


def test_checks_decide():
    running = {"name": "test", "status": "in_progress", "conclusion": None}
    red = {"name": "test", "status": "completed", "conclusion": "failure"}
    assert ship.verdict(pull(), [], [], [])[0] == ship.WAITING
    assert ship.verdict(pull(), [*GREEN, running], [], [])[0] == ship.WAITING
    assert ship.verdict(pull(), [*GREEN, red, running], [], [])[0] == ship.FAILED
    assert ship.verdict(pull(mergeable=None), GREEN, [], [])[0] == ship.WAITING


def test_code_that_main_changed_needs_a_sync():
    assert ship.verdict(pull(), GREEN, [], ["engine/opd_engine/flash.py"])[0] == ship.FAILED


def test_only_changes_of_main_in_the_same_folders_need_a_sync():
    moved = ["web/src/App.tsx", "engine/README.md", "TASKS.md"]
    assert ship.same_area(["web/src/Other.tsx"], moved) == ["web/src/App.tsx"]
    assert ship.same_area(["engine/opd_engine/flash.py", "TASKS.md"], moved) == []


def test_only_the_last_review_of_a_person_counts():
    asked = {"user": {"login": "a"}, "state": "CHANGES_REQUESTED"}
    approved = {"user": {"login": "a"}, "state": "APPROVED"}
    comment = {"user": {"login": "a"}, "state": "COMMENTED"}
    assert ship.verdict(pull(), GREEN, [asked, comment], [])[0] == ship.FAILED
    assert ship.verdict(pull(), GREEN, [asked, approved], [])[0] == ship.READY


def test_append_keeps_both_entries_and_their_signatures():
    base = "# LOG\n\n**D1** one\n\n— Claude\n"
    ours = base + "\n**D3** mine\n\n— Claude\n"
    theirs = base + "\n\n\n**D2** theirs\n\n— Claude\n"
    assert ship.merge_append(base, ours, theirs) == (
        base + "\n\n\n**D2** theirs\n\n— Claude\n\n**D3** mine\n\n— Claude\n"
    )


def test_append_refuses_edits_of_older_entries():
    base = "a\nb\n"
    assert ship.merge_append(base, "a\nB\nc\n", "a\nb\nd\n") is None
    assert ship.merge_append(base, "a\nb more\n", "a\nb\nd\n") is None
    assert ship.merge_append(base, base, "a\nb\nd\n") == "a\nb\nd\n"


def test_duplicate_decision_numbers():
    text = "**D1 · x**\n\n**D2 · y** follows **D1 · x**\n\n**D2 · z**\n"
    assert ship.duplicate_decisions(text) == ["D2"]


def test_publish_state():
    def item(status, conclusion):
        return {"status": status, "conclusion": conclusion, "html_url": "url"}

    good, cancelled = item("completed", "success"), item("completed", "cancelled")
    failed, building = item("completed", "failure"), item("in_progress", None)
    assert ship.publish_state([(good, False)])[0] == ship.WAITING
    assert ship.publish_state([(building, True), (cancelled, True)])[0] == ship.WAITING
    # A later merge cancels the build of an earlier one and publishes both.
    assert ship.publish_state([(good, True), (cancelled, True)])[0] == ship.READY
    assert ship.publish_state([(failed, True), (cancelled, True)])[0] == ship.FAILED


def test_look_and_site_files():
    assert ship.changes_look(["web/src/App.tsx"])
    assert not ship.changes_look(["web/src/App.test.tsx", "engine/opd_engine/flash.py"])
    assert ship.reaches_site(["engine/opd_engine/flash.py"])
    assert not ship.reaches_site(["TASKS.md", "engine/tests/test_flash.py"])


def test_site_paths_match_the_workflows():
    workflows = HERE.parents[2] / ".github" / "workflows"

    def paths(name):
        lines = re.findall(r"paths: \[(.*)\]", (workflows / name).read_text(encoding="utf-8"))
        return [{path.strip('" ').replace("**", "") for path in line.split(",")} for line in lines]

    assert paths("pages.yml") == [set(ship.SITE_PATHS)]
    # What is published must have been tested in its pull request.
    published = {path for path in ship.SITE_PATHS if not path.startswith(".github")}
    assert all(published <= tested for tested in paths("web.yml"))


def test_sync_joins_the_logs_in_a_real_repository(tmp_path):
    def git(*args, cwd):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=cwd, check=True, capture_output=True,
        )  # fmt: skip

    def append(folder, name, text):
        with (folder / name).open("a", encoding="utf-8") as file:
            file.write(text)

    origin, work = tmp_path / "origin", tmp_path / "work"
    origin.mkdir()
    git("init", "-b", "main", cwd=origin)
    append(origin, "DECISIONS.md", "**D0** a\n\n**D0** b\n\n**D1** one\n\n— Claude\n")
    append(origin, "PROGRESS.md", "one\n")
    git("add", ".", cwd=origin)
    git("commit", "-m", "base", cwd=origin)
    git("clone", str(origin), str(work), cwd=tmp_path)
    git("config", "user.name", "t", cwd=work)
    git("config", "user.email", "t@example.com", cwd=work)
    git("checkout", "-b", "agent/x", cwd=work)
    append(work, "DECISIONS.md", "\n**D3** mine\n\n— Claude\n")
    git("commit", "-am", "mine", cwd=work)
    append(origin, "DECISIONS.md", "\n**D2** theirs\n\n— Claude\n")
    append(origin, "PROGRESS.md", "\ntwo\n")
    git("commit", "-am", "theirs", cwd=origin)

    done = subprocess.run(
        [sys.executable, str(HERE / "ship.py"), "sync"], cwd=work, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert (work / "DECISIONS.md").read_text(encoding="utf-8") == (
        "**D0** a\n\n**D0** b\n\n**D1** one\n\n— Claude\n\n**D2** theirs\n\n— Claude\n\n**D3** mine\n\n— Claude\n"
    )
    assert "two" in (work / "PROGRESS.md").read_text(encoding="utf-8")
    status = subprocess.run(["git", "status", "--porcelain"], cwd=work, capture_output=True, text=True)
    assert status.stdout == ""

    append(work, "DECISIONS.md", "\n**D2** taken\n")
    git("commit", "-am", "taken", cwd=work)
    done = subprocess.run(
        [sys.executable, str(HERE / "ship.py"), "sync"], cwd=work, capture_output=True, text=True
    )
    assert done.returncode == 1 and "uses D2 twice" in done.stdout
