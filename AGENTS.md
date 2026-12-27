# AGENTS.md — rules for every AI agent

Applies to Claude, ChatGPT and any other agent working on this repo. Humans decide; agents propose.

## 1. Start of every session
1. Read, in order: `AGENTS.md`, `ROADMAP.md`, `TASKS.md`, the last 3 entries of `PROGRESS.md`, `DECISIONS.md`, `QUESTIONS.md`.
2. Check for answered questions in `QUESTIONS.md` and apply them.
3. Apply the **lock rule** (below) before touching anything.

## 2. Lock rule (mandatory)
- Before starting work, open a **draft pull request** whose title starts with `[WIP]`.
- If any open PR titled `[WIP] …` was created or updated **less than 6 hours ago** by another agent/session, **do not start**. Log one line in your final message and stop.
- A `[WIP]` PR older than 6 hours is stale: you may continue it or close it with a comment explaining why.
- When done, remove `[WIP]` from the title and mark the PR "Ready for review".

## 3. One task per session
- Take the **first `todo` task** in `TASKS.md` that is not blocked (respect the current phase order). Rows in its last section, *Archive*, are set aside: start them only when the maintainer asks.
- If a task is too big for one session, split it in `TASKS.md`, do the first part only.
- ChatGPT takes tasks tagged `[handoff-ok]` or explicitly assigned by the maintainer, and cross-reviews Claude's PRs.
- Claude leads architecture and engine-core work (including T90, T91, thermodynamics, and solvers) and cross-reviews ChatGPT's PRs.
- Record the assigned agent in `TASKS.md` (for example, `wip (ChatGPT)`). Each agent commits only to its own branch. Follow the six-hour lock in §2.
- Use GitHub as the shared handoff record. End each `PROGRESS.md` entry with `Next / blockers`, including the next action and any dependencies needed to resume.

**Exception since 24 December 2026:** the maintainer asked two Claude sessions to work at the same time and without a pause between tasks. Ranges, branch names and number blocks are in `docs/WORK_SPLIT.md`; there the lock holds only inside a session's own range, and a session continues with its next task after a merge. All other rules stay.

**Exception since 27 December 2026 (D899):** Claude Duet and ChatGPT work through two independent lists, *Full vision in two tracks* in `TASKS.md`. `docs/WORK_SPLIT.md` holds files, numbers and rules, and wins over §2, §3 and §6 for these tasks: no cross-review, each side merges its own pull requests, and a session goes on with its next task. It replaces the exception of 24 December.

## 4. Branches and PRs
- Never push to `main`. Branch name: `agent/<task-id>-<short-name>` (e.g. `agent/T05-flash-api`).
- One PR per task. PR description: what changed, how it was tested, open risks.
- `main` is protected: nothing merges without passing tests. The maintainer has approved merging finished work in advance, visual changes included (D220); follow `.claude/skills/ship-to-site/SKILL.md`, which also lists what still needs his approval.

## 5. Quality bar
- Every code change ships with tests; run them before opening the PR.
- For anything the engine calculates, follow `.claude/skills/add-calculation/SKILL.md` and `validate-calculation/SKILL.md`; for changes to how flowsheets solve, `stress-flowsheet/SKILL.md`. Agents that do not load skills by themselves read these files.
- **Numbers come from the engine, never from a language model.** No hard-coded "plausible" results.
- Internal units: SI (K, Pa, mol/s, J/mol). Convert only at the UI edge.
- Never put engine-specific objects in the OPD format, the API or the UI. Only the adapter talks to an engine.
- Do not copy DWSIM source code into this repo. Own modules are written from textbooks/papers or MIT-licensed libraries (e.g. `thermo`, `chemicals`); cite the source in a docstring.
- Follow `docs/DESIGN_SYSTEM.md` for any UI work. All user-visible strings go through `web/locales/` (English + Turkish).
- Code, comments, docs and commit messages in **English**.

## 6. End of every session
1. Update `TASKS.md` (status), append an entry to `PROGRESS.md` (template inside).
2. Record any non-trivial choice in `DECISIONS.md`.
3. If blocked on a human decision, add it to `QUESTIONS.md` and pick a sensible default when possible (say which).
4. Keep the session small: stop after one task. Do not start a second one.

## 7. Never
- Share or request passwords, tokens or account access.
- Disable tests, branch protection or CI to make something pass.
- Delete files you did not create in this task without a note in the PR.
- Spin up parallel agents.
