# T1511 rigorous runs — not validated

Both results use D977. Run from the repository root with the reference
dependencies installed.

    python validation/t1511/replay.py alcohols
    python validation/t1511/replay.py hydrocarbons

Each tree runs in its own process on one native numerical thread, with the
three D977 rounds and all D977 acceptance limits. The 55 s interactive
budget is replaced by 240 s per tree (`--seconds`). This offline allowance
was set after the first run and after an unscored timing run, so it is not
prospective. It changes no acceptance limit.

The first version of this replay gave each tree about 10 s and interrupted
the solver through Python line tracing. It reported a budget stop for all
ten trees. Tracing slowed each column solve, and one untraced attempt takes
35 to 37 s on the alcohols, so those stops described the replay and not the
solver. The interactive API still stops starting attempts after 55 s and
can therefore leave trees unevaluated.

**D977 runs.** All ten trees gave complete, balanced solutions, but in each
tree at least one product missed the common planned purity by more than
5e-6 (9e-6 to 8e-5 for the alcohols, 4e-5 to 1.9e-3 for the hydrocarbons).
Three reflux targets hold three purities, the fourth floats, and the stage
changes of D977 did not remove the gap. None of these rows qualified.

**D979 runs.** D979 replaces the stage changes by the rate correction that
the ternary code already uses. The rule was written after the D977 runs and
before these. All ten trees qualify after one correction. The tables below
show these runs. Purity is matched within 5e-6. Recovery is above its
minimum but not equal between the trees, by up to 9.4e-5 for the alcohols
and 2.7e-3 for the hydrocarbons.

**Reading.** Each feed has a lowest duty, but every other tree lies inside
the 30% screening band per total, so the trees cannot be distinguished.
Stage counts come from the shortcut and are not optimised.

## Equimolar alcohols — not validated

A = methanol, B = ethanol, C = 1-propanol, D = 1-butanol. Use the Ghadrdan
composition, saturated liquid, and an engineering run basis of 100 mol/s,
101325 Pa and 95% minimum purity and recovery for every product. This
pressure and throughput are simulation inputs. The bundled NRTL data use
ChemSep for methanol/1-butanol and NIST ThermoML fits for the other five
pairs. The corresponding publications are
[methanol/ethanol](https://doi.org/10.1021/je0601309),
[methanol/1-propanol](https://doi.org/10.1016/j.jct.2011.08.006),
[ethanol/1-propanol](https://doi.org/10.1016/j.fluid.2012.05.016),
[ethanol/1-propanol](https://doi.org/10.1016/j.fluid.2015.04.009),
[ethanol/1-butanol](https://doi.org/10.1021/je500731x) and
[1-propanol/1-butanol](https://doi.org/10.1016/j.jct.2010.02.001).

| Tree | Attempts / column solves / time | Stages T-1/T-2/T-3 | Total reboiler duty, MW | Largest purity gap | Recovery minus plan, A/B/C/D | Result | Ranking (D978) |
| --- | --- | --- | ---: | ---: | --- | --- | --- |
| A/BCD, B/CD, C/D | 2 / 90 / 74 s | 32/27/22 | 11.12 | 3e-10 | 0/0/+1.8e-05/-1.8e-05 | targets met | reference |
| AB/CD, A/B, C/D | 2 / 88 / 76 s | 27/31/22 | 11.30 | 3e-09 | 0/0/-3.2e-05/+3.2e-05 | targets met | cannot be distinguished |
| A/BCD, BC/D, B/C | 2 / 83 / 69 s | 32/22/25 | 12.03 | 2e-09 | 0/-1.2e-05/+1.2e-05/0 | targets met | cannot be distinguished |
| ABC/D, A/BC, B/C | 2 / 81 / 72 s | 24/34/25 | 12.60 | 7e-10 | 0/-5.7e-06/+5.7e-06/0 | targets met | cannot be distinguished |
| ABC/D, AB/C, A/B | 2 / 80 / 73 s | 24/25/31 | 13.18 | 2e-12 | -8.4e-05/+8.2e-05/0/0 | targets met | cannot be distinguished |

The duties span 11.12 to 13.18 MW.

## Equimolar hydrocarbons — not validated

A = n-butane, B = isopentane, C = n-pentane, D = n-hexane. Use the existing
`test_sequences.case(4)` fixture, with a saturated-liquid feed of
100 mol/s at 500000 Pa and 98% minimum purity and 97% minimum recovery
for each product. The PR package's bundled interaction parameters use
ChemSep for n-butane/n-pentane and n-butane/n-hexane. The other four
are E-PPR78 estimates at 298.15 K (Qian, Jaubert and Privat,
*Fluid Phase Equilibria* 354, 2013, p. 212).
[Engine parameter references](../../engine/opd_engine/adapters/cubic_kij.py).

| Tree | Attempts / column solves / time | Stages T-1/T-2/T-3 | Total reboiler duty, MW | Largest purity gap | Recovery minus plan, A/B/C/D | Result | Ranking (D978) |
| --- | --- | --- | ---: | ---: | --- | --- | --- |
| AB/CD, A/B, C/D | 2 / 86 / 147 s | 119/29/29 | 11.29 | 2e-08 | -3.6e-05/+3.6e-05/+1.7e-05/-1.7e-05 | targets met | reference |
| A/BCD, B/CD, C/D | 2 / 92 / 143 s | 31/114/29 | 11.39 | 3e-06 | 0/0/-2.0e-03/+2.0e-03 | targets met | cannot be distinguished |
| A/BCD, BC/D, B/C | 2 / 85 / 112 s | 31/29/106 | 12.12 | 3e-15 | 0/+6.8e-04/-6.8e-04/0 | targets met | cannot be distinguished |
| ABC/D, AB/C, A/B | 2 / 94 / 155 s | 28/119/29 | 12.29 | 6e-07 | +1.3e-03/-1.3e-03/0/0 | targets met | cannot be distinguished |
| ABC/D, A/BC, B/C | 2 / 95 / 119 s | 28/28/106 | 12.43 | 2e-15 | 0/+1.4e-03/-1.4e-03/0 | targets met | cannot be distinguished |

The duties span 11.29 to 12.43 MW.

The separate [D978 shortcut comparison](GHADRDAN.md) is complete.
