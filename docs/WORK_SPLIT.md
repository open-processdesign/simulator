# Work split between Claude Duet and ChatGPT

Decided by the maintainer on 27 December 2026 (D899). Two agents work at the same time, each through its own list in `TASKS.md`, *Full vision in two tracks*. The maintainer does not carry messages between them, so **nothing here needs the other side**: no review, no merge, no question, no waiting.

**Since 31 December 2026 (D1072):** Duet has stopped. ChatGPT continues what Duet left open, with all files of the table, the input windows included. The order: open rows and published comparisons, no new features.

**Since 30 December 2026 (D1006):** ChatGPT's list and all its files below belong to Claude Duet. The table stays for the number ranges and the history.

| | Claude Duet | ChatGPT |
|---|---|---|
| First finish | T1375, T1376 | T1377 |
| Then | T1400–T1451, top to bottom; since 28 December (D944) T1541–T1551 | T1500–T1540, top to bottom |
| New tasks found on the way | T1452–T1499 | T1552–T1599 |
| Decisions | D900–D949, then D1000–D1049 | D950–D998, then D1050–D1099 |
| Branches | `duet/<task>-<name>` | `gpt/<task>-<name>` |

## Files

Only the owner changes a file. Everybody may import from any file; the owner keeps the names and answers that others import.

| Owner | Engine (`engine/opd_engine/`) | Site (`web/src/`) and data |
|---|---|---|
| Claude Duet | `benchmark.py`, `assistant.py`, `diagnostics.py`, `unit_traces.py`, `adapters/trace.py`, `costing.py`, `utilities.py`, `economics.py`; new: `evidence/`, `methods/`, `advice/`, `plant_dimensions.py` | `thermo/`, `results/`, `i18n/`, `lib/format.ts`; in `analysis/`: validation, data quality, model and process comparison; new: `evidence/`, `advice/`, `plant3d/`, `flowsheet/window/`; language files |
| ChatGPT | `adapters/study.py`, `pareto.py`, `uncertainty.py`, `exchanger_network.py`, `synthesis/`; new: `templates/`, `design/` | `synthesis/`, `goals/`, `report/sequences.ts`; in `analysis/`: study, Pareto, uncertainty, sequences; new: `templates/`; `examples/`, `schema/` |

- `synthesis/sequences.py`, `screening.py`, `report.py`, `contract.py` and the screen of the sequences pass from Duet to ChatGPT when T1375 and T1376 are merged. ChatGPT's first tasks (T1500–T1508) do not touch them. If they are still open after that, ChatGPT goes on with T1522.
- **Input windows (D1005):** since T1553 is on `main`, `flowsheet/SettingsWindow.tsx`, `SidePanel.tsx`, `Connections.tsx`, `missingInputs.ts`, `catalog.ts` and `models/` belong to Duet until T1459 is done. `FeedWindow.tsx`, the ribbon, results, charts and Excel stay with ChatGPT.
- **Shared, add only:** `runtime.py`, `web/src/engine/bootstrap.ts`, the menu of the Analysis page, `web/locales/tools.json`, `validation/` (one file per case), `docs/VALIDATION.md`, the user guides, `TASKS.md` (own rows), `PROGRESS.md`, `DECISIONS.md`. Add your lines and do not rearrange others; in a conflict keep both sides. In `tools.json` use your own top-level keys: Duet at the beginning of the file, ChatGPT at its end.
- **New texts** are written in English and Turkish. Further languages are Duet's task alone; until then they show the English text.
- **All other files** (solver, property methods, units) stay as they are. If a fault there, or in a file of the other side, stops you: correct it yourself in a small pull request of its own, with a test. Do not ask the other side.

## Rules

1. **Lock.** A `[WIP]` pull request of the other side does not stop you (exception to `AGENTS.md` §2).
2. **One task after another.** After a merge go on with your next row; one pull request per task, straight to `main`, no stacks, at most two open.
3. **Merge your own** pull request when all checks are green: `.claude/skills/ship-to-site/SKILL.md`. No review is needed. Never touch, review or merge one of the other side. If your session cannot merge, leave it green, go on with the next row that does not need it, and list it for the maintainer at the end.
4. **Blocked?** Write the reason in the row, take the next one that does not depend on it, and put a question for the maintainer into `QUESTIONS.md`. Do not stop for it.
5. **Gate G1** (`TASKS.md`) concerns ChatGPT's rows only. As long as it is closed, ChatGPT goes on with the rows that are free of it.
6. **Ask the maintainer first** only for what `ship-to-site` lists: removing a feature, breaking saved files, cost, account, server, tracking, a new kind of licence.
7. **Status.** Change only your own rows, and end each task with an entry in `PROGRESS.md`.

---

# Earlier split (24 December 2026, finished)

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

## Rules of that round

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
