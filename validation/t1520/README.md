# T1520. Sequence ranking robustness

Status is partial. These engineering results are **not validated**. D988
sets the scope, inputs and numerical limits before calculation.
[Decision D988](../../DECISIONS.md#d988---turning-points-and-cost-versus-utility-co2-t1520)

## Replay

Run from the current worktree root. The full replay took about 132 seconds
on the shared Windows machine. Add `--prices-only` for the shorter tariff
and hours replay, which uses the approximately 30-second base solve.

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
& ..\..\.venv\Scripts\python.exe -m validation.t1520.replay
```

The D982 fixed-pressure case uses a 100 mol/s equimolar saturated liquid
of pentane, hexane and heptane at 101.325 kPa, with common 0.98 purity and
recovery minima. SEQ-1 is the direct train and SEQ-2 is the indirect train.
Both qualify after rigorous evaluation. The base economic comparison uses
8000 hours per year, WVU utility tariffs and utility cost alone. Annual
utility CO2 uses the factors in the repository catalogue.

## Price and hours results

The D772 band is the root-sum-square of the two scenario bill uncertainties
at 10% per bill. Boundary values belong to the indistinguishable interval.
Price sweep results below are in USD/GJ on the common WVU comparison basis.

| Price varied | Other tariffs | Equality | Indistinguishable within the 0–100 sweep | Distinguishable cost |
| --- | --- | ---: | --- | --- |
| Cooling water | WVU | 6.920910493 | 3.589116 to 10.761115 | SEQ-1 below the band, SEQ-2 above |
| LP steam | WVU | None in range | 51.805242 to 100 | SEQ-1 below the band |
| LP steam | Cooling water at 20 USD/GJ, other tariffs at WVU | 71.891368752 | 25.416923 to 100 | SEQ-2 below the band |

At the water equality both bills are USD 1,955,063.83/year. At the steam
equality both bills are USD 12,394,173.46/year. Substituting the unrounded
tariffs in the utility calculator with the original assignments yields
signed residuals of −2.33e-10 and +3.73e-9 USD/year, respectively, both
within the predeclared USD 1/year tolerance. At the WVU cooling-water
tariff, the algebraic steam equality is −24.409826 USD/GJ, outside the
physical range. With the hypothetical cooling tariff, steam reverses
the nominal equality but reaches only indistinguishable costs on its
high-price side within the tested range. The hours sweep ties at 0 h/year
and favours SEQ-1 for all positive hours in the utility-only WVU case.

## Feed and method results

The rigorous feed runs hold the composition and inlet specification fixed
and scale the distillate flow specifications at the saved design. Both
endpoint gaps have the same sign. The search therefore finds no bracketed
turning point from 90 to 110 mol/s. The tested endpoints do not exclude
interior paired or tangent crossings. PR and SRK both meet the product
and balance checks for both trains at the nominal feed. Property methods
are discrete scenario points.

| PR feed, mol/s | Direct minus indirect, USD/year | D772 band, USD/year |
| ---: | ---: | ---: |
| 90 | −459,140.54 | 218,795.03 |
| 110 | −561,171.77 | 267,416.15 |

## Cost and emissions trade-off

| Scenario | Direct USD/year | Indirect USD/year | Direct t CO2/year | Indirect t CO2/year | Non-dominated |
| --- | ---: | ---: | ---: | ---: | --- |
| PR, WVU | 1,444,907.67 | 1,955,063.83 | 11,135.18 | 14,351.28 | SEQ-1 |
| SRK, WVU | 1,443,518.64 | 1,959,013.96 | 11,124.71 | 14,381.77 | SEQ-1 |
| PR, cooling water at 20 USD/GJ | 2,971,124.28 | 1,955,063.83 | 11,135.18 | 14,351.28 | Both |

In the last case the direct train saves 3,216.11 t CO2/year at a cost
premium of USD 1,016,060.45/year, beyond the USD 355,666.33/year band.
The changed tariff leaves the duties and emissions fixed. The provenance
for steam and chilled-water emissions is IPCC 2006 and Ember 2025 as
implemented in `utilities.py`. The cooling-water zero factor excludes
pumping and fans. A missing factor leaves the respective annual CO2
and frontier membership unavailable.

A matched published comparison with the same feed, products, duties,
tariff basis and utility CO2 boundary is still needed. The Sequences interface
lacks controls for scenario requests and views for the cost band, equality
points, and cost versus CO2 frontier.

