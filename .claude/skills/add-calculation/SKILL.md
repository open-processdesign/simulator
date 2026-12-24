---
name: add-calculation
description: Use when adding or extending anything the engine calculates or looks up - an equation, correlation, property method, unit operation, sizing or cost tool, or a table of data - including every row of the CHEMCAD parity backlog and requests such as "hesap ekle", "CHEMCAD'de olan ... bizde yok", "model ekle". Covers what already exists, which sources may be used, the shape of the answer, the wiring and when it counts as finished
---

# Add a calculation

A simulator is trusted for its numbers. A user cannot see that a coefficient was mistyped or that an equation was used outside its range, so the work around the equation matters more than the equation: a source that can be checked, limits that are enforced, an answer that fails with a reason, and a test against something other than itself. A thin version of ten calculations is worth less than one that a student can rely on.

Order: this skill to build it, `test-driven-development` while you write, `validate-calculation` for the reference values, `stress-flowsheet` if it runs on the flowsheet, `ship-to-site` at the end.

## 1. Find out what is missing

Search before you write: `engine/opd_engine/`, `runtime.py`, `web/src/analysis/`, `docs/USER_GUIDE.md`, the open pull requests, and the libraries we already ship (`thermo`, `chemicals`, `fluids`, `ht`, all MIT). Many backlog rows turn out to exist as a tool on the Analysis page that is only not connected to the flowsheet. Then the task is the connection, and a second implementation would give two answers to one question.

Write the missing part in one sentence in `TASKS.md`. If it needs more than one session, split it there first.

## 2. Settle the source before the code

| Source | Use |
|---|---|
| Original paper, standard, handbook, open textbook | Write the equation from it yourself. Cite author, year and equation or table number. |
| `thermo`, `chemicals`, `fluids`, `ht`, feos, Clapeyron.jl (MIT), public domain data, CC BY | Use with attribution. |
| Code under GPL, LGPL or a data licence with conditions | Ask in `QUESTIONS.md` before copying anything, however short. |
| DIPPR, CEPCI, vendor software and its manuals, the pyEQL database, DWSIM source | Not at all. |
| Scribd, StudoCu, Course Hero and similar uploads | Not as a source: they are copies without permission and their tables cannot be checked. Find the publication they come from. |

Read the number in the source itself. A coefficient from memory or from a search summary is a guess, also when it looks right. If two sources disagree, or you cannot open the source, do not ship that value: leave the row open and say why in `PROGRESS.md`. (The Lockett–Banik weeping limit was taken out again for this reason.)

Known traps: enthalpies from TRC tables refer to 0 K; pairs without UNIFAC group data are silently zero in `thermo`; its ChemSep and Henry tables contain errors; papers from before about 1980 mix atm, kcal and lb-mol, and a constant with units hides them.

## 3. Write the module

`engine/opd_engine/cooling_tower.py` is a good model to follow.

- **Docstring:** what it calculates, the request with units, each equation with its source, the assumptions, and the range where it holds.
- **SI inside**, including the names: no `temperature_K`. A quantity in the answer is `{"value", "unit"}`.
- **One shape of answer:** `{"ok", "issues", ...}`. Bad input gives `ok: false` and an `Issue` with a code, never an exception and never a plausible number. The browser shows an exception as a crash.
- **Every code** has a text in `web/locales/en.json` and `tr.json` under `issues`.
- **Limits:** outside the range of a correlation, warn if the result still means something and refuse if it does not. Interpolate between data only where the source allows it; do not extrapolate a table.
- **Estimated is not measured:** if a parameter is estimated or missing, the answer says so. `k_ij = 0` without a warning is a wrong result that looks like a right one.
- **Do not hide a failure:** if a root is not bracketed or an iteration stops early, return an error. Do not return the last iterate.

## 4. Connect it

| Kind | Places |
|---|---|
| Tool on the Analysis page | function pair `name` / `name_json` in `runtime.py`; then `web/src/engine/bootstrap.ts` and `web/src/analysis/`, or, if the screen is another task, an example in `docs/engine-requests.md` |
| Unit on the flowsheet | `models.py`, `schema/flowsheet.schema.json`, and in `adapters/reference.py` the type, its checks and its solver; `adapters/balance.py` if it reports a new duty or power; `utilities.py` if it needs heating or cooling; `web/src/flowsheet/` (catalogue, icon, hints) |
| Property method | `models.py`, schema, `adapters/reference.py` (`THERMO_PACKAGES`, flash, enthalpy and entropy, `binary_parameter_table`), `web/src/opd/types.ts`, `ThermoPage.tsx` |
| Table of data | every record with value, unit, source, range and whether it was measured, fitted or estimated |

A new unit is not finished with its own test. It must also work after and before other units, inside a recycle, and with components that have zero flow. Search the engine and the web app for the newest unit of the same kind to find the places a table like this forgets.

For a property method, check that the pieces agree with each other: ln φ against the derivative of the residual Helmholtz or Gibbs energy, H and S against temperature derivatives (Gibbs–Helmholtz), a pure component against its measured boiling point, and a mixture that is all one component against that pure component.

## 5. Check that it is finished

```bash
python .claude/skills/add-calculation/check.py cooling_tower --function cooling_tower_json --request request.json
```

It looks for the source, the translations, the test, the documentation and the connection, then replaces every number of your request with bad values. `missing` lines must be fixed. Read each `look` line and decide: "accepted without an error" is right for a zero drift loss and wrong for a negative flow.

Then `validate-calculation`. Finished means:

- [ ] `check.py` reports 0 missing, and you have an answer to every `look`.
- [ ] Results agree with an independent source, and `mutate.py` shows that the tests would notice a wrong constant.
- [ ] `docs/VALIDATION.md` says what it was checked against and what was not checked.
- [ ] The user guide, English and Turkish, if the user can see it.
- [ ] `TASKS.md` says `done` only for the part that works. What is left becomes its own row.
