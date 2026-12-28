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

**Result.** All ten trees give complete, balanced solutions. None qualifies,
because at least one product lies more than 5e-6 from the common planned
purity. The three reflux targets hold three purities. The fourth floats with
non-neighbour leakage, and the two allowed stage corrections do not remove
it. No ranking is given. The duties below belong to slightly different
separations and are for information only.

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

| Tree | Attempts / column solves / time | Stages T-1/T-2/T-3 (last attempt) | Total reboiler duty, MW | Purity minus plan, A/B/C/D | All minima met | Result |
| --- | --- | --- | ---: | --- | --- | --- |
| A/BCD, B/CD, C/D | 3 / 134 / 129 s | 32/27/24 | 11.32 | 0/0/0/-1.7e-05 | yes | off the common separation |
| A/BCD, BC/D, B/C | 3 / 126 / 108 s | 32/22/27 | 12.00 | 0/0/+1.5e-05/0 | yes | off the common separation |
| AB/CD, A/B, C/D | 3 / 131 / 125 s | 27/31/24 | 11.50 | 0/0/0/+3.1e-05 | yes | off the common separation |
| ABC/D, A/BC, B/C | 3 / 123 / 111 s | 24/34/27 | 12.57 | 0/0/+8.8e-06/0 | yes | off the common separation |
| ABC/D, AB/C, A/B | 3 / 121 / 113 s | 24/25/33 | 13.07 | 0/+8.0e-05/0/0 | yes | off the common separation |

All products meet the 95% minima in every tree. The largest departure from
the plan is 8.0e-5. The lowest and highest duties are 11.32 and 13.07 MW.
That difference is far inside the 30% screening band per total (D978), so
the trees could not be told apart even if the matching limit were met.

## Equimolar hydrocarbons — not validated

A = n-butane, B = isopentane, C = n-pentane, D = n-hexane. Use the existing
`test_sequences.case(4)` fixture, with a saturated-liquid feed of
100 mol/s at 500000 Pa and 98% minimum purity and 97% minimum recovery
for each product. The PR package's bundled interaction parameters use
ChemSep for n-butane/n-pentane and n-butane/n-hexane. The other four
are E-PPR78 estimates at 298.15 K (Qian, Jaubert and Privat,
*Fluid Phase Equilibria* 354, 2013, p. 212).
[Engine parameter references](../../engine/opd_engine/adapters/cubic_kij.py).

| Tree | Attempts / column solves / time | Stages T-1/T-2/T-3 (last attempt) | Total reboiler duty, MW | Purity minus plan, A/B/C/D | All minima met | Result |
| --- | --- | --- | ---: | --- | --- | --- |
| A/BCD, B/CD, C/D | 3 / 138 / 220 s | 31/114/31 | 11.38 | 0/0/0/+1.9e-03 | yes | off the common separation |
| A/BCD, BC/D, B/C | 3 / 130 / 179 s | 31/29/108 | 12.00 | 0/0/-6.7e-04/0 | no | off the common separation |
| AB/CD, A/B, C/D | 3 / 133 / 229 s | 119/31/29 | 11.23 | 0/+4.3e-05/0/-1.6e-05 | yes | off the common separation |
| ABC/D, A/BC, B/C | 3 / 145 / 187 s | 28/28/108 | 12.28 | 0/0/-1.4e-03/0 | no | off the common separation |
| ABC/D, AB/C, A/B | 3 / 145 / 239 s | 28/119/31 | 12.22 | 0/-1.2e-03/0/0 | no | off the common separation |

Only A/BCD, B/CD, C/D and AB/CD, A/B, C/D meet all minima. The other three
miss the 98% purity of one middle product. The duties span 11.23 to
12.28 MW, again inside the screening band.

The separate [D978 shortcut comparison](GHADRDAN.md) is complete.

The D979 run is pending. Its replay will test the shared rate correction at
the same 5e-6 purity limit, report each recovery against the plan and give
the recovery range across measured rows. The tables above record D977.
