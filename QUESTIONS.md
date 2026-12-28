# QUESTIONS for the maintainer (Berkay)

Answer under each question (or in an issue). Agents: if unanswered, use the stated default.

## Open

**T1511 (ChatGPT).** Is an original input deck or a complete published finite-stage reference available for all five simple four-component trains?
For Mendez-Valencia et al. (2008), the necessary inputs include the correct M1 feed rate and identity, feed thermal states, column settings, and recoveries on the same fresh-feed basis. Default is to proceed with bounded engineering checks and keep the results not validated. See [the source audit](validation/t1511/SOURCES.md).

## Answered

**Q9 · HDA column specifications (optional).** The CHEMCAD stream table does not include the column settings. If you send stages, feed stage, reflux ratio and condenser/reboiler duties of columns 15 and 16 (and the thermo method, to confirm SRK), the HDA case can use rigorous columns and compare their duties.
Default: FUG shortcut columns with the key recoveries from the stream table (docs/VALIDATION.md).
Answer (2026-11-27, Berkay): screen recording received. It shows column 15 (SCDS, partial condenser, 25 stages, feed stage 12, top 2 bar, column ΔP 0.1 bar) but not its *Specifications* tab (reflux / product specs), and column 16 is not opened. Still needed: those two. The reactor is one unit in the design drawing (CHEMCAD uses two in series) → the example now has one reactor with both reactions.
Answer (2026-11-30, Berkay): closed — the missing settings are not available (not in the recording or the stream table). The default stays: FUG shortcut columns.

**Q8 · HDA CHEMCAD case.** Stream table received 2026-11-27 (CHEMCAD 8.1, 25 streams). → `examples/hda-chemcad-validation.opd.json`, `engine/tests/test_hda_chemcad.py`, D033.

**Q3 · Product name.** Answer (2026-11-27, Berkay): keep "Open Process Design".

**Q2 · Branch protection on `main`.** Answer (2026-11-27, Berkay): enable it. A classic branch protection rule for `main` (pull request, 1 approval, `test` check passing) was filled in by Claude in the browser; Berkay confirms it with his password (GitHub sudo mode). Admins may bypass, because agent PRs are opened under the maintainer's account and GitHub does not let an author approve his own PR. Update (2026-12-04, Berkay): approvals set to 0 so agents can merge their own PRs once the `test` check passes; a pull request is still required.

**Q6 · GitHub Pages.** Done 2026-11-21 (Source: GitHub Actions); the demo is live at https://open-processdesign.github.io/simulator/.

**Q1 · Server for DWSIM.** No server for now; team is Berkay + Claude. → D011, D012 (DWSIM after the demo).

**Q4 · Demo hosting.** Free: GitHub Pages, engine in the browser. → D011.

**Q5 · Antoine constants check (T04 test).** The Raoult hand-calculation test uses benzene/toluene Antoine constants cited as Felder & Rousseau, Table B.4 (benzene 6.89272 / 1203.531 / 219.888; toluene 6.95805 / 1346.773 / 219.693; log10 mmHg, °C). Please compare with your copy of the book and correct them in `engine/tests/test_reference_adapter.py` if they differ.
Default: keep; the test tolerance (ΔVF ≤ 0.01) also covers other common Antoine sets.
Answer (2026-11-21, Berkay): checked — keep.

**Q7 · Methanol–water VLE check (T12 test).** The NRTL test compares with methanol–water data at 1 atm: (x, y, T °C) = (0.10, 0.418, 87.7), (0.30, 0.665, 78.0), (0.50, 0.779, 73.1), (0.80, 0.915, 67.6), cited as Perry's Handbook. Please confirm against your copy (or a lab-course table).
Default: keep; tolerances are 0.7 K and 0.02 in y.
Answer (2026-11-21, Berkay): checked — keep.

**Q10 · Unit specs: side panel or pop-up at the unit (T104).** The canvas is now the home view. Unit specifications stay in the right-side panel, as DESIGN_SYSTEM.md asks (no pop-up windows); a small pop-up next to the unit is the alternative from the roadmap.
Default: keep the side panel; a pop-up mock-up can follow if you want to compare.

**T1377 · G1 (ChatGPT).** Does the conditional Lin EPB 118 result under D970 satisfy the gate for your purposes? EPB 811 clears the gap margin and meets the common specifications, but exceeds investigation thresholds. Can you provide the Aspen NRTL parameters, end-stage and pressure conventions, and intercolumn feed conditioning to resolve that case? See validation/t1377/LIN-2020.md. Answer (2026-12-28, Berkay): G1 is open on D970 EPB 118 (D976). EPB 811 remains unresolved. The last indirect ethanol / 1-propanol column gives minimum reflux near 0.91 at the paper's relative volatility of 2.022, against the printed reflux of 0.635. The 1-propanol / 1-butanol discrepancy comes from the bundled NRTL pair. Resolving EPB 811 requires the authors' parameters. New results stay not validated until each task has its own published example.

**T1509 · G1 (ChatGPT).** Is there an original input table or released simulation file for the indirect winners in CET 76 pp. 801–802 Tables 3–4, including column designs and matched product recoveries? Patil System 2 fails D958 on both first reboilers and two indirect purities. See validation/t1509. G1 is open on D970 EPB 118 by the maintainer's 2026-12-28 decision (D976). EPB 811 remains unresolved. Lin EPB 118 now supplies a conditional indirect ranking at shared specifications. Can you obtain matched BPP product rates and the Aspen PR interaction parameters?

**T1510 (ChatGPT).** Can the performance target count identical inlet states instead of only cut labels? The same cut has different duties after upstream non-key distribution. Exact reuse gives 13 and 40 solves on the fixtures. The first ternary ranking also exceeds 5 s. See validation/t1510. Preserve the full calculation until a physically equivalent reduction is demonstrated.

**T1526 (ChatGPT).** Are there matching reference tables for the original Dortmund UNIFAC ethanol example and the 21-stage benzene–toluene example? The three reference templates have different systems or specifications. Gil et al. Table 5 is a different feed condition from the base case.

**T1525 (ChatGPT).** Is there an accessible original of Turton’s Unit 800 Appendix 1 and a published input and outlet table matching the isothermal ethane PFR? The WVU PDF returned 403. The separate teaching HDA examples lack matched published inputs. The supplied CHEMCAD HDA project retains the R-6 duty gap.

The maintainer supplied the original WVU Unit 800 PDF and approved the audit.
Can the original simulation settings or a corrected source be obtained for
Stream 3 and the Stream 8 stoichiometric residual? For R-801, the axial gas
and coolant temperatures, U area basis and original thermodynamic and
kinetic model settings would help explain the remaining D972 gaps in
conversion, p-DIPB and outlet temperature. The flash property model and binary
parameters and both column feed stages and active specifications remain open.
Default is to preserve the printed entries and keep the matched cumene
replay partial. See validation/T1525.md.

**T1528 (ChatGPT).** Can you obtain the NETL Case 1 Aspen inputs or equivalent reactor and VLE settings, stage-wise shift states and specifications, the wet knock-out feed and condensate composition, and Polybed adsorbent and cycle data? NETL now supplies the PSA feed and outlet references. The conditional flash misses the gas water molar-flow limit. Keep stage-wise shift, predictive PSA and the matched Aspen replay partial. See validation/T1528.md.
**T1527 (ChatGPT).** Is there a complete published gas turbine reference with compressor and heat source inputs and a matching Rankine cycle table? The turbine transcription checks only expansion. The CMU original could not be retrieved. See validation/T1527.md.

**T1529 (ChatGPT).** Is a published physical solvent capture and regeneration flowsheet available with solvent circulation, pressure, contact stages and outlet checks? Existing CO₂–water data cover equilibria only. The membrane model lacks independent oxygen permeance and permeate pressure.

Kenkel et al. (2021) supplies the plant and stream data. Can you obtain the Aspen case or the authors' DEPG definition and PC-SAFT parameters and confirm the A7/A8 molar-flow convention? Default is to keep the case partial pending those inputs.

**T1530 (ChatGPT).** Is there a measured MTBE outlet for the saved isobutene/methanol feed? The supplied equilibrium relation is a model input. Six DME checks remain outside their original limits. See validation/T1530.md.

For the Nieminen replay, is the Aspen Plus V9 input deck or an equivalent set of block specifications available? Confirm the gas reactor inlet and outlet pressures, the purge split, the basis for the reported 20.3% per-pass conversion, and the Aspen kinetic coefficient and rate basis settings. Provide the RADFRAC feed stages and configurations, RKSMHV2/NRTL-RK parameters, and 2-butanol reactive-phase settings. Please confirm the S2 stream 33 methanol rate against S6. The SRK and Peng–Robinson unit screens are recorded in validation/T1530.md. The matched replay remains partial.

For the Rossetti ammonia loop, can you provide the article's supporting file with Table S7 (implemented kinetic parameters) and Figure S1 (bed profiles), the catalyst loading per bed, and the bed sizes and pressure-drop settings? The Aspen input deck or exported RKS-BM binary parameters, full-precision stream rates and purge design specification would resolve the flash and closure gaps. Default is to keep the matched loop partial.

**T1531 (ChatGPT).** Is the REFPROP version or an original state export available for Nakaravarayut and Prasartkaew Table 5, including isentropic discharge temperature and valve outlet quality? PRSV predicts a higher compression enthalpy rise and misses seven D967 checks. Keep the biomass replay partial and retain the source inputs and recorded limits.

**T1532 (ChatGPT).** Can you provide a simultaneous Al-Obaidi first-pass stream table reconciling the reported flows and recovery, with outlet salinities and their basis, feed species or the authors' equivalent solute, matching solute permeability, membrane permeate pressure or line loss to the tank, and stage pressure drops, osmotic and film transport settings? The species-resolved El-Dessouky and Ettouney evaporator also needs documented seawater species and concentrations or an equivalent-solute definition, plus absolute liquid-feed pressure. Keep both templates partial and retain the standalone evaporation case.

**T1533 (ChatGPT).** Are published finite operating limits and matching endpoint
reference values available for either D961 shortcut template? The present
lower capacity and reflux-factor bounds and both recovery bounds are open.
Default is to preserve the sidecars and report each exact boundary rejection.

**T1537 (ChatGPT).** For a future costed library comparison, are matched
product rates and equipment sizing data available for the Patil direct and
indirect routes? Default is to retain both saved points and refuse any
unsupported load or missing equipment cost. The common-basis engine
function does not depend on these data.
