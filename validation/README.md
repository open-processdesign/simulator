# Validation Center

Each `*.case.json` file is one published case. The engine solves it and every value is compared with its source. The same files are used in three places:

- **Tests:** `engine/tests/test_benchmark.py` holds every value to its limit on each pull request.
- **Pull requests:** the summary of the `engine` workflow lists the errors. Locally: `opd benchmark validation`.
- **App:** *Analysis → Validation Center* solves the cases in the user's browser. No result is stored.

The app also reads from them what each case covers (`engine/opd_engine/evidence/ranges.py`, D900), so that a case can be found for a flowsheet. Nothing has to be added for it: state components with their CAS numbers, and the conditions that the source gives.

## Rules

1. **Independent sources only:** measurements, another simulator, a textbook or a standard. A value that our own engine produced is not a reference, and neither are data that the model's parameters were fitted to in this repository. Formulas with an exact solution belong in the unit tests.
2. **As printed:** write the reference in the unit and with the digits of the source. The engine's answer is converted, not the reference.
3. **Limits come first.** Usual limits: bubble temperature 1 K, bubble pressure 5 %, vapour fractions 0.02, gas density and speed of sound 1 %, melting curves 3 K, diffusion 5 %, flows and duties against another simulator 0.5 to 4 %. Do not widen a limit to make a case pass.
4. **Choose points by a rule, not by the result.** For the VLE cases it is the measured point next to x = 0.1, 0.3, 0.5, 0.7 and 0.9.
5. **Explain what lies outside** with a `gap` note in English and Turkish: the cause, not only the size. A gap is shown to the user. When the engine improves and the value passes, the test asks for the note to be removed.
6. **A new model needs a case here** before it counts as finished.
7. Short extracts of numerical data with their citation only; no copied tables or figures. Measured data come from the open NIST ThermoML archive.

## Format

The files follow `schema/validation-case.schema.json`; the tests check it and refuse a value that is compared twice at the same conditions.

Common fields: `id` (the file name), `order`, `group` (`vle`, `properties`, `reaction`, `process`, `units`), `title`, `source` (`kind`: `experiment`, `simulator`, `textbook` or `standard`; `text`; `url`; `data`; optional `rights`: `extract` for a few cited numbers, the default, `open`, or `supplied` by the person who ran a licensed program), optional `note`. A check, or a bubble case, can state the `uncertainty` of its source in the form of its tolerance. The three kinds of case are described in `engine/opd_engine/benchmark.py`:

| `kind` | Solves | Use for |
|---|---|---|
| `bubble` | bubble points of a mixture with several property methods | measured vapour–liquid equilibrium |
| `flowsheet` | a file of `examples/` or a document in the case | plants, units, single streams |
| `calculation` | one of the Analysis tools | equipment from textbooks; `runs` holds several conditions of one calculation, each with its own `document` if needed |

## Errors of each release

`releases/` holds the errors of all cases for every release, and for dated states in between (D906). For a new release, with its engine and before the version is raised on `main`:

    python engine/scripts/evidence_history.py save 0.1.4

`opd benchmark` compares the present engine with the newest file; the Validation Center compares any two. What the examples calculate and no case
covers is in [docs/EVIDENCE_GAPS.md](../docs/EVIDENCE_GAPS.md); after a new case or example: `python engine/scripts/evidence_history.py gaps`.
