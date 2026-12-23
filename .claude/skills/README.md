# Agent skills

Claude Code loads these skills automatically when they fit the task.

| Skill | When it triggers |
|---|---|
| `systematic-debugging` | A bug, test failure or unexpected result (e.g. a flash or recycle that does not converge): find the root cause before changing code. |
| `test-driven-development` | Before writing implementation code: write the failing test first (AGENTS.md §5, "every code change ships with tests"). |
| `verification-before-completion` | Before saying work is done or opening a PR: run the tests and read the output. |
| `ship-to-site` | Finished work should go live: sync with main, merge on green checks, confirm that the site was published. Written for this repo (D220). |

Source of the first three: [obra/superpowers](https://github.com/obra/superpowers) v7.0.2 (commit `22f0b46`), MIT licence, copyright Jesse Vincent — see `LICENSE-superpowers`. Copied unchanged except that cross-references to other Superpowers skills were renamed.

Only these three were taken from Superpowers (D038). The rest of Superpowers (brainstorming, plans, subagent-driven development, parallel agents, git worktrees, its session-start hook) is not installed because it conflicts with AGENTS.md: one small task per session, no parallel agents (§7), and the repo files as the plan.

To update: copy the three folders from a newer Superpowers release and re-apply the renames.
