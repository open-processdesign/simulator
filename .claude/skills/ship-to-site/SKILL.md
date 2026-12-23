---
name: ship-to-site
description: Use when work on a branch is finished and should go live, when a pull request is green, conflicts with main or waits to be merged, or when asked to put something on the site ("siteye al", "yayına al", "birleştir", ship, deploy, publish) - takes the pull request from sync to merge and confirms the site was published
---

# Ship to the site

Every merge to `main` that touches the site is built and published by `.github/workflows/pages.yml`. This skill covers the steps around it. The maintainer has approved them in advance (D220): finished work goes live without asking him again, visual changes included.

`S=.claude/skills/ship-to-site/ship.py`, run from the root of the repository. It needs `git` and an authorised `gh`. Exit codes: 0 ready or done, 1 something to fix, 2 wait.

## Steps

1. **Finish.** Tests pass, `TASKS.md`, `PROGRESS.md` and `DECISIONS.md` are up to date (AGENTS.md §6). For a visual change, take screenshots in the running app, in English and Turkish if texts changed.
2. **Sync.** On the branch: `python3 $S sync`. It merges `main` and keeps both sides' entries in `DECISIONS.md` and `PROGRESS.md`. Resolve the files it lists by hand, and renumber your decision if it says the number is taken. Run the tests that the merge touches, then push.
3. **Open.** Take `[WIP]` off the title and mark the pull request ready for review.
4. **Wait for the checks** without a polling loop: use the pull request events of your session, or end the turn with a reminder. If a check fails, read its log and fix the cause (`systematic-debugging`).
5. **Merge.** `python3 $S merge <number>`. It checks again and merges only the commit it checked. If `main` moved in the meantime, go back to step 2.
6. **Confirm.** `python3 $S live <number>`, about two minutes later. A later merge may cancel your build and publish both; the script accounts for that. If it says the build failed, the site still shows the previous version: fix it in a new pull request, before any other work.
7. **Report.** Say what is live, link the pull request and the site, and attach the screenshots of a visual change so that the maintainer can ask for corrections. Say that you saw the live page only if you opened it.

`python3 $S list` checks all open pull requests, and `check <number>` one of them.

## Whose pull requests

Ship your own, and those handed to you. Leave another session's pull request to that session, even if it is ready: a push or merge from outside breaks its work.

## Ask the maintainer first

- The change deletes a feature or makes saved flowsheets unreadable.
- It adds a cost, an account, a server, tracking or a licence other than those in use.
- It changes the permissions, protection or secrets of the repository.
- He asked to see this change before it goes live, or the pull request comes from a fork.

## Undo

If he does not want a change that is live, revert its merge commit on a new branch (`git revert <sha>`) and ship that branch with the same steps.

## Never

- Merge with a failing, missing or skipped test, or around the script because it says no.
- Push to `main`, force-push a shared branch, or weaken a check to get a merge through.

## Without `gh`

A session that can only push does steps 1 and 2, pushes, and hands the branch name, title and description to a session that has `gh`.
