# Theory manual

What the engine calculates, with its assumptions, limits and sources. [Türkçe](THEORY.tr.md). This part covers heat, density and transport properties, and equations fitted to data. Other parts: [phase equilibrium](THEORY_PHASE_EQUILIBRIUM.md), [units](THEORY_UNITS.md). The numbers against which each equation was checked are in [VALIDATION.md](VALIDATION.md).

Symbols: $T$ temperature, $P$ pressure, $R$ gas constant, $x_i$, $w_i$ mole and mass fractions, $M$ molar mass, $V$ molar volume, $\rho_r = V_c/V$ reduced density.

## Enthalpy and entropy of liquids with activity models

Used by IDEAL, NRTL, Wilson, UNIQUAC, UNIFAC and the other methods with an ideal gas above the liquid (`adapters/liquid_enthalpy.py`).

$$h_i^L(T) = h_i^{ig}(T_a) - \Delta h_i(T_a) + \int_{T_a}^{T} c_{p,i}^L\,dT \qquad s_i^L(T) = s_i^{ig}(T_a, P_i^{sat}) - \frac{\Delta h_i(T_a)}{T_a} + \int_{T_a}^{T} \frac{c_{p,i}^L}{T}\,dT$$

- $T_a$ is the normal boiling point and $\Delta h_i$ the heat of vaporization there. If it differs by more than 10 % from the Clausius–Clapeyron equation, $\Delta h_i = R T_a^2\, d\ln P_i^{sat}/dT$ is taken instead.
- The mixture adds the excess enthalpy of the activity model.
- Above 0.9 $T_c$ the distance to the ideal gas stays constant. Solutes of Henry's law keep $h^{ig} - R T^2\, d\ln H/dT$.

**Limits.** The vapour stays an ideal gas, so its enthalpy does not change with pressure: a few per cent of a heating duty at 15 to 30 bar. Cubic equations of state take the liquid from their own departure function; for liquid water their heat capacity is 8 % (PR) to 25 % (tcPR) too high, and the app says so. Use IF97 for water alone.

## Heat capacity, critical and boiling points

The equations and tables of `thermo` and `chemicals` are used in a fixed order; *Property data* shows the one in use, its source, its range and whether it is an estimate. Wrong first choices are replaced (`data/correlation_methods.py`, `data/critical_points.py`). Without data the heat capacity of a liquid is that of the gas plus the correction of Rowlinson and Poling:

$$\frac{c_p^L - c_p^{ig}}{R} = 1.586 + \frac{0.49}{1-T_r} + \omega\left[4.2775 + \frac{6.3\,(1-T_r)^{1/3}}{T_r} + \frac{0.4355}{1-T_r}\right]$$

Median error against data: 3 %; 90 % of the components within 15 %.

## Formation enthalpy and Gibbs energy

Values of the ideal gas at 298.15 K and 1 bar, compared between sources. Without a value for the gas, measured values of the liquid are used:

$$\Delta_f H^{ig} = \Delta_f H^{L} + \Delta h \qquad S^{ig} = S^{L} + \frac{\Delta h}{T} + R\ln\frac{P^{sat}}{1\ \text{bar}}$$

After that come the estimates (Joback, structure), which results name as such.

## Density of compressed liquids

Saturated volume from the correlation of the component, pressure from 10 bar on by the equation of Thomson, Brobst and Hankinson (AIChE J. 28 (1982) 671). Equations of state give the volume of their gas; for liquids the correlation is used.

That equation ends at 0.95 $T_c$: its term $B + P^{sat}$ vanishes near 0.985 $T_c$. From there to $T_c$ (T1326)

$$\frac{V(T,P)}{V^{sat}(T)} = r_{COSTALD}(0.95\,T_c,\ \Delta P)\cdot\frac{r_{LK}(T, \Delta P)}{r_{LK}(0.95\,T_c, \Delta P)} \qquad r = \frac{V(P^{sat}+\Delta P)}{V(P^{sat})}$$

with $\Delta P$ the distance from the vapour pressure (from 10 bar if that is higher) and $r_{LK}$ from the equation of Lee and Kesler (AIChE J. 21 (1975) 510), linear in the acentric factor between its simple and its reference fluid, each at the distance $\Delta P/P_c$ from its own vapour pressure. The two ends join without a step: $r = 1$ at $\Delta P = 0$, and at 0.95 $T_c$ the second factor is 1.

## Viscosity

- **Gas:** Brokaw's mixing rule (NASA TN D-4496, 1968) at low pressure, with the polar parameter $\delta = 1940\,\mu^2/(V_b T_b)$ of each component, zero for non-polar gases. Under pressure (Jossi, Stiel and Thodos, AIChE J. 8 (1962) 59):

$$\left[(\mu-\mu^\circ)\,\xi + 1\right]^{1/4} = 1.0230 + 0.23364\rho_r + 0.58533\rho_r^2 - 0.40758\rho_r^3 + 0.093324\rho_r^4$$

  for $0.1 < \rho_r < 3$, non-polar gases; below 0.1 the residual falls in proportion to $\rho_r$.
- **Liquid:** $\ln\mu = \sum x_i \ln\mu_i$, pressure by Lucas' equation (not for water). **Limit:** water with alcohols, acids or glycols is far more viscous than this rule says, three times for 40 % ethanol at 25 °C (T1272).

## Thermal conductivity

- **Gas:** Wassiljewa's equation with the factors of Lindsay and Bromley (Ind. Eng. Chem. 42 (1950) 1508); under pressure the residual of Stiel and Thodos (AIChE J. 10 (1964) 26).
- **Liquid:** Filippov's equation for two components, $k^{-2} = \sum w_i k_i^{-2}$ for more; pressure by DIPPR 9G. Mixtures were not compared with measurements.

## Surface tension

Rule of Winterfeld, Scriven and Davis. For water with alcohols, carboxylic acids or ketones the equation of Tamura, Kurata and Odani (J. Phys. Chem. 59 (1955) 1180): $\sigma^{1/4} = \psi\,\sigma_w^{1/4} + (1-\psi)\,\sigma_o^{1/4}$ with the share $\psi$ of the surface that water covers. Within 10 % for ethanol and water.

## Equations fitted to data

*Property equation from data* minimises $\sum (r_k)^2$ with $r_k$ the relative deviation, the absolute one, or the one divided by the given uncertainty. With $J$ the derivatives of $r$ and $n-p$ degrees of freedom:

$$s^2 = \frac{\sum r_k^2}{n-p} \qquad \mathrm{cov} = s^2 (J^TJ)^{-1} \qquad \theta_i \pm t_{0.975,\,n-p}\sqrt{\mathrm{cov}_{ii}}$$

An outlier is a point whose studentized deviation fails Student's test at 1 % (Bonferroni); a wrong shape is one whose deviations fail the runs test of Wald and Wolfowitz at 1 %. **Limit:** the intervals are linear approximations and do not cover an error that all points share.
