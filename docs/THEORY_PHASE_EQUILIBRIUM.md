# Theory manual: phase equilibrium

How each property method finds the phases of a mixture, what it assumes and where it stops being valid. [Türkçe](THEORY_PHASE_EQUILIBRIUM.tr.md). Other parts: [heat and transport properties](THEORY.md), [units](THEORY_UNITS.md). The numbers behind each check are in [VALIDATION.md](VALIDATION.md).

Symbols: $z_i, x_i, y_i$ mole fractions of the whole, the liquid and the vapour, $K_i = y_i/x_i$, $\beta$ vapour fraction, $f_i$ fugacity, $\varphi_i$ fugacity coefficient, $\gamma_i$ activity coefficient, $P_i^{sat}$ vapour pressure, $T_{r}=T/T_c$, $\omega$ acentric factor, $k_{ij}$ binary interaction parameter.

## The flash

At equilibrium the fugacity of each component is the same in both phases, $f_i^L = f_i^V$. Two forms are used:

$$K_i = \frac{\gamma_i(T,x)\,P_i^{sat}(T)}{P} \qquad\text{or}\qquad K_i = \frac{\varphi_i^L(T,P,x)}{\varphi_i^V(T,P,y)}$$

The first (modified Raoult's law) belongs to the activity models, with an ideal gas; the second to the equations of state. The vapour fraction follows from Rachford and Rice:

$$\sum_i \frac{z_i\,(K_i-1)}{1+\beta\,(K_i-1)} = 0$$

- Given can be $T$ and $P$, $P$ and $\beta$, $T$ and $\beta$, or $P$ with the enthalpy or entropy.
- Whether a liquid splits in two is tested with the tangent plane criterion of Michelsen (Fluid Phase Equilib. 9 (1982) 1) from trial compositions near each pure component:

$$\ln W_i = \ln x_i + \ln\varphi_i(x) - \ln\varphi_i\!\left(\frac{W}{\sum_j W_j}\right) \qquad \text{unstable if } \sum_i W_i > 1$$

- Two liquid phases are calculated by `decanter`, `three_phase_flash` and `liquid_liquid_extractor`. The other units calculate one liquid; the columns warn where that liquid would split.

- Pure solids (`solid_flash`) join the same search. The solid of component $i$ sets a ceiling for its fugacity, $f_i \le f_i^S(T,P)$. With $E_i=\sum_j \beta_j/\varphi_{ij}$ over the fluid phases $j$, the amounts $\beta_j \ge 0$ make this convex function smallest (Michelsen, Comput. Chem. Eng. 18 (1994) 545, extended here by the solids):

$$Q = \sum_j \beta_j + \sum_i q_i, \qquad q_i = \begin{cases} -z_i \ln E_i & E_i \ge z_i P/f_i^S \\ \text{its tangent, slope } -f_i^S/P & \text{below} \end{cases}$$

  Solid present is $z_i - E_i f_i^S/P$. For dry ice $f^S$ comes from its sublimation pressure, for other solids from $\ln(f^S/f^L) = -\frac{\Delta h_{fus}}{R}\left(\frac1T-\frac1{T_m}\right)$.

**Limits.** Activity models with an ideal gas neglect the pressure correction of the liquid (Poynting) and the nonideality of the vapour. Up to about 10 bar this is small for most mixtures. For acids whose vapour forms pairs (formic, acetic) it is not small even at 1 bar.

## Which method

| Mixture | Method |
|---|---|
| Similar molecules, low pressure | `IDEAL` |
| Hydrocarbons and light gases, any pressure | `PR`, `SRK`; densities: `TCPR`; natural gas: `GERG2008` |
| Polar liquids, below about 10 bar | `NRTL`, `UNIQUAC`; without two liquids also `WILSON` |
| Polar liquids without data | `UNIFAC_DORTMUND`, `UNIFAC` |
| Polar mixtures at high pressure, gases in polar liquids | `PSRK`, `CPA`, `PCSAFT`, `PRSV` |
| Water and steam alone | `IAPWS97` |
| Salts in water | `PITZER` |

## Ideal mixture

`IDEAL`: Raoult's law, $K_i = P_i^{sat}/P$. Vapour pressures come from the data bank (*Property data* shows equation and source). Above the critical temperature of a component its vapour pressure is an extrapolation; use Henry's law or an equation of state for gases.

## Cubic equations of state

`PR` (Peng and Robinson, 1976) and `SRK` (Soave, 1972):

$$P = \frac{RT}{V-b} - \frac{a\,\alpha(T)}{V(V+b)+b(V-b)} \qquad\qquad P = \frac{RT}{V-b} - \frac{a\,\alpha(T)}{V(V+b)}$$

$$\alpha = \left[1+\kappa(\omega)\left(1-\sqrt{T_r}\right)\right]^2 \qquad a = \sum_i\sum_j x_i x_j \sqrt{a_i a_j}\,(1-k_{ij}) \qquad b = \sum_i x_i b_i$$

- $k_{ij}$, in this order: your own value; ChemSep's table; an estimate from groups with E-PPR78 at 298.15 K (Qian, Jaubert and Privat, 2013); the value whose liquid is nearest to PC-SAFT with its published $k_{ij}$ (Rehner, Bardow and Gross, 2023), not with water; else 0 with a warning. ChemSep's and E-PPR78's values are converted for SRK (Jaubert and Privat, 2010).
- `PRSV` (Stryjek and Vera, 1986) adds one constant $\kappa_1$ to $\kappa = \kappa_0(\omega) + \kappa_1(1+\sqrt{T_r})(0.7-T_r)$. It is fitted here to the vapour pressures of the data bank from $T_r$ = 0.5 to 0.95 and is 0 for gases with $T_c$ below 25 °C.
- `TCPR` (Le Guennec, Privat and Jaubert, 2016) has the alpha function of Twu and moves the volume, $V = V_{PR} - c$, so that the saturated liquid at $T_r$ = 0.8 has the measured volume. The shift does not change the phase equilibrium.

**Limits.** Liquid volumes of `PR` and `SRK` are often 5 to 15 % wrong (use `TCPR`). One $k_{ij}$ cannot describe water or alcohols with hydrocarbons in both liquids; use `CPA`. Near the critical point of a mixture all cubic equations are inaccurate.

## Predictive Soave–Redlich–Kwong

`PSRK` (Holderbaum and Gmehling, 1991) takes the mixing rule of SRK from UNIFAC, with $\alpha_i = a_i/(b_iRT)$ and $A_1 = -0.64663$:

$$\alpha_m = \sum_i x_i\alpha_i + \frac{1}{A_1}\left[\frac{g^E}{RT} + \sum_i x_i\ln\frac{b}{b_i}\right]$$

No binary data are needed, also for gases in polar liquids. **Limits.** Less certain for hydrogen sulfide in water; it needs the groups of every component.

## Equations of state with many constants

- `BWRS` (Starling, 1973; Han and Starling, 1972): pressure as a polynomial in density with an exponential term; the eleven constants follow from $T_c$, the critical density and $\omega$. $k_{ij}$ is 0 until entered. For natural gas and hydrocarbons up to about octane.

$$P = \rho RT + \left(B_0RT - A_0 - \frac{C_0}{T^2} + \frac{D_0}{T^3} - \frac{E_0}{T^4}\right)\rho^2 + \left(bRT - a - \frac{d}{T}\right)\rho^3 + \alpha\left(a+\frac{d}{T}\right)\rho^6 + \frac{c\rho^3}{T^2}(1+\gamma\rho^2)e^{-\gamma\rho^2}$$

- `LKP` (Plöcker, Knapp and Prausnitz, 1978): corresponding states between a simple fluid and n-octane, $Z = Z^{(0)} + \frac{\omega}{\omega^{(r)}}\left(Z^{(r)} - Z^{(0)}\right)$. Both fluids are taken at the reduced temperature and pressure of the mixture. Good enthalpies of light hydrocarbons and gases. $k_{ij}$ comes from the published table; for a hydrocarbon outside it, it is estimated from $T_c V_c$.
- `GERG2008` (Kunz and Wagner, 2012): the reference equation for natural gas, 21 components up to decane. Any other component is refused.
- `IAPWS97`: the industrial formulation for water and steam. One component, water.

**Limits.** `BWRS` and `LKP` are not for water, alcohols or other molecules that bond with each other.

## Equations of state with association

The residual Helmholtz energy $F = A^{res}/(RT)$ is a sum; pressure, fugacity, enthalpy and entropy are its derivatives, so they agree with each other.

$$F_{\mathrm{PCSAFT}} = F^{chain} + F^{disp} + F^{assoc} + F^{dipole} \qquad F_{\mathrm{CPA}} = F^{SRK} + F^{assoc} \qquad F^{assoc} = \sum_i n_i\sum_{A_i}\left(\ln X_{A_i} - \frac{X_{A_i}}{2} + \frac12\right)$$

$X_A$ is the share of sites $A$ that carry no bond.

- `PCSAFT` (Gross and Sadowski, 2001 and 2002; dipoles of Gross and Vrabec, 2006) needs fitted parameters of every component and refuses a flowsheet without them.
- `CPA` (Kontogeorgis and others, 1996 and 1999) has parameters for substances that bond with themselves; all others are SRK. $k_{ij}$ with water follows from Henry's constant at 25 °C where no value is known.

**Limits.** A component that should bond but has no parameters is treated as SRK in `CPA`, with a warning.

## Activity models

All give $\ln\gamma_i$ as a derivative of the excess Gibbs energy, with an ideal gas above the liquid. The excess enthalpy follows from $h^E = -RT^2\,\partial(g^E/RT)/\partial T$.

`MARGULES` and `VANLAAR`, one pair of components only, constants independent of temperature (no heat of mixing):

$$\frac{g^E}{RT} = x_1x_2\,(A_{21}x_1 + A_{12}x_2) \qquad\qquad \frac{g^E}{RT} = \frac{A_{12}A_{21}x_1x_2}{A_{12}x_1 + A_{21}x_2}$$

`WILSON` (1964) and `NRTL` (Renon and Prausnitz, 1968):

$$\frac{g^E}{RT} = -\sum_i x_i\ln\sum_j x_j\Lambda_{ij},\quad \Lambda_{ij} = e^{a_{ij}+b_{ij}/T} \qquad\qquad \frac{g^E}{RT} = \sum_i x_i\frac{\sum_j x_j\tau_{ji}G_{ji}}{\sum_k x_kG_{ki}},\quad \tau_{ij} = \frac{b_{ij}}{T},\quad G_{ij} = e^{-\alpha_{ij}\tau_{ij}}$$

`UNIQUAC` (Abrams and Prausnitz, 1975), from the size $r$ and surface $q$ of the molecules; $\Phi$ and $\theta$ are the shares of volume and surface, $\tau_{ij} = e^{b_{ij}/T}$:

$$\frac{g^E}{RT} = \sum_i x_i\ln\frac{\Phi_i}{x_i} + 5\sum_i q_ix_i\ln\frac{\theta_i}{\Phi_i} - \sum_i q_ix_i\ln\sum_j\theta_j\tau_{ji}$$

- Parameters: your own value; ChemSep's table; a fit to measurements of the NIST ThermoML archive; else an estimate, fitted to one of the other models, to PC-SAFT with a published $k_{ij}$ (not with water) or to UNIFAC. The result names the estimated pairs, and warns when a separation is more than 50 K outside the measurements of a fit.
- `WILSON` cannot describe two liquids and is refused in units with two liquid phases.

`UNIFAC` and `UNIFAC_DORTMUND` (modified, with temperature-dependent interactions) build $\gamma_i$ from the groups $k$ of the molecules:

$$\ln\gamma_i = \ln\gamma_i^{C} + \sum_k \nu_k^{(i)}\left(\ln\Gamma_k - \ln\Gamma_k^{(i)}\right)$$

If the published table lacks an interaction of the mixture, all its interactions come from UNIFAC 2.0 (Hayer and others, 2025), and the result says so.

`REGULAR` (Scatchard and Hildebrand) needs only the solubility parameter $\delta$ and the liquid volume at 25 °C, with $\bar\delta$ the mean by volume. `FLORY` adds the entropy of mixing molecules of different size (Flory and Huggins):

$$RT\ln\gamma_i = V_i(\delta_i-\bar\delta)^2 \qquad\qquad \ln\gamma_i = \ln\frac{V_i}{\bar V} + 1 - \frac{V_i}{\bar V} + \frac{V_i(\delta_i-\bar\delta)^2}{RT}$$

**Limits.** `REGULAR` and `FLORY` are for non-polar liquids. Group methods estimate: check an azeotrope or a liquid–liquid split against data before you design with it. Parameters fitted to boiling data can miss a liquid–liquid split, and the reverse.

## Dissolved gases

With an activity model a component can follow Henry's law, $y_iP = x_iH_i$, for example oxygen in water:

$$\ln\frac{H_{ij}}{\mathrm{Pa}} = a + \frac{b}{T} + c\ln T + d\,T$$

Constants in water of 14 common gases follow the equation of IAPWS (Fernández-Prini and others, 2003), from 0 to 200 °C; the others come from ChemSep where they agree with the compilation of Sander (2023), else from Sander; in other solvents they are estimates from Peng–Robinson. **Limit:** dilute solutions, a few mole per cent.

## K-values

- `KVALUE`: your own $K_i(T)$ as an equation or table at one pressure $P_0$; at another pressure $K = K_0P_0/P$.
- `GRAYSON` (Grayson and Streed, 1963, in the form of Chao and Seader, 1961): $K_i = \nu_i\gamma_i/\varphi_i^V$ with the fugacity coefficient $\nu_i$ of the pure liquid from $T_r$, $P_r$ and $\omega$, $\gamma_i$ of regular solutions and $\varphi_i^V$ of Redlich–Kwong. For hydrogen and hydrocarbons in refineries; not for nitrogen, carbon dioxide or polar components.

Their enthalpies come from another method (`IDEAL`, for `GRAYSON` `SRK`) or the one you choose. You can choose another method for the enthalpy in every flowsheet. **Limit:** the two then do not satisfy $\Delta h = -RT^2\,\partial\ln K/\partial T$ exactly.

## Salts in water

`PITZER`: the ion-interaction model of Pitzer in the form of Harvie, Møller and Weare (1984) on the molality scale, with ion reactions and precipitating salts. The Debye–Hückel slope follows from the density and the dielectric constant of water. It calculates activity coefficients, osmotic coefficient, pH and which salts precipitate. **Limit:** only the ions of its table.

In a flowsheet the components are salts, acids, bases and crystals with water, as they are weighed in; the ions follow from equilibrium. One solution can be written with several sets of components: HCl with NaOH is NaCl with water. The engine always takes the flows $n_k\ge 0$ that hold the same ions and make $\sum c_kn_k$ smallest, where free acids and bases cost most, dissolved gases less and salts least. So neutralisation and precipitation show as consumed and produced components. Enthalpies count from liquid water and ions at infinite dilution at 25 °C; the heat of a reaction is then part of the enthalpy of the streams and needs no term of its own.

Gas over the solution holds steam, CO₂ and NH₃. Each has the partial pressure that the solution asks for, $p_i=m_i\gamma_i/K_i(T)$ with $K_i$ in mol/(kg Pa), and $p_w=a_wp_w^{sat}$. At a given gas volume $V$ the gas holds $n_i=p_iV/RT$ and the rest stays in the liquid; the total pressure falls as $V$ grows, so one $V$ gives the pressure of the stream. At a given duty the amount of steam is searched instead. **Limits:** the gas is ideal (a warning above 5 bar), and carbamate, which forms where much ammonia meets CO₂, is left out.

A double salt such as carnallite, KMgCl₃·6H₂O, settles where the activity product of its ions reaches its constant, like any crystal. In the liquid it counts as the salts that it is made of. Crystals of varying composition (solid solutions) are not calculated.
