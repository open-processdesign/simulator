# D1070 source inputs and comparison rules

The rules below were recorded before any D1070 replay. Existing limits under
D959, D960, D962, D969 and D972 still apply to their original comparisons.
Convert source units exactly and retain printed targets. Use one independent
check per physical result when several published numbers derive from it.
Treat model substitutions as conditional and leave unsupported cases partial.

- **Ethane PFR.** Fogler's University of Michigan companion gives pure ethane
  at 1,100 K, 6 atm, 0.425 lbmol/s, an isothermal bed 10 ft long by 3 ft
  diameter, and the ideal property method. Use the cylinder volume and the
  first-order rate with 0.072 s⁻¹ at 1,000 K and 82 kcal/mol activation energy.
  Compare ethane outlet with 361.641 lbmol/h at 2% relative, the repository
  cross-simulator flow allowance. The more precise outlet rate gives the
  conversion diagnostic. The 80% design run used a volume chosen to achieve
  its conversion. No independent industrial outlet or duty is specified.
  [Inputs](https://public.websites.umich.edu/elements/7e/software/aspen-creating.html),
  [results](https://public.websites.umich.edu/elements/6e/software/aspen-running.html).
- **Steam cycle.** CMU ME 24-221 solution 11.14 gives pure water at
  25 MPa and 500 °C, 5 kPa condensation, isentropic pump and expander, and
  constant-pressure heating and condensation. Replay the existing IAPWS97
  template with its nominal 1 kg/s normalization. Use specific work and
  heat so that the normalization has no effect. Check pump input from
  162.8 − 137.82 kJ/kg with 1% relative allowance for steam-table basis and
  rounding, boiler heat 2,999.6 and net work 1,321.4 kJ/kg at 1% relative,
  and efficiency 0.44 within 0.005 absolute for its printed precision.
  Retain the D962 turbine and closure limits. No fuel-side or
  exhaust-to-steam exchanger inputs are given. [CMU, p. 2](https://www.andrew.cmu.edu/course/24-221/extra-sol11.pdf#page=2).
- **Gas turbine.** Burghardt, Example 14.2, applies 300 K and 100 kPa at
  the compressor inlet, a ratio of 10, 0.85 for both isentropic
  efficiencies, 27 kPa heater pressure loss, 1,350 K at the turbine inlet
  and 100 kPa exhaust. Use a 1 mol/s basis for specific results and
  temperature-dependent ideal-gas properties for the dry air published by
  Lemmon et al., Table 3 (N₂/O₂/Ar = 0.7812/0.2096/0.0092). The textbook
  instead uses constant Cp of 1.0047 kJ/(kg K) and k = 1.4. Compare 628.9
  and 801.0 K within 1 K, compressor and turbine specific work of 330.4 and
  551.6 kJ/kg, heat input of 724.5 and net work of 221.2 kJ/kg within 2%
  relative, and thermal efficiency of 0.305 within 0.005 absolute. These
  limits resolve state and energy discrepancies beyond printed precision.
  Apply the D962 energy closure limit separately. Fuel, bleed and machine
  data are outside this air-standard example. [Textbook, pp. 490–491](https://sites.hofstra.edu/m-d-burghardt/wp-content/uploads/sites/56/2019/07/Engineering-Thermodynamics35M.pdf#page=502),
  [dry air](https://trc.nist.gov/refprop/Documents/Air.pdf#page=7).
- **Extractive benchmark correction.** Gil et al., Tables 3–4, compare
  0.99926 mole fraction ethanol and 1,797 kJ per kg anhydrous ethanol at
  the fixed 20-stage point. Keep 0.0005 absolute and 4% relative. Divide
  duty by the calculated outlet ethanol mass rate. Table 5 is a different
  feed condition. Keep its limits in the historical record and exclude
  its targets from the base-case checks. [Gil et al.](https://www.scielo.br/j/bjce/a/CBzxwTCMZnvQmNTt9dGhHwr/?format=pdf&lang=en)
- **Isolated water-gas shift equilibrium.** Use Deka et al., Table 2,
  forward-shift feed at 700 °C, with inlet mole fractions H₂/H₂O/CO/CO₂
  of 0/0.070/0.035/0.895. Compare outlet CO with the calculated equilibrium
  column (0.022) within 0.001 mole fraction, allowing half the last printed
  digit and an equal allowance for thermochemical data differences. Only CO
  is scored because the other mole fractions are fixed by the same extent.
  Use 1 bar and 1 mol/s as normalization conventions for the ideal,
  equimolar reaction. Both cancel from the equilibrium mole fractions.
  The measured outlet at 700 °C had no observable shift, so this checks the
  calculated equilibrium only. No kinetic or plant-stage inputs are
  inferred. [Deka et al., Table 2](https://www.sciencedirect.com/science/article/am/pii/S0926860X20302908#page=30).

For HDA, the full-loop candidates lack matched model settings and a complete
replay input deck. For cumene, keep the original stream audit and D972
boundaries. For the two existing teaching columns, no matched published
input and output pair was established. For NETL shift and PSA, stage-wise
states, Aspen settings and Polybed data remain missing. The alternative
shift and PSA sources are reviewed in T1528. Their equilibrium and
cycle boundaries differ from NETL. No prospective limits are assigned to
these incomplete cases.
