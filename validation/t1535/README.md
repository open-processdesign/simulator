# T1535 HDA recycle structure and material balance

## Sources

Wiley's abstract for J. M. Douglas, *A hierarchical decision procedure for process
synthesis*, AIChE Journal 31 (1985), 353–362, was readable. Its PDF endpoint
was inaccessible. A copy of Douglas's *Conceptual
Design of Chemical Processes* (1988, McGraw-Hill) was read online for §§5.1–5.2,
6.1–6.2, 7.1–7.3, Fig. 12.2-5 and Table 12.2-1. [Wiley abstract](https://aiche.onlinelibrary.wiley.com/doi/abs/10.1002/aic.690310302)
The copy of the book is not linked because its licence is unclear.

The physical flash replay uses fresh streams S1 and S3, the SRK package, the
0.75 and 0.02 conversions of R-6, the 0.15 bleed of S-12, 893.15 K at the
reactor, and 311.15 K at 3.18 MPa at the flash. The simplified layout uses the
3.20 MPa return discharge as the common mixer and reactor pressure. The saved
CHEMCAD replay has 3.19 MPa at the reactor inlet. The Turton template shows the
gas and liquid return loops with one reaction and omits diphenyl. The CHEMCAD
case supplies the second reaction for the Douglas graph. [CHEMCAD OPD](../../examples/hda-chemcad-validation.opd.json) · [Turton-based template](../../examples/hda-benzene-plant-template.opd.json)

## Topology and physical replay

The physical request yields two candidates. T1534's `same_structure` matches
the direct candidate to an independently wired OPD transcription of Douglas
Fig. 12.2-5. The comparison uses the two recycles, cooled flash, vapor bleed,
stabilizer, benzene-first cut and toluene/diphenyl cut. It represents each tower
and associated letdown or drum as a separation block, with the repository's
fresh-feed and recycle pressure restoration and explicit thermal conditioning.
Quench and detailed fractionation equipment are outside this graph. The
indirect sequence sends diphenyl out first and differs in the directed graph.

The direct physical candidate converges in 13 recycle iterations. The gas
and liquid returns are 90.02047 and 2.65629 mol/s. Feed and total external
outlet rates are 24.48715084 and 24.48715090 mol/s, with zero net stoichiometric
molar change. Mass flow is 0.8042919722 kg/s in and 0.8042919709 kg/s out.
The relative mass residual is −1.67e−9. The maximum C/H relative residual is
2.03e−9 and the maximum reaction-adjusted component residual is 5.88e−8 mol/s.
Both per-pass conversions pass. The tests also solve the indirect candidate.

## Published hand balance

The separate perfect-split replay uses Table 12.2-1's fresh rates, divided by
the table's fresh toluene rate of 273.4, to set an SI basis of 1 mol/s fresh
toluene. It uses the published 75% toluene conversion and 0.9694 selectivity.
With perfect phase and liquid cuts, fresh toluene is fully consumed overall.
Example 5.2-1 assigns `S` moles of benzene and `(1 − S)/2` moles of diphenyl
per mole of toluene consumed. Net hydrogen consumption is
`1 − (1 − S)/2` moles per mole consumed, and one mole of methane is formed.
The H₂ purge is fresh H₂ less net consumption, and the methane purge is fresh
methane plus production. The splitter fraction is specified by the table's
CH₄ purge and recycle ratio. The phase and liquid separations are sharp.

| External outlet component | Douglas Table 12.2-1 | OPD on the same table basis | Difference |
| --- | ---: | ---: | ---: |
| Hydrogen | 198.7 | 198.68300 | −0.01700 |
| Methane | 298.0 | 297.99998 | −0.00002 |
| Benzene | 265.0 | 265.03396 | +0.03396 |
| Toluene | 0 by complete recovery | 0 | 0 |
| Diphenyl (biphenyl) | 4.2 | 4.18302 | −0.01698 |
| Total | 765.9 | 765.89996 | −0.00004 |

All outlet and total differences pass the D986 absolute limit of 0.15 in
printed flow units. Normalize by 273.4 to return to the 1 mol/s fresh-toluene
basis. Sharp replay mass and maximum component residuals are 1.41e−8
relative and 7.72e−8 mol/s respectively. The comparison covers the published
sharp material balance and recycle topology. The SRK candidate uses different
feed, selectivity and purge specifications, and admits aromatic loss in the
vapor plus dissolved gas in the flash liquid. Its quantitative phase and
separation performance remains not validated. [D986](../../DECISIONS.md#d986---reaction-recycle-structure-t1535)

## Replay

From the worktree root in PowerShell with the shared environment

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
..\..\.venv\Scripts\python.exe validation/t1535/replay.py
..\..\.venv\Scripts\python.exe -m pytest -n 2 --basetemp .pt engine/tests/test_design_recycle.py
```
