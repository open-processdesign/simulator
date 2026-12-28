# T1514. Condenser-to-reboiler heat recovery

Status is partial. The engineering result is not validated.
[D983](../../DECISIONS.md#d983---condenser-to-reboiler-heat-recovery-t1514)
records the eligibility, balance limits and comparison tolerances.

From the repository root, run the direct sequence and the published table
checks with `.\.venv\Scripts\python.exe validation/t1514/replay.py`. Add
`--published-only` for the table checks alone. The first engineering run
took 26 seconds.

## Direct sequence demonstration

The D982 feed is 100 mol/s of equimolar n-pentane, n-hexane and n-heptane,
saturated liquid at 101.325 kPa. Both cases use PR, the A/BC then B/C
sequence, the same stage and feed-stage design, and the same 0.98 minimum
molar purity and recovery. T-2 supplies T-1. Pressure is absolute. Duties
are gross column duties with heat input positive.

| Case | Column | Pressure, kPa | Condenser, K | Reboiler, K | Condenser, MW | Reboiler, MW |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Separate utilities | T-1 | 157.611 | 323.150 | 369.853 | −2.16696 | 2.68705 |
| Separate utilities | T-2 | 101.325 | 341.614 | 371.225 | −2.81498 | 2.63193 |
| Coupled | T-1 | 157.611 | 323.150 | 369.853 | −2.16696 | 2.68705 |
| Coupled | T-2 | 299.944 | 380.853 | 413.104 | −3.30926 | 3.78293 |

Both exchanger ends are at 380.853 K on the hot side and 369.853 K on the
cold side under the isothermal duty convention. Thus the approach is
11.000 K everywhere in this model. The link transfers 2.68705 MW. T-2
rejects 0.62222 MW through its trim cooler, and T-1 needs zero trim heat.
External heat input is 3.78293 MW from LP steam. Cooling water removes
2.78917 MW. The signed boundary energy residual is −6.1e-9 W
(3.2e-16 relative). The relative mass error is 4.1e-16, and the largest
component residual is 2.2e-14 mol/s across the pair and individual
columns. The smallest achieved purity and recovery are both 0.980020448
in the baseline and 0.980020450 in the coupled case.

| Estimate | Separate utilities | Coupled | Change |
| --- | ---: | ---: | ---: |
| Utility bill, USD/year | 1,242,582 | 876,054 | −366,528 |
| Total module capital, USD | 1,533,519 | 2,517,274 | +983,754 |

The saving is 29.50% of the baseline bill and exceeds the D772 scenario
band of USD 152,036/year using 10% uncertainty on each bill. The cost
basis is 8000 h/year and CEPCI 397. The linked exchanger is 488.55 m² and
USD 161,651 bare-module. The donor shell increases by USD 37,350
bare-module including hydraulic resizing and pressure. The donor kettle
increases from USD 272,920 to USD 1,214,259 bare-module as its load rises
and its steam temperature margin falls. The total-module difference also
includes removal of the baseline receiver kettle and resizing of trim
equipment. The capital estimate has unquantified uncertainty. The model
uses the costing default U of 500 W/(m² K) and excludes pressure-transfer
equipment and power, piping, controls, pressure drop, fouling, detailed
exchanger rating and temperature glide. The decomposition limit for this
feed is unknown.

## Published comparison

Source is Mtogo et al., ACS Omega 8 (2023), 726–736, online 2022,
Tables 1–4. PubMed Central HTML at `PMC9835167` returned a reCAPTCHA page
when opening the table content. The original ACS article PDF opened in
the DTU Orbit repository. [ACS DOI](https://doi.org/10.1021/acsomega.2c05959)
[Original article PDF](https://backend.orbit.dtu.dk/ws/portalfiles/portal/304324122/acsomega.2c05959.pdf)

All four printed hot-minus-cold differences agree with the temperature
entries to the printed precision and exceed 10 K. All four relative
external-heating reductions agree with the printed percentages to within
0.005 percentage points.

| System | Recomputed approach, K | External heat reduction, GJ/h | Recomputed reduction, % |
| --- | ---: | ---: | ---: |
| THF / water | 42.70 | 2.54 | 32.3567 |
| Acetone / methanol | 68.39 | 13.85 | 43.3490 |
| Acetone / chloroform | 76.84 | 34.01 | 45.1001 |
| Acetonitrile / water | 49.78 | 4.38 | 37.0245 |

Table 1 identifies the property packages and Table 2 provides base
column designs. A matched replay requires the feed and recycle state
specifications, actual binary parameters, and integrated column
specifications and duties. Table 3 supplies exchanger areas. Independent
area or duty checks also require individual linked loads or the exchanger
coefficient on the specified table basis. Table 4 supplies aggregate
external heating for each design. The reduction between designs can
include changes in the gross column duties. The integrated Aspen balance,
exchanger sizing and economics remain partial.
