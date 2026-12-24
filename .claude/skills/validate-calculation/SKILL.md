---
name: validate-calculation
description: Use when a calculated number has to be shown to be right - writing tests for a new model, adding a case to the Validation Center, working on the validation campaign, comparing with CHEMCAD, DWSIM, a textbook or measured data, or when someone asks "doğru mu", "CHEMCAD ile aynı mı", "how accurate is this". Covers what counts as a reference, limits, checks without a reference, and testing the tests
---

# Validate a calculation

Tests written beside a model tend to agree with it for the wrong reason: the expected value came from the same code, the same table or the same mistake. Such a test passes for ever and proves nothing. Everything here serves one question: **if this number were wrong, what would tell us?**

## 1. Find an independent reference

Best first:

1. Measurements with a stated uncertainty (NIST ThermoML, original papers).
2. A standard's own verification values (IAPWS, GERG, ASME).
3. An exact solution of a simple case, derived outside the module.
4. A worked example in a textbook, with its edition and example number.
5. Another simulator. It shows agreement, not truth: two programs share the same equations and often the same data.

Not a reference: output of our own engine, the constants of the module repeated in the test, data to which the parameters were fitted, or a value you remember. A library that our code calls is not independent of our code.

If you find none, say so in `docs/VALIDATION.md` and use section 3. That is an honest result. An invented reference value is the worst one possible here, because it makes a wrong model look checked.

Copy the reference as printed, in the unit of the source, and convert our answer. Check that both sides mean the same thing: reference state of enthalpy, gauge or absolute pressure, mole or mass fraction, higher or lower heating value, property method, efficiency.

## 2. Set the limit before you look at the result

Take it from the uncertainty of the source, the digits it prints and the scatter usual for that kind of correlation. `validation/README.md` lists the usual limits. Choose the points by a rule, not by how well they fit.

If the result is outside: look for the cause (`systematic-debugging`), first in units and reference states, then in the constants, then in the assumptions. Do not widen the limit, change the point or tune a parameter to one case. If the cause is understood and stays, it is a `gap` with a note in English and Turkish that names the cause. A gap that users can read is a strength of this project.

## 3. Checks that need no reference

Use these beside the reference cases. Loop over a few dozen inputs from a seeded `random.Random(0)` instead of one comfortable point.

| Holds for | Check |
|---|---|
| Every unit | mass, each component or each element, and energy balance |
| Everything | twice the flow gives twice the duty at the same temperatures; the order of components does not matter |
| Rating and design | the design result put into the rating gives the design back |
| Flash | the outlets mixed and flashed again give the same split; T–P, P–H and P–S agree; fugacities of a component are equal in both phases |
| Exchangers | no crossing of temperatures; more area never gives less duty |
| Columns | more stages never need more reflux for the same split; total reflux gives the Fenske number |
| Reactors | conversion approaches equilibrium with volume and never passes it; a small step in a CSTR and a PFR agree |
| Pressure drop, power | zero flow gives zero; the direction is right; laminar flow follows Hagen–Poiseuille |
| Limits of the model | infinite dilution, pure component, ideal gas at low pressure |
| Numerical methods | half the step changes the result by the order of the method |

## 4. Test the tests

```bash
python .claude/skills/validate-calculation/mutate.py cooling_tower
python .claude/skills/validate-calculation/mutate.py adapters/lkp --tests test_lkp.py
```

It makes each number of the module 5 % larger, one at a time in a temporary copy, and lists the changes that no test noticed. Read the list:

- **A coefficient or a data point:** add a test with a value from the source that depends on it. For a table of data, type a few rows again from the source in the test; do not import the table.
- **An input limit, a number of intervals, a tolerance:** usually fine. Test a limit if exceeding it would give a wrong result.
- **A coefficient with little effect:** compare an intermediate result instead of the final one.

When this skill was written, 38 of 40 changes were noticed in the new Lee–Kesler–Plöcker module and 4 of 31 in a new packing table, although all tests passed in both.

## 5. Record it

- A case in `validation/<name>.case.json` for every model with an independent published value. Format and rules are in `validation/README.md`; run it with `opd benchmark validation`. If the tool is not in `_CALCULATIONS` of `engine/opd_engine/benchmark.py`, add it there.
- A row in `docs/VALIDATION.md`: what was compared, with which source, the limit, the test, and what is not checked.
- In reports, give the deviation and the source: "within 0.8 K of Perry's at four compositions". Do not write "validated" or "same as CHEMCAD" without the numbers. A planned case is not a passed case.

## Comparing with CHEMCAD

Agents cannot run CHEMCAD. Someone with a licence can, so prepare the comparison and ask the maintainer once for everything:

1. The flowsheet as a file or screenshots of every specification tab.
2. The property method and the binary parameters it used (K-value and enthalpy options, BIP table).
3. The stream table with all digits, and duties, powers and column results.
4. The version.

Rebuild it with the same inputs and compare in this order: feed enthalpies and densities, then single units with CHEMCAD's inlet streams, then the whole plant. A difference in the plant is otherwise impossible to place. Use the printed results only, not CHEMCAD's databank. `validation/hda-chemcad.case.json` is an example.
