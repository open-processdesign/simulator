# T1517 absorber and stripper comparison

D990 engineering replay. **Not validated.**

From the worktree root on Windows:

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
& ..\..\.venv\Scripts\python.exe validation/t1517/replay.py
```

The replay calls the JSON engine entry point with [request.json](request.json).
The 50 mol/s fresh feed contains 70 mol% propane and 30 mol% n-pentane at
330 K and 500 kPa. Both routes use Peng–Robinson. The ordinary column uses
450 kPa and a total condenser. The alternative uses a five-stage adiabatic
absorber at 450 kPa and a seven-stage refluxed stripper at 455 kPa, with
20 mol/s of stripper bottoms recirculating through the cooler and valve.
The rich-liquid pump raises its pressure before the stripper.

The submitted make-up and ordinary overhead targets are engineering design
inputs derived from an open-tear calculation. The open-tear trial
replaced the recycle with an inlet guess and returned the cooled,
depressurized solvent to a temporary outlet. Successive trials used that
outlet's key-component rates and the combined product solvent loss as the
next tear composition and make-up. The ordinary top rate and purity use the
resulting light product's two fresh-feed component rates. In the replay the
engine independently closes the recycle, checks both full products and
prices the two solved routes. The solvent price of USD 0.20/mol and annual
operation of 8000 h are scenario inputs.

| Product | Route | Rate (mol/s) | Key purity (mol%) | Fresh-feed key recovery (%) |
|---|---|---:|---:|---:|
| Propane | Ordinary | 31.99613 | 92.16524 | 84.25518 |
| Propane | Absorber/stripper | 32.14727 | 91.73303 | 84.25619 |
| n-Pentane | Ordinary | 18.00387 | 69.39165 | 83.28787 |
| n-Pentane | Absorber/stripper | 17.99893 | 69.38503 | 83.25707 |

The largest differences are 0.004322 in mole fraction, 0.000308 in recovery
and 0.004702 in relative product rate. Each is within the D990 limit of
0.005. The absorber/stripper's largest overall component error is
4.91e-8 mol/s. Across the overall and unit boundaries, the maximum relative
mass and energy errors are 1.34e-9 and 1.07e-9.

The ordinary condenser uses 1.372 MW of refrigeration and the reboiler uses
0.239 MW of LP steam. The stripper condenser uses 0.655 MW of cooling water
and the reboiler uses 2.391 MW of HP steam. The rich trim uses 0.090 MW of
cooling water, the recycle cooler uses 1.570 MW of refrigerated water and
the pump draws 42.4 W of shaft power.

The stripper returns 19.92716 mol/s of n-decane, 99.99983% of the solvent
entering the stripper. The products carry 0.14616723 mol/s and 0.00003312
mol/s of solvent. Total loss is 0.14620035 mol/s and fresh make-up is
0.14620040 mol/s. The ordinary route costs USD 365,170/year in utilities.
The alternate route costs USD 884,799/year in utilities plus USD
842,114/year in make-up. Its annual operating bill is USD 1,361,744
higher, with a D772 difference band of USD 176,510 at the 10% scenario.
The comparison covers operating cost at the specified pressures.

The refusal uses the same components, feed rate, composition and ordinary
product targets with a 400 K feed and a five-stage column at 1.8 MPa.
Its condenser uses 1.211 MW of cooling water at 329.585 K. The engine returns
`no_refrigeration_needed` without building the alternative.

The repository's acetone/water teaching example exercises the recycle
topology. The published oil-absorber field checks cover absorber outputs.
An independent comparison still needs a published input deck or equivalent
tables for both routes at the same feed and product slate, with circulation,
per-product solvent loss, make-up and condenser, reboiler and cooler duties.
