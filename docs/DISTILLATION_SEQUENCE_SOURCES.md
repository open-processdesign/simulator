# T1377 part 1 — Direct and indirect distillation sequences

**No complete example found** for [#382](https://github.com/open-processdesign/simulator/issues/382), so the maintainer decides the next step. The closest source, Emtir et al. (2003), lacks only the feed trays and the tray efficiency; it could serve as a check of the ranking (see *What the text adds*). The search read tables only, so **okunmadı** below can also mean that the value stands in the text of the paper.

## Closest match — Emtir, Mizsey, Rev and Fonyo (2003)

[Original paper](http://silverstripe.fkit.hr/cabeq/assets/Uploads/Cabeq-2003-01-5.pdf) · [Journal record](http://silverstripe.fkit.hr/cabeq/past-issues/article/624). Use the conventional D and I columns only. Each pair below follows the printed column order.

| Quantity | Direct | Indirect | Original location |
|---|---|---|---|
| Column pressure (kPa) | 101.33 / 101.33 | 101.33 / 101.33 | p. 35, Table 3, P |
| Reflux ratio | 2.25 / 1.67 | 0.90 / 1.87 | p. 35, Table 3, R |
| Actual trays | 91 / 98 | 93 / 88 | p. 35, Table 3, NA |
| Sequence reboiler duty (kJ/h) | 8.01E+06 | 8.99E+06 | p. 35, Table 3, QREB |
| Sequence condenser duty (kJ/h) | 7.88E+06 | 8.85E+06 | p. 35, Table 3, QCOND |
| Total annual cost ($/yr) | 6.48E+05 | 7.20E+05 | p. 35, Table 3, TAC |

Table 1 (p. 32) lists a total feed of 100 kmol/h and mole fractions of 0.333/0.333/0.333 for ethanol/n-propanol/n-butanol. The respective product mole fractions are 0.99/0.990/0.99. Preserve the printed rounding. The n-butanol product column pairs an n-butanol flow of 0.000 kmol/h with a fraction of 0.99 in the same table. Do not silently correct that inconsistency.

Table 2 (p. 32) prices low- and middle-pressure steam at 17.7 and 21.8 $/ton, cooling water at 0.0272 $/ton and electricity at 0.1 $/kWh. Annual operating hours and capital annualization basis are **okunmadı** in the tables.

### What the text adds (Claude, review of #384)

Read through an automatic transcript of the PDF, not on the page itself: check against the original before use.

| Input | Value | Place |
|---|---|---|
| Property method | UNIQUAC; its parameters are not given | p. 32, assumption a |
| Feed and products | saturated liquids at the column pressure | p. 32, assumption b |
| Pressure drop | ignored | p. 32, assumption c |
| Product purity | 99 mol %; the impurity of the middle product is split equally | p. 32 |
| Optimised by the authors | theoretical trays, reflux ratio, feed tray | p. 33 |
| Operating hours; plant life | 8000 h/year; 10 years, straight line without interest | p. 41, Appendix A3 |
| Cost index | Marshall and Swift 1056.8 | p. 41, Appendix A1 |

**Still missing:** the feed trays, the number of theoretical trays and the overall efficiency E₀ that links them to the actual trays (its equation A.1, p. 41, was garbled in the transcript), and the UNIQUAC parameters.

The later paper of the same group (Emtir and Etoumi, PRES 2007) gives 2.23 MW (direct) and 2.50 MW (indirect) for the same equimolar alcohol feed, with NRTL. The reboiler duties of Table 3 are 2.23 and 2.50 MW after conversion, so its "energy consumption" is very probably the reboiler duty. The two papers are not independent of each other.

**Use as a ranking check, if the maintainer agrees:**

- Vary what is missing (feed trays, efficiency, UNIQUAC or NRTL parameters) over a range fixed in advance. The check passes only if the direct sequence needs less heat over the whole range, not at a chosen point.
- Calculate the reflux from the purity. With the printed reflux ratios the duties, and so the ranking, would follow almost by themselves.
- It does not validate stages, feed trays or cost.
- One case in which the direct sequence wins cannot show that the program also finds the opposite. That needs a second case with the indirect sequence ahead; CET 76 has such mixtures, but with more inputs missing.

## Original tables checked

Pages are printed pages except where marked PDF. Each row identifies the source of every value in it. **okunmadı** means unread or unverified in an original table. It does not imply that the authors omitted the information. No inputs were taken from summaries, narrative text or diagrams.

| Source and location | Evidence | Gaps for reproduction | Licence |
|---|---|---|---|
| Emtir et al. (2003), p. 32 Tables 1–2 and p. 35 Table 3 | See paired data above. | Feed thermal state, feed pressure, property method and feed trays **okunmadı** in the tables; all but the feed trays are in the text (above). Actual trays cannot be used as equilibrium stages without justification. | Historical licence okunmadı. |
| [Hernández-Gaona and Hernández (2004)](http://silverstripe.fkit.hr/cabeq/assets/Uploads/CABEQ-2004-2-6.pdf), p. 138 Table 1, p. 141 Tables 6–7 and p. 142 Table 8 | F1 fractions A/B/C are 0.33/0.33/0.34 (Table 1). For mixture I, F1, conventional DS columns C1/C2 have reflux ratios 2.59/3.18 and reboiler duties 410.6/481.2 kW (Table 8). | Tables 6–7 report savings. Table 8 covers direct designs only. Matching conventional indirect duties and design, feed stages and total stages okunmadı. | Historical licence okunmadı. |
| [CET 76, 134](https://www.aidic.it/cet/19/76/134.pdf), p. 801 Table 3 (direct), p. 802 Table 4 (indirect) | n-pentane/n-hexane/n-heptane at 10.00/10.00/80.00 mol %. Reboiler duty in kW, baseline then optimized, is 29.21 then 29.00 direct and 26.00 then 24.60 indirect. | Only sequence totals. See missing inputs below. | © 2019 AIDIC Servizi S.r.l. Reuse terms okunmadı. |
| Same paper, p. 802 Tables 5 (direct) and 6 (indirect) | Benzene/toluene/xylene at 20.00/60.00/20.00 mol %. Reboiler duty in kW, baseline then optimized, is 3,962.4 then 3,781.4 direct and 4,393.3 then 4,087.4 indirect. | Same gaps. Xylene isomer okunmadı. | Same as above |
| [Emtir and Etoumi, PRES 2007](https://skoge.folk.ntnu.no/prost/proceedings/icheap8-pres07/pres07webpapers/13%20Emtir.pdf), PDF p. 4 Tables 2 (direct) and 3 (indirect), base cases | Ethanol/n-propanol/n-butanol at 45/10/45 mol %. Direct energy consumption 1.82 MW and indirect 2.16 MW. Corresponding total annual costs are 5.38 and 6.30 in units of 10⁵ $/yr. | “Energy consumption” does not identify reboiler duty. Utility prices, annual hours and annualization basis okunmadı. See also below. | okunmadı |
| [Bashir, KFUPM](https://eprints.kfupm.edu.sa/139895/1/201305610-SHERAZ_BASHIR.pdf), p. 48 Table 4-1 | Ethanol/propanol/butanol mole fractions 0.20/0.60/0.20 at 100 kgmol/h, 1 bar and q = 1. Product specifications 99/98.5/99 mol %, column pressure 1 bar, total condenser, NRTL. | Case specification alone cannot establish both designs. | okunmadı |
| Bashir, p. 120 Table 5-7 | Indirect S-100/S-101 have 32/27 total stages, reboilers 1876/1144 kW and condensers 1873/1128 kW. Cooling water US$0.073/m³ and steam US$17.01/Ton. | Feed stages, reflux and matching direct design and duties okunmadı. | Same as above |
| Bashir, pp. 116, 119–121 Tables 5-5 through 5-8 and p. 131 Table 6-2 | Utility coefficients, divided-wall economics, conventional train and retrofit comparisons. | The divided-wall alternative cannot supply the direct case. Items 4-47 through 4-50 are figures (pp. 101–104), with the alcohol flowsheet in Figure 4-50. | Same as above |
| [Duanmu, Chia and Sorensen](https://discovery.ucl.ac.uk/id/eprint/10145010/1/CHEERD-D-20-01618-clean.pdf), p. 32 Table 2 and pp. 34–37 Tables 4–7 | Table 2 (p. 32) specifies 1000 kmol/h of saturated liquid and 1 bar feed and column pressure. Table 7 (p. 37) compares dividing-wall designs. Appendix C covers costs (pp. 42–44). The final page (p. 45) lists references. | No matched conventional direct and indirect design and duty tables found. | okunmadı |
| [CET 69, 041](https://www.aidic.it/cet/18/69/041.pdf), p. 244 Tables 1–2 and p. 245 Table 3 | Mixtures, utility prices and a separation index by purity requirement. | Paired column specifications and duties okunmadı. | © 2018 AIDIC Servizi S.r.l. Reuse terms okunmadı. |

## Recommendation

Use Emtir et al. (2003) as a ranking check only, or request its feed trays and clarification of Table 1 from the authors. CET 76 is a fallback if the authors can provide the simulation inputs. For both CET 76 and PRES, the following remain **okunmadı** in tables for the paired cases: feed rate and condition, feed and column pressures, property method, total stages, feed stages, reflux and product purity or recovery. Keep baseline and optimized cases separate. Bashir's alcohol feed cannot fill these gaps for another study.

The [Emtir and Etoumi journal version](https://doi.org/10.1007/s10098-008-0174-3) and [Khalifa and Emtir](https://doi.org/10.1007/s10098-008-0171-6) returned publisher pages without readable PDF tables. Original tables, pages and licences for these and the remaining issue leads are **okunmadı**. These include Fang et al. (CIESC Journal, 2017), Kumar et al. (Separation Science and Technology, 2017), Annakou and Mizsey and Lin et al. The CET 76 duties above come from that paper's own simulations. They have not been attributed to Fang or Kumar.

The [current CABEQ policy](https://hrcak.srce.hr/en/cabeq) lists CC BY 4.0. Its applicability to the archived editions was not independently confirmed.

## Follow-up search for an indirect winner (#382)

**No complete indirect winner verified.** Lower reported reboiler demand alone does not establish equal separation. The comparisons below are between published columns only. Unread data are marked **okunmadı**. See D851 for the separate comparison protocol.

| Source and licence | Original table evidence | Decision |
|---|---|---|
| [CET 76, 134](https://www.aidic.it/cet/19/76/134.pdf), © AIDIC, reuse terms okunmadı | Table 3 p. 801 (direct) and Table 4 p. 802 (indirect), unoptimized reboiler kW. At 10.00/10.00/80.00 mol % each, n-pentane/n-hexane/n-heptane gives 29.21 vs 26.00, benzene/toluene/ethylbenzene 44.11 vs 30.55 and isopentane/n-pentane/n-hexane 103.03 vs 32.60. | All favour indirect. No paired stage counts, feed trays, reflux, feed state and flow, pressure, property method or achieved product recoveries verified in the tables. Do not import a design from another feed. |
| [Patil and Jadhav](https://www.tsijournals.com/articles/simulation-analysis-of-fully-thermally-coupled-distillation-column.pdf), licence okunmadı | Feed specifications in Table 1 p. 1626. Total reboiler kW, direct vs indirect, are 2564.54 vs 2708.9 (Table 3 p. 1629), 1716.5 vs 1745.88 (Table 4 pp. 1629–1630) and 9936.66 vs 10024.50 (Table 5 p. 1630). | None favours indirect. Use System 1 for duties only. Pressure drops, binary parameters and achieved purities okunmadı. |
| [Wang et al., Processes 7, 323](https://doi.org/10.3390/pr7060323), CC BY 4.0 (p. 17) | Table 5 p. 10 and Table 6 p. 11 cover a four-component alkane feed and sharp sequence costs. Table 11 p. 14 covers refinery costs. | No matching ternary conventional pair. |

Further leads checked for full text were [Kumar et al.](https://doi.org/10.1080/01496395.2016.1250775), [Annakou and Mizsey](https://doi.org/10.1021/ie950445+) and [Improved direct and indirect systems of columns for ternary distillation](https://doi.org/10.1002/aic.690440407). Original tables, pages and licences **okunmadı**. The Fang et al. CIESC archive also denied access. The strongest next lead remains the underlying input files for the CET 76 cases.
