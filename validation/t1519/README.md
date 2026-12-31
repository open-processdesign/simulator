# T1519 solvent and decanter split

[D994](../../DECISIONS.md#d994---residue-curve-screening-of-solvent-and-decanter-designs-t1519)
sets the screen and acceptance limits. This is a fixed-setting engineering
design with **not validated** results. A residue curve gives equilibrium
directions. The rigorous solve separately checks finite-stage performance
at the submitted rates, stages and reflux or boilup.

From the worktree root:

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
& ..\..\.venv\Scripts\python.exe validation/t1519/replay.py extractive
& ..\..\.venv\Scripts\python.exe validation/t1519/replay.py decanter
& ..\..\.venv\Scripts\python.exe validation/t1519/replay.py refusal
& ..\..\.venv\Scripts\python.exe validation/t1519/replay.py references
& ..\..\.venv\Scripts\python.exe -m pytest -n 2 --basetemp .pt engine/tests/test_azeotrope_split.py engine/tests/test_ternary.py engine/tests/test_stage_column.py
```

Use `--screen` with either design to inspect feasibility without solving
the OPD candidate. The Python request returns the complete curve or
branch samples in `evidence`.

## Generated designs at 101325 Pa

| Case and product | Rate (mol/s) | Mole fraction of key | Fresh-feed recovery |
|---|---:|---:|---:|
| Extractive ethanol overhead | 13.888889 | 0.99340951 | 0.99340951 |
| Recovery water overhead | 13.889889 | 0.99333799 | 0.99340951 |
| Decanter butanol bottoms | 39.996500 | 0.99997419 | 0.99988669 |
| Decanter water bottoms | 60.003500 | 0.99992447 | 0.99998280 |

**Glycerol extractive.** The binary azeotrope is at ethanol mole fraction
0.908410 and 351.465 K. The ternary feed and recovery-edge probes both
run towards the glycerol node. Ethanol/water relative volatility is
about 2.754 at the solvent-loaded feed and 3.174 at the solvent-loaded
binary azeotropic ratio. The engineering demo uses the published first
column stage count and reflux ratio, the repository's assumed first
distillate rate and 298.15 K solvent inlet, and its own 8-stage recovery
column at reflux ratio 0.5. It cools the recovered solvent and supplies
0.001 mol/s fresh glycerol. The recycle is 12.222222 mol/s. Glycerol loss
is 0.001000001 mol/s, about 8.1812e-5 of what is sent to the extractive
column. The maximum absolute component residual is 8.20e-10 mol/s.
Reboilers use 1.701635 and 1.472812 MW. Both products clear the
0.98 purity and recovery minima.

**Butanol/water decanter.** The heterogeneous azeotrope is at 366.873 K
and butanol mole fraction 0.231010. The boiling tie line spans 0.058422
to 0.424219 and the cooled tie line at 313.15 K spans 0.024880 to 0.479040.
The binary residue branches flow towards the two pure bottoms. Both
products clear the 0.99 purity and recovery minima with 139.765899 mol/s
recycle and maximum absolute component residual 1.994e-8 mol/s.
Reboilers use 6.900083 and 0.854022 MW, and the cooler removes 6.804018 MW.
At the saved example's matching feed and settings, outlet purities agree
at the displayed precision and the largest absolute flow difference is
1.7e-8 mol/s. The largest absolute duty difference is below 0.002 W.
This is an engine reproducibility check using the same thermodynamics.

**Refusal.** Requesting a 380 K decanter gives `decanter_not_subcooled`
against a calculated boiling temperature of 366.873 K. The response
includes the boiling tie line and has no candidate document.

## Ethanol examples and published design

The saved [ethylene glycol example](../../examples/ethanol-extractive-distillation.opd.json)
uses Dortmund UNIFAC, 100 mol/s fresh feed, 150 mol/s ethylene glycol,
and one column. It gives 32 mol/s overhead at 0.900941 mole fraction
ethanol (0.576602 fresh ethanol recovery), with 50322.59 kJ/kmol fresh
feed reboiler duty. Both flowsheets send ethanol overhead and heavy
solvent to the first bottoms. Solvent, property method, reflux, stage
count and product rate differ. Patil direct and indirect are benzene,
toluene and p-xylene sequences using PR. They supply no ethanol or
azeotropic separation reference. [Patil basis](../t1377/FORMAL.md)

The repository's [transcription](../extractive-ethanol-glycerol-25.case.json)
of Benyahia, Benyounes and Shen (2014), Tables 1 and 2, reports equimolar
saturated ethanol/water, NRTL, 0.44 mol glycerol per mol fresh feed, 25
stages, feed trays 22 and 4, and reflux ratio 1.6. The isolated-column
validation case independently replays both printed outputs on the
repository's assumed distillate rate and solvent temperature.
[Published source](https://core.ac.uk/download/163104913.pdf)

| Isolated first-column quantity | Published | OPD | Deviation | Limit |
|---|---:|---:|---:|---:|
| Ethanol overhead mole fraction | 0.9954 | 0.99340961 | -0.00199039 | 0.005 absolute |
| Reboiler duty (kJ/kmol fresh feed) | 62571.1 | 61257.81 | -2.099% | 4% relative |

Both numerical checks pass conditionally. The published first column
distillate rate and solvent inlet temperature remain missing. The
recovery settings, recycle composition and rate, make-up and solvent
loss and a common full-loop product basis are also missing. The
generated loop's first-column load is about 61258.85 kJ/kmol fresh feed.
This numerical proximity cannot validate the full loop. No utility,
cost or operating-temperature feasibility claim follows from the
thermodynamic calculation.

The [sequence screen](../../docs/SEQUENCE_SCREEN.md#azeotrope-separation)
uses the same runtime through separate feasibility and solve actions.
The [form requests](form-requests.json) are checked in the web form tests
and replayed through the engine's JSON entry point for both cases.

