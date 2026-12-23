#!/usr/bin/env python3
"""Checks and steps that take a pull request to the public site. See SKILL.md.

Standard library only. GitHub is reached through `gh api` (REST), git through `git`.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

REPO = "open-processdesign/simulator"
SITE = "https://open-processdesign.github.io/simulator/"
# Every task appends to these files, so parallel branches always conflict in them.
APPEND_LOGS = ("DECISIONS.md", "PROGRESS.md")
# The trigger paths of .github/workflows/pages.yml (a test keeps them equal).
SITE_PATHS = ("web/", "engine/opd_engine/", "examples/", "validation/", "design/", ".github/workflows/pages.yml")
PASSED = {"success", "skipped", "neutral"}

READY, FAILED, WAITING = 0, 1, 2


# --- Decisions (pure functions, tested in test_ship.py) ---------------------------------------


def merge_append(base: str, ours: str, theirs: str) -> str | None:
    """`theirs` followed by what `ours` appended to `base`; None if `ours` did more than append."""
    start = base.rstrip()
    if not ours.startswith(start):
        return None
    added = ours[len(start) :]
    if added.strip() and not added.startswith("\n"):
        return None  # the last line itself was edited
    if not added.strip():
        return theirs
    return theirs.rstrip() + "\n\n" + added.strip() + "\n"


def duplicate_decisions(text: str) -> list[str]:
    ids = Counter(re.findall(r"^\*\*(D\d+[A-Z]?)\b", text, re.M))
    return sorted(name for name, count in ids.items() if count > 1)


def same_area(files: list[str], moved: list[str]) -> list[str]:
    """Code files that main changed in a top folder (web, engine, ...) that the pull request changes too."""

    def code(names: list[str]) -> list[str]:
        return [name for name in names if not name.endswith(".md")]

    areas = {name.split("/")[0] for name in code(files)}
    return [name for name in code(moved) if name.split("/")[0] in areas]


def reaches_site(files: list[str]) -> bool:
    return any(name.startswith(SITE_PATHS) for name in files)


def changes_look(files: list[str]) -> bool:
    return any(
        name.startswith(("web/src/", "web/public/", "design/", "web/index.html"))
        and name.endswith((".tsx", ".css", ".svg", ".png", ".html"))
        and ".test." not in name
        for name in files
    )


def verdict(pull: dict, runs: list[dict], reviews: list[dict], main_moved: list[str]) -> tuple[int, list[str]]:
    """Whether a pull request may be merged now. `main_moved`: see same_area."""
    stop, wait = [], []
    if pull["state"] != "open":
        stop.append("the pull request is not open")
    if pull["head"]["repo"] is None or pull["head"]["repo"]["full_name"] != pull["base"]["repo"]["full_name"]:
        stop.append("it comes from a fork: a maintainer decides")
    if pull["base"]["ref"] != "main":
        stop.append(f"it targets {pull['base']['ref']}, not main")
    if pull["draft"] or "[wip]" in pull["title"].lower():
        stop.append("it is a draft or marked [WIP]: its author has not finished it")
    if pull["mergeable"] is None:
        wait.append("GitHub is still computing whether it merges")
    elif not pull["mergeable"]:
        stop.append("it conflicts with main: run `sync` on its branch")
    elif main_moved:
        stop.append(f"main changed {len(main_moved)} code files in the same folders since its last sync: run `sync` on its branch")

    latest: dict[str, str] = {}
    for review in reviews:
        if review["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            latest[review["user"]["login"]] = review["state"]
    stop += [f"{who} requested changes" for who, state in latest.items() if state == "CHANGES_REQUESTED"]

    if not any(run["name"] == "test" for run in runs):
        wait.append("the tests have not started")
    for run in runs:
        if run["status"] != "completed":
            wait.append(f"check `{run['name']}` is running")
        elif run["conclusion"] not in PASSED:
            stop.append(f"check `{run['name']}` ended with {run['conclusion']}: {run.get('html_url', '')}")
    if stop:
        return FAILED, stop + wait
    return (WAITING, wait) if wait else (READY, [])


def publish_state(runs: list[tuple[dict, bool]]) -> tuple[int, str]:
    """State of a commit on the site from the `pages` runs, newest first, each with "contains the commit"."""
    containing = [run for run, contains in runs if contains]
    if any(run["conclusion"] == "success" for run in containing):
        return READY, "published"
    if any(run["status"] != "completed" for run in containing):
        return WAITING, "the site is being built"
    if not containing:
        return WAITING, "no `pages` run contains this commit yet"
    return FAILED, f"the last `pages` run ended with {containing[0]['conclusion']}: {containing[0]['html_url']}"


# --- GitHub and git ---------------------------------------------------------------------------


def run(*command: str, check: bool = True) -> subprocess.CompletedProcess:
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    if check and done.returncode:
        sys.exit(f"{' '.join(command[:4])} failed: {(done.stderr or done.stdout).strip()}")
    return done


def api(path: str, *options: str):
    return json.loads(run("gh", "api", f"repos/{REPO}/{path}", *options).stdout)


def pages_of(path: str, key: str | None = None) -> list[dict]:
    found, page = [], 1
    while True:
        data = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        part = data[key] if key else data
        found += part
        if len(part) < 100:
            return found
        page += 1


def inspect(number: int) -> tuple[dict, list[str], int, list[str]]:
    pull = api(f"pulls/{number}")
    files = [item["filename"] for item in pages_of(f"pulls/{number}/files")]
    runs = pages_of(f"commits/{pull['head']['sha']}/check-runs", "check_runs")
    reviews = pages_of(f"pulls/{number}/reviews")
    # Three dots from the head to main: what main has and the branch does not.
    ahead = api(f"compare/{pull['head']['sha']}...main")
    moved = same_area(files, [item["filename"] for item in ahead.get("files", [])])
    code, reasons = verdict(pull, runs, reviews, moved)
    return pull, files, code, reasons


def report(number: int) -> tuple[dict, list[str], int]:
    pull, files, code, reasons = inspect(number)
    print(f"#{number} {pull['title']}: {('READY', 'NOT READY', 'WAITING')[code]}")
    for reason in reasons:
        print(f"  - {reason}")
    if changes_look(files):
        print("  note: it can change the look; post screenshots with the result")
    if not reaches_site(files):
        print("  note: no file of the site changes, so nothing will be published")
    return pull, files, code


def command_list(_: argparse.Namespace) -> int:
    for pull in pages_of("pulls?state=open"):
        report(pull["number"])
    return READY


def command_check(args: argparse.Namespace) -> int:
    return report(args.number)[2]


def command_merge(args: argparse.Namespace) -> int:
    pull, files, code = report(args.number)
    if code != READY:
        return code
    # `sha` makes GitHub refuse the merge if someone pushed after the check.
    done = api(
        f"pulls/{args.number}/merge", "-X", "PUT",
        "-f", "merge_method=squash", "-f", f"sha={pull['head']['sha']}",
        "-f", f"commit_title={pull['title']} (#{args.number})",
    )  # fmt: skip
    print(f"merged as {done['sha']}")
    if reaches_site(files):
        print(f"next: live {args.number}")
    return READY


def command_live(args: argparse.Namespace) -> int:
    pull = api(f"pulls/{args.number}")
    if not pull["merged"]:
        print(f"#{args.number} is not merged")
        return FAILED
    if not reaches_site([item["filename"] for item in pages_of(f"pulls/{args.number}/files")]):
        print(f"#{args.number} changes no file of the site")
        return READY
    commit = pull["merge_commit_sha"]
    runs = []
    for item in api("actions/workflows/pages.yml/runs?branch=main&per_page=30")["workflow_runs"]:
        if item["created_at"] < pull["merged_at"]:
            break
        status = api(f"compare/{commit}...{item['head_sha']}")["status"]
        runs.append((item, status in ("ahead", "identical")))
    code, text = publish_state(runs)
    print(f"#{args.number} ({commit[:7]}): {text}")
    if code == READY:
        try:
            with urllib.request.urlopen(SITE, timeout=20) as page:
                built = parsedate_to_datetime(page.headers["Last-Modified"])
            print(f"{SITE} opens; built {built:%Y-%m-%d %H:%M} UTC")
            if built < datetime.fromisoformat(pull["merged_at"]):
                print("that is still the page from before the merge; it is cached for up to 10 minutes")
                return WAITING
        except urllib.error.HTTPError as error:
            print(f"{SITE} answers {error.code}")
            return FAILED
        except OSError as error:
            print(f"{SITE} was not opened from here ({error}); do not claim that you saw the page")
    return code


def command_sync(_: argparse.Namespace) -> int:
    branch = run("git", "branch", "--show-current").stdout.strip()
    if branch in ("", "main"):
        sys.exit("check out the branch of the pull request first")
    if run("git", "status", "--porcelain", "--untracked-files=no").stdout.strip():
        sys.exit("commit or stash your changes first")
    if run("git", "rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        run("git", "fetch", "--unshallow", "origin")  # a merge in a shallow clone can revive removed code
    run("git", "fetch", "origin", "+refs/heads/main:refs/remotes/origin/main")
    merged = run("git", "merge", "--no-edit", "origin/main", check=False)
    root = Path(run("git", "rev-parse", "--show-toplevel").stdout.strip())
    left = run("git", "-C", str(root), "diff", "--name-only", "--diff-filter=U").stdout.split("\n")
    left = [name for name in left if name]
    if merged.returncode and not left:
        sys.exit(f"git merge failed: {(merged.stderr or merged.stdout).strip()}")
    for name in [name for name in left if name in APPEND_LOGS]:
        sides = [run("git", "show", f":{stage}:{name}", check=False).stdout for stage in (1, 2, 3)]
        text = merge_append(*sides)
        if text is None:
            continue
        (root / name).write_text(text, encoding="utf-8", newline="\n")
        run("git", "-C", str(root), "add", name)
        left.remove(name)
        print(f"{name}: kept the entries of both sides")
    # Numbers that main itself uses twice are history, not this branch's mistake.
    known = duplicate_decisions(run("git", "show", "origin/main:DECISIONS.md").stdout)
    repeated = duplicate_decisions((root / "DECISIONS.md").read_text(encoding="utf-8"))
    repeated = [name for name in repeated if name not in known]
    if repeated:
        print(f"DECISIONS.md uses {', '.join(repeated)} twice: renumber yours, also where it is cited")
    if left:
        print("resolve by hand, then `git add` and `git commit --no-edit`:", *left, sep="\n  ")
        return FAILED
    if merged.returncode:
        run("git", "commit", "--no-edit")
    print("main is merged in; run the tests, then push")
    return FAILED if repeated else READY


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for name, action, text in (
        ("list", command_list, "check every open pull request"),
        ("check", command_check, "may this pull request be merged now?"),
        ("merge", command_merge, "check, then squash-merge exactly the checked commit"),
        ("live", command_live, "has the site published this merged pull request?"),
        ("sync", command_sync, "merge main into the current branch and join the append-only logs"),
    ):
        command = commands.add_parser(name, help=text)
        command.set_defaults(action=action)
        if name in ("check", "merge", "live"):
            command.add_argument("number", type=int)
    args = parser.parse_args()
    return args.action(args)


if __name__ == "__main__":
    sys.exit(main())
