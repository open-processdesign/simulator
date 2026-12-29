# T1536 direct HDA heat recovery

The physical direct candidate comes from the [T1535 HDA replay](../t1535/README.md).
It uses the same feed, SRK parameters, reactor conversions, cuts and purge
fraction. D989 uses the existing T253 synthesis, whose cascade follows
Linnhoff and Flower. Douglas Fig. 12.2-5 and Table 12.2-1 cover the recycle
structure and sharp material balance used in T1535. This replay requires
a matched independent HDA network with stream states, exchanger duties and
areas, external utilities and a common capital basis for quantitative
validation. Those data are missing. The result is **not validated**.
[Linnhoff and Flower (1978)](https://doi.org/10.1002/aic.690240411)

## Solved network

| Screened utility | Baseline kW | T253 pinch target kW | Solved network kW | Excess above target kW |
| --- | ---: | ---: | ---: | ---: |
| Heating | 3,871.55 | 194.22 | 280.40 | 86.19 |
| Cooling | 4,066.84 | 389.50 | 475.69 | 86.19 |

| Process match | Duty kW | Hot in / out K | Cold in / out K | Minimum approach K | Area m² |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reactor effluent to reactor feed | 3,591.15 | 893.15 / 371.81 | 356.89 / 857.42 | 10.062 | 237.76 |

The full 3,677.34 kW target drops to a 1.507 K internal approach when
flashed across the two sides. The bounded search retains 97.66% of that
duty and leaves 86.19 kW for each utility. The final failed trial reached
9.305 K. The exchanger's accepted terminal differences are 35.73 and
14.92 K. The internal profile therefore controls the result. Utility cooler
area changes from 43.58 to 19.40 m². The preheater is sized by fired duty.

The original trim outlets stay at 893.15 and 311.15 K. Their pressures and
the product pressures, temperatures and vapor fractions agree to output
precision. The primary product remains 7.939885 mol/s, alongside
15.885965 mol/s purge, 0.572204 mol/s light ends and 0.089097 mol/s
by-product. Maximum endpoint component flow change is 5.88e-8 mol/s.
After integration the maximum unit or overall relative mass and energy
errors are 1.67e-9 and 7.04e-9. The maximum overall reaction-adjusted
component residual is 6.00e-8 mol/s.

The baseline solve takes 13 Wegstein iterations across the two material
tears. The warm-started integrated solve takes one iteration with
`Reactor-out` as an additional thermal tear.

## Cost on a common basis

8,000 h/year, 0.20 annual capital charge, CEPCI 397, carbon steel and
U = 500 W/(m² K). The 10% annual cost uncertainty is a screening input.
Utility bills include electricity and use the engine's WVU utility
catalogue. Capital is priced bare-module equipment.

| Metric | Baseline | Solved network |
| --- | ---: | ---: |
| Annual utility bill, USD/year | 1,427,419 | 279,744 |
| Priced bare-module capital, USD | 1,808,232 | 1,116,954 |
| Partial annual total, USD/year | 1,789,065 | 503,135 |
| Annual uncertainty, USD/year | 178,907 | 50,314 |

The new exchanger contributes USD 117,997 of bare-module capital. The
partial annual total falls by USD 1,285,930/year with D772 combined
uncertainty of USD 185,847/year. Whole-plant economics remain undecided
because the reactor, phase separator, stabilizer and two liquid cuts lack a
capital estimate on this screening basis. The 280.4 kW fired heater is
below the Turton correlation range and uses the existing costing
extrapolation.

## Replay

Run from the task worktree. Optionally add `--output hda-heat-recovery.opd.json`
to save the solved network for inspection.

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
..\..\.venv\Scripts\python.exe validation/t1536/replay.py
..\..\.venv\Scripts\python.exe -m pytest -n 2 --basetemp .pt engine/tests/test_heat_recovery.py engine/tests/test_exchanger_network.py engine/tests/test_design_recycle.py engine/tests/test_costing.py engine/tests/test_utilities.py
```
