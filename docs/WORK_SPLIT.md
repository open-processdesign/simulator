# Work split between the two Claude sessions

Decided by the maintainer on 24 December 2026 (D400). Two sessions work at the same time: **Project Claude** (the thread of the claude.ai project) and **Claude Duet**. No ChatGPT/GPT agent takes part in this round; open tasks marked "ChatGPT" follow the table below.

A task belongs to the session whose range holds its number. Neither takes a task from the other's range.

| Subject | Tasks | Owner |
|---|---|---|
| Thermodynamic models | T326–T345 | Project Claude |
| Electrolytes and special systems | T346–T359 | Project Claude |
| Physical properties and data | T360–T378 | Project Claude |
| Distillation and mass transfer | T379–T395 | Project Claude |
| Batch processes | T396–T406 | Duet |
| Reactors | T407–T417 | Duet |
| Heat transfer and equipment | T418–T432 | Duet |
| Solids and mechanical separation | T433–T449 | Duet |
| Membranes and adsorption | T450–T455 | Duet |
| Hydraulics and pressure networks | T456–T470 | Duet |
| Dynamics and control | T471–T490 | Duet |
| Process safety | T491–T501 | Duet |
| Economics | T502–T509 | Duet |
| Solver and numerical methods | T510–T520 | Project Claude |
| Independent validation | T521–T528, T535, T537 | Project Claude |
| Independent validation | T529–T534, T536 | Duet |
| Validation infrastructure | T539–T546 | Project Claude |
| Test suites of single calculations | T547–T1015 | the owner of the calculation's subject |
| General tasks | T1016–T1199 | Project Claude |
| Tasks still open in the older lists | up to T324 | Project Claude |
| New tasks found by Duet | T1200 and up | Duet |

## Rules

1. **Lock.** The lock of `AGENTS.md` §2 holds only inside one range: a `[WIP]` pull request of the other session does not stop you.
2. **One task after another.** §3 and §6 ask for one task per session. In this round a session goes on with its next task when one is merged. Still one pull request per task.
3. **Branches.** Duet: `duet/<task>-<name>`. Project Claude: `agent/<task>-<name>`. Write only to your own.
4. **Decision numbers.** Duet D500–D699, Project Claude D400–D499.
5. **Shared files.** New code goes into its own file. In `runtime.py`, the solver, the schema, the locales and the menu lists, add your lines and do not rearrange others. A change to a shared structure is a small pull request of its own.
6. **Screens.** Each session makes the screens of its subjects. Layout, menus and theme belong to Project Claude.
7. **`TASKS.md`.** Change only your own rows.
8. **No stacks.** Every pull request goes straight to `main`, is small, and is merged when green. At most two open at a time.
9. **Shipping.** Follow `.claude/skills/ship-to-site/SKILL.md`. Merging and publishing are approved in advance; what that file lists under "Ask the maintainer first" is not.
10. **Blocked by the other side.** Mark the task `blocked`, say by what, and take the next one.
