# Theory manual: units

What every unit of the flowsheet calculates, what it assumes and where it stops being valid. [Türkçe](THEORY_UNITS.tr.md). Other parts: [heat and transport properties](THEORY.md), [phase equilibrium](THEORY_PHASE_EQUILIBRIUM.md). For a solved unit *Show the calculation* shows these equations with your numbers. How good each unit is against published cases is in [VALIDATION.md](VALIDATION.md).

Symbols: $F$ molar flow, $z_i$ mole fraction, $n_i = Fz_i$, $h$, $s$ molar enthalpy and entropy, $Q$ heat given to the process (negative when removed), $W$ shaft work, $\eta$ efficiency, $\nu$ stoichiometric coefficient, $\xi$ extent of reaction.

## What holds for every unit

$$\sum_{in} n_i + \sum_r \nu_{ir}\xi_r = \sum_{out} n_i \qquad\qquad \sum_{in} F h + Q + W = \sum_{out} F h$$

- Steady state. Kinetic and potential energy are left out of the energy balance.
- No heat loss to the surroundings unless the unit has an input for it.
- Outlets are in phase equilibrium at their temperature and pressure ([phase equilibrium](THEORY_PHASE_EQUILIBRIUM.md)).
- Reactors count enthalpies from the elements, $h + \sum z_i\,\Delta h^\circ_{f,i}$ with the ideal gas at 298.15 K, so the heat of reaction is part of the balance.

A flowsheet with recycles is solved unit by unit. The streams that close a loop (tear streams) are guessed, $x$, and calculated, $g(x)$, until both agree. Wegstein's step for each variable, with $q$ limited to −5 … 0:

$$x_{k+1} = q\,x_k + (1-q)\,g_k \qquad q = \frac{s}{s-1} \qquad s = \frac{g_k-g_{k-1}}{x_k-x_{k-1}}$$

Direct substitution, Broyden's and Newton's method can be chosen instead. If you give an inner stream of the loop a full state, the loop is cut there and starts from your values.

## Streams and simple units

- **Feed** (`feed`), **Product** (`product`): a feed takes pressure, flow, composition and temperature or vapour fraction. A product only ends a stream.
- **Mixer** (`mixer`): adiabatic, $F h = \sum F_jh_j$. Without a given pressure the outlet has the lowest inlet pressure.
- **Splitter** (`splitter`): every outlet has the state of the inlet; the last one takes the rest.
- **Component splitter** (`component_splitter`): a given share of each component goes to the top. **Limit:** it does not check whether that separation is possible.
- **Heater / Cooler** (`heater`): outlet temperature, vapour fraction or duty; $Q = F(h_{out}-h_{in})$.
- **Valve** (`valve`): $h_{out} = h_{in}$.
- **Filter** (`filter`): given shares of the solids and of the liquid go to the cake; one liquid phase without vapour.

## Phase separators

- **Flash** (`flash`): vapour and one liquid in equilibrium, from two of temperature, pressure, duty and vapour fraction.
- **Decanter** (`decanter`), **Three-phase flash** (`three_phase_flash`): two liquids, or vapour and two liquids, found with a stability test. The denser liquid goes to the heavy outlet; a single liquid too. The flash takes a temperature, a duty or a vapour fraction.

**Limits.** Separation is complete: no droplets carried over, no time to settle. Size the vessel in *Analysis*.

## Pumps, compressors and expanders

$$W_{pump} = \frac{F V^L\Delta P}{\eta} \qquad W_{comp} = \frac{F\,(h_s-h_{in})}{\eta_s} \qquad W_{exp} = -\eta_s F\,(h_{in}-h_s) \qquad s(P_{out},T_s) = s_{in}$$

- **Pump** (`pump`): incompressible liquid with its volume at the inlet.
- **Compressor** (`compressor`), **Expander** (`expander`): isentropic efficiency $\eta_s$; $h_s$ from the property method, so real gases are covered.
- **Polytropic compressor** (`polytropic_compressor`): integrates $dh/d\ln P = PV/\eta_p$ along the real gas.
- **Multistage compressor** (`multistage_compressor`): stages with equal pressure ratio $(P_{out}/P_{in})^{1/N}$ and cooling between them.
- **Pump with curve** (`rated_pump`): the pump's curve $H(Q)$, $\eta(Q)$; another speed by the affinity laws $Q\propto n$, $H\propto n^2$. The NPSH available is $(P_{in}-P_{bubble})/(\rho g)$, without the velocity head.
- **Compressor with map** (`rated_compressor`): the machine's map, corrected for the inlet gas and never extrapolated. Below the surge line the machine runs on it and the surplus flows round, cooled.

**Limits.** Mechanical and motor losses are not in $\eta$. A map or curve is as good as the data entered.

## Pipes, valves and manifolds

**Pipe segment** (`pipe`) cuts the line into segments at constant enthalpy. One phase follows Darcy and Weisbach with Colebrook's friction factor:

$$\Delta P = f\,\frac{L}{D}\,\frac{\rho v^2}{2} + \rho g\,\Delta z + \sum K\,\frac{\rho v^2}{2} \qquad\qquad \frac{1}{\sqrt f} = -2\log_{10}\left(\frac{\varepsilon/D}{3.7}+\frac{2.51}{Re\sqrt f}\right)$$

- Two phases: Beggs and Brill (1973) by default; Lockhart–Martinelli, Friedel, Müller-Steinhagen–Heck or Chisholm by choice.
- Fittings: the 2-K method of Hooper or the 3-K method of Darby, with the density and velocity of the inlet.
- **Control valve (Kv)** (`rated_valve`): IEC 60534-2-1. A liquid chokes at $\Delta P = F_L^2(P_1 - F_FP_v)$ with $F_F = 0.96-0.28\sqrt{P_v/P_c}$, a gas at $x = F_\gamma x_T$.
- **Header with lines** (`line_manifold`): the outlets are lines to given pressures and share the flow so that all start at the header's pressure.

**Limits.** No heat loss along the pipe. The change of kinetic energy is not in the pressure drop, so do not use it for gas near the speed of sound. Two-phase correlations are easily 30 % wrong.

## Heat exchangers

$$Q = F_h(h_{h,in}-h_{h,out}) = F_c(h_{c,out}-h_{c,in}) \qquad\qquad UA = \sum_k\frac{\Delta Q_k}{\Delta T_{lm,k}} \qquad \Delta T_{lm} = \frac{\Delta T_1-\Delta T_2}{\ln(\Delta T_1/\Delta T_2)}$$

- **Heat exchanger** (`heat_exchanger`): zones of equal duty, with a boundary at every bubble and dew point, so condensing and boiling are followed. With geometry it is a shell-and-tube exchanger: tube side by Dittus–Boelter, Gnielinski or laminar flow, shell side by Kern's method, correction for the passes by Bowman, Mueller and Nagle.
- **Multistream exchanger** (`multistream_exchanger`): up to three hot and three cold streams, added to composite curves; $UA$ and the smallest approach follow between the curves.
- **Air cooler** (`air_cooler`): high-fin tubes in cross flow, Briggs and Young for the air side; sizes a bundle, or rates one of given width.
- **Fired heater** (`fired_heater`): complete combustion with excess air; what the flue gas and the casing lose lowers the efficiency.
- **Multiple-effect evaporator** (`multi_effect_evaporator`): balances of all effects solved together with equal areas, steam from IF97, with the boiling-point rise of the solution.

**Limits.** Kern's method is good to about 20 to 30 % and has no leakage streams. The viscosity at the wall is not corrected. The streams of one side of the multistream exchanger share one temperature at each place.

## Reactors with given conversion or equilibrium

- **Conversion reactor** (`conversion_reactor`): $\xi_r = X_r\,n_{key}/(-\nu_{key})$, one reaction after the other.
- **Yield reactor** (`yield_reactor`): mass of each product per mass of feed; warns if an element does not balance.
- **Equilibrium reactor** (`equilibrium_reactor`): for every reaction, with $a_i = f_i/P^\circ$ in the gas and $f_i/f_i^{pure}$ in the liquid,

$$\sum_i\nu_{ir}\ln a_i = \ln K_r(T) = -\frac{\Delta G_r^\circ(T)}{RT}$$

- **Gibbs reactor** (`gibbs_reactor`): the composition with the lowest Gibbs energy at given temperature and pressure and equal amounts of every element (Gordon and McBride, 1994):

$$\min_{n}\ \sum_i n_i\left(\frac{g_i^\circ}{RT} + \ln\frac{n_iP}{\sum_j n_j\,P^\circ}\right)\qquad \sum_i a_{ei}n_i = b_e$$

**Limits.** The Gibbs reactor has an ideal gas and only the components of the flowsheet: a product that is missing from the list cannot form. No solid carbon.

## Reactors with kinetics

Arrhenius law with powers, and optional reverse reaction and adsorption terms; $C_i$ may be replaced by partial pressure:

$$r = \frac{k_0e^{-E_a/RT}\prod_iC_i^{n_i} - k_0'e^{-E_a'/RT}\prod_iC_i^{n_i'}}{\left(1+\sum_jK_j\prod_iC_i^{n_{ij}}\right)^m}$$

With an equilibrium constant $K$ the numerator is $k\prod_iC_i^{n_i}\,(1-Q/K)$ instead. Orders and energies may be negative, as in published laws that lump adsorption steps into the rate constant; where a substance with a negative order is absent such a law has no value, so the feed must contain it.

- **CSTR** (`cstr`): $n_{i,out} = n_{i,in} + V\sum_r\nu_{ir}r_r$ at the state of the outlet.
- **Plug-flow reactor (PFR)** (`pfr`): $dn_i/dV = \sum_r\nu_{ir}r_r$; a given duty is spread evenly over the volume.
- **Packed-bed reactor** (`packed_bed_reactor`): plug flow through tubes with a coolant and the pressure drop of Ergun. For one reaction the film and the pores can be included, with the Thiele modulus $\phi$ and $\eta = \frac{1}{\phi}\left(\coth3\phi-\frac{1}{3\phi}\right)$:

$$-\frac{dP}{dz} = \frac{150\,\mu(1-\varepsilon)^2u}{\varepsilon^3d_p^2} + \frac{1.75\,(1-\varepsilon)\rho u^2}{\varepsilon^3d_p}$$

- **Fluidised-bed reactor** (`fluidised_bed_reactor`): bubbling bed of Kunii and Levenspiel, one reaction of first order, one temperature.
- **Trickle-bed reactor** (`trickle_bed_reactor`): a reactant from the gas dissolves and reacts in first order on the catalyst.
- **Gas–liquid reactor** (`gas_liquid_reactor`): film theory with the enhancement factor of van Krevelen and Hoftijzer, $Ha = \sqrt{kC_BD_A}/k_L$.

**Limits.** Ideal mixing or ideal plug flow, no axial or radial gradients. Rate constants are yours: outside the range in which they were measured the result is a guess. The packed and trickle beds can lose activity over time, the same in the whole bed.

## Columns

**Shortcut column** (`shortcut_column`) (Fenske, Underwood, Gilliland in Molokanov's form, Kirkbride) with constant relative volatility $\alpha$ against the heavy key:

$$N_{min} = \frac{\ln\left[\frac{r_{LK}}{1-r_{LK}}\frac{r_{HK}}{1-r_{HK}}\right]}{\ln\alpha_{LK}} \qquad \sum_i\frac{\alpha_iz_i}{\alpha_i-\theta} = 1-q \qquad R_{min}+1 = \sum_i\frac{\alpha_ix_{D,i}}{\alpha_i-\theta}$$

The rigorous columns solve on every stage $j$ the balance of each component, equilibrium with the Murphree efficiency $E$, the sum of fractions and the energy balance (MESH):

$$l_{ij}+v_{ij} = l_{i,j-1}+v_{i,j+1}+f_{ij} \qquad y_{ij} = E\,K_{ij}x_{ij}+(1-E)\,y_{i,j+1} \qquad L_jh^L_j+V_jh^V_j = L_{j-1}h^L_{j-1}+V_{j+1}h^V_{j+1}+F_jh_{F,j}+Q_j$$

- **Distillation column** (`distillation_column`): bubble-point method of Wang and Henke (1966), at one pressure and with ideal stages.
- **Column, general (stages)** (`stage_column`): all equations together by Newton's method (Naphtali and Sandholm, 1971), with any combination of condenser and reboiler, efficiency and the pressure drop of trays or packing. Several steady states with the same values are found on request by following the curve of one specification through its turning points (Keller, 1977).
- **Reactive distillation** (`reactive_column`): the same with reactions in the liquid holdup of chosen stages.
- **Column, rate-based** (`rate_based_column`): real trays or slices of packing. Mass and heat cross two films by the Maxwell–Stefan equations; only the interface is in equilibrium. Coefficients: the AIChE method for sieve trays, Onda for random and Bravo, Rocha and Fair for structured packing. In a slice of packing the bulk of a phase is the mean of both ends; a component that the phase loses counts with the logarithmic mean, the exact one for an exponential profile.

$$y_i - y_i^I = \sum_k\frac{w_kN_i-w_iN_k}{g^V_{ik}}$$

- **Absorber** (`absorber`), **Stripper** (`stripper`): countercurrent stages in equilibrium at one given temperature and pressure. Use `stage_column` when absorption heats the liquid.
- **Liquid–liquid extractor** (`liquid_liquid_extractor`): the same with two liquids.

**Limits.** The shortcut method is wrong for azeotropes and strongly non-ideal mixtures. All columns calculate one liquid per stage and warn if it would split. The rate-based column has no entrainment and no reaction in the films.

## Solids

Solids carry a table of particle sizes; a unit treats each size class by itself, so the mass of every class is conserved.

- **Cyclone** (`gas_cyclone`): Lapple's proportions; share caught $1/\left(1+(d_{50}/d)^2\right)$; pressure drop of eight velocity heads.
- **Bag filter** (`bag_filter`): $\Delta P = (S_e+K_2CV\theta)V$ with the dust load $C$ and the time $\theta$ between cleanings. The efficiency is given.
- **Electrostatic precipitator** (`electrostatic_precipitator`): Deutsch, share not caught $e^{-wA/Q}$.
- **Hydrocyclone** (`hydrocyclone`): Plitt's equations for cut size, flow split and sharpness.
- **Centrifuge** (`sedimenting_centrifuge`): Stokes settling in the rotating bowl, tubular or with discs.
- **Thickener** (`thickener`): Coe and Clevenger, $A = \max_iQC\,(1/C_i-1/C_u)/u_i$ from your settling test.
- **Washing thickeners** (`washing_thickeners`): ideal mixed stages; the solids carry a fixed mass of liquid.
- **Crusher** (`crusher`): energy by Bond, $W = 10W_i\left(1/\sqrt{P_{80}}-1/\sqrt{F_{80}}\right)$ (sizes in µm), Rittinger or Kick; the sizes follow Gates, Gaudin and Schuhmann.
- **Ball mill** (`ball_mill`): breakage of first order in mixed tanks, $p_i(1+S_i\tau) = f_i+\tau\sum_{j<i}b_{ij}S_jp_j$.
- **Screen** (`screen`): chance to pass the openings, a cut size with sharpness, or your table.

**Limits.** Spheres of one density per solid, no agglomeration, no breakage outside the mills. The constants of the ball mill are those of one laboratory mill; replace them by your own.

## Crystallisers and dryers

- **Crystalliser** (`solution_crystallizer`): the mother liquor is saturated by your solubility table; hydrates take solvent with them. Sizes of a mixed vessel: share finer than $x = L/(G\tau)$ is $1-e^{-x}\left(1+x+\frac{x^2}{2}+\frac{x^3}{6}\right)$.
- **Rotary dryer** (`rotary_dryer`): transfer units $\ln\frac{T_{in}-T_s}{T_{out}-T_s}$ with $U a = 237\,G^{0.67}/d$.
- **Tunnel dryer** (`tunnel_dryer`), **Batch dryer** (`batch_dryer`): constant rate $h(T_g-T_s)/\lambda$ down to the critical moisture, then falling linearly to the equilibrium moisture.
- `evaporator`, `crystallizer`: equilibrium of salt solutions with `PITZER` at one temperature and a given amount of evaporated water; crystals of salts and their hydrates, pH, heat duty. A mixer of the same method neutralises and precipitates at the enthalpy of its feeds; `flash` separates CO₂, NH₃ and steam from the solution at a given temperature or duty.

**Limits.** Drying curves come from a test with your material. No fines, no growth that depends on size.

## Membranes and adsorption

- **Gas membrane** (`gas_membrane`): flux $J_i = Q_i\,(x_iP_F-y_iP_P)$ with constant permeance; mixed, cross, counter or parallel flow.
- **Reverse osmosis** (`reverse_osmosis`): water $J = A(\Delta P-\Delta\pi)$, salt $Jc_p = B(c_m-c_p)$, concentration at the wall from film theory, $\pi = \varphi RT\sum\nu_ic_i$.
- **Adsorption beds** (`adsorption_beds`): several beds in turn, breakthrough from a fixed bed with linear driving force and competitive isotherms; regeneration by temperature or pressure.

$$\frac{\partial\bar q_i}{\partial t} = k_i\,(q_i^*-\bar q_i)$$

- **Freeze-out drum** (`freeze_out_drum`): gas, up to two liquids and pure solids with equal fugacities, $f_i^{fluid} = f_i^{solid}$. Dry ice from its sublimation pressure (Span and Wagner), other solids from $\ln\frac{f^{solid}}{f^{liquid}} = -\frac{\Delta h_{fus}}{R}\left(\frac{1}{T}-\frac{1}{T_m}\right)$. The solid leaves dry through its own outlet with its own enthalpy, so a heater behind it needs the heat of melting or sublimation.

**Limits.** Permeances do not change with pressure or with other gases. The bed is isothermal while it adsorbs, and regeneration reaches equilibrium, which is the best case.

## Sources

Seader, Henley and Roper, *Separation Process Principles*, 3rd ed. (2011). Smith, Van Ness, Abbott and Swihart, *Introduction to Chemical Engineering Thermodynamics*, 8th ed. (2018). Fogler, *Elements of Chemical Reaction Engineering*. Levenspiel, *Chemical Reaction Engineering*, 3rd ed. (1999). Kern, *Process Heat Transfer* (1950). Sinnott, *Coulson and Richardson's Chemical Engineering*, vol. 6. EPA *Air Pollution Control Cost Manual*, 6th ed. Taylor and Krishna, *Multicomponent Mass Transfer* (1993). The file of each unit names its own sources: `engine/opd_engine/unit_models/` and `engine/opd_engine/adapters/`.
